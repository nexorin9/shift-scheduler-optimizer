"""配置加载模块 - YAML配置文件加载和验证"""

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List

import yaml


@dataclass
class HardConstraintRule:
    """硬约束规则配置"""

    type: str  # 约束类型：qualification_match, mutual_exclusion, consecutive_shift, max_shifts
    params: Dict[str, Any] = field(default_factory=dict)  # 约束参数

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HardConstraintRule":
        return cls(type=data.get("type", ""), params=data.get("params", {}))


@dataclass
class SoftConstraintRule:
    """软约束规则配置"""

    type: str  # 约束类型：preference, fairness, rest_adequacy
    weight: float = 1.0  # 权重
    params: Dict[str, Any] = field(default_factory=dict)  # 约束参数

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SoftConstraintRule":
        return cls(
            type=data.get("type", ""), weight=data.get("weight", 1.0), params=data.get("params", {})
        )


@dataclass
class SolverConfig:
    """求解器配置"""

    timeout_seconds: int = 30
    max_iterations: int = 10000
    enable_degraded_mode: bool = True
    degraded_timeout_seconds: int = 10

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SolverConfig":
        return cls(
            timeout_seconds=data.get("timeout_seconds", 30),
            max_iterations=data.get("max_iterations", 10000),
            enable_degraded_mode=data.get("enable_degraded_mode", True),
            degraded_timeout_seconds=data.get("degraded_timeout_seconds", 10),
        )


@dataclass
class Config:
    """完整配置数据模型"""

    period_start: str = ""  # 排班周期开始日期（YYYY-MM-DD）
    period_end: str = ""  # 排班周期结束日期（YYYY-MM-DD）
    employees: List[Dict[str, Any]] = field(default_factory=list)
    shift_definitions: List[Dict[str, Any]] = field(default_factory=list)
    hard_constraints: List[Dict[str, Any]] = field(default_factory=list)
    soft_constraints: List[Dict[str, Any]] = field(default_factory=list)
    solver: SolverConfig = field(default_factory=SolverConfig)
    periods: List[Dict[str, Any]] = field(default_factory=list)  # 多周期配置
    cross_department_support: List[Dict[str, Any]] = field(default_factory=list)  # 跨科室支援配置
    departments: List[Dict[str, Any]] = field(default_factory=list)  # 科室定义列表

    def get_employee_count(self) -> int:
        """获取员工数量"""
        return len(self.employees)

    def get_shift_type_count(self) -> int:
        """获取班次类型数量"""
        return len(self.shift_definitions)

    def get_hard_constraint_count(self) -> int:
        """获取硬约束数量"""
        return len(self.hard_constraints)

    def get_soft_constraint_count(self) -> int:
        """获取软约束数量"""
        return len(self.soft_constraints)

    def has_multi_period(self) -> bool:
        """是否配置了多周期"""
        return len(self.periods) > 0

    def has_cross_department(self) -> bool:
        """是否配置了跨科室支援"""
        return len(self.cross_department_support) > 0


class ConfigValidationError(Exception):
    """配置验证错误"""

    def __init__(self, errors: List[str]):
        self.errors = errors
        super().__init__("配置验证失败：\n" + "\n".join(f"  - {e}" for e in errors))


def load_config(yaml_path: str) -> Config:
    """
    加载YAML配置文件

    Args:
        yaml_path: YAML配置文件路径

    Returns:
        Config: 配置对象

    Raises:
        FileNotFoundError: 配置文件不存在
        yaml.YAMLError: YAML格式错误
        ConfigValidationError: 配置验证失败
    """
    if not os.path.exists(yaml_path):
        raise FileNotFoundError(f"配置文件不存在: {yaml_path}")

    with open(yaml_path, encoding="utf-8") as f:
        try:
            data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise yaml.YAMLError(f"YAML格式错误: {e}") from e

    if data is None:
        raise ConfigValidationError(["配置文件为空"])

    config = _parse_config_data(data)
    validate_config(config)
    return config


def _parse_config_data(data: Dict[str, Any]) -> Config:
    """解析配置数据"""
    solver_data = data.get("solver", {})
    solver = SolverConfig.from_dict(solver_data)

    return Config(
        period_start=data.get("period_start", ""),
        period_end=data.get("period_end", ""),
        employees=data.get("employees", []),
        shift_definitions=data.get("shift_definitions", []),
        hard_constraints=data.get("hard_constraints", []),
        soft_constraints=data.get("soft_constraints", []),
        solver=solver,
        periods=data.get("periods", []),
        cross_department_support=data.get("cross_department_support", []),
        departments=data.get("departments", []),
    )


def validate_config(config: Config) -> None:
    """
    验证配置完整性

    Args:
        config: 配置对象

    Raises:
        ConfigValidationError: 配置验证失败
    """
    errors = []

    # 验证必填字段
    if not config.period_start:
        errors.append("缺少 period_start（排班周期开始日期）")
    elif not _is_valid_date(config.period_start):
        errors.append(f"period_start 格式无效，应为 YYYY-MM-DD，实际: {config.period_start}")

    if not config.period_end:
        errors.append("缺少 period_end（排班周期结束日期）")
    elif not _is_valid_date(config.period_end):
        errors.append(f"period_end 格式无效，应为 YYYY-MM-DD，实际: {config.period_end}")

    # 验证日期顺序
    if config.period_start and config.period_end:
        if config.period_start > config.period_end:
            errors.append(
                f"period_start ({config.period_start}) 不能晚于 period_end ({config.period_end})"
            )

    # 验证员工列表
    if not config.employees:
        errors.append("缺少 employees（员工列表），至少需要1名员工")
    else:
        for i, emp in enumerate(config.employees):
            if "id" not in emp:
                errors.append(f"员工[{i}] 缺少 id 字段")
            if "name" not in emp:
                errors.append(f"员工[{i}]（id={emp.get('id', '?')}）缺少 name 字段")
            if "department" not in emp:
                errors.append(f"员工[{i}]（id={emp.get('id', '?')}）缺少 department 字段")

    # 验证班次定义
    if not config.shift_definitions:
        errors.append("缺少 shift_definitions（班次定义），至少需要1种班次")
    else:
        for i, shift in enumerate(config.shift_definitions):
            if "type" not in shift:
                errors.append(f"班次定义[{i}] 缺少 type 字段")
            if "name" not in shift:
                errors.append(f"班次定义[{i}]（type={shift.get('type', '?')}）缺少 name 字段")

    # 验证硬约束（可选，但如果有则需验证格式）
    for i, constraint in enumerate(config.hard_constraints):
        if "type" not in constraint:
            errors.append(f"硬约束[{i}] 缺少 type 字段")

    # 验证软约束（可选，但如果有则需验证格式）
    for i, constraint in enumerate(config.soft_constraints):
        if "type" not in constraint:
            errors.append(f"软约束[{i}] 缺少 type 字段")
        weight = constraint.get("weight", 1.0)
        if not isinstance(weight, (int, float)) or weight < 0:
            errors.append(f"软约束[{i}] weight 必须为非负数字，实际: {weight}")

    # 验证求解器配置
    if config.solver.timeout_seconds <= 0:
        errors.append(f"solver.timeout_seconds 必须大于0，实际: {config.solver.timeout_seconds}")
    if config.solver.max_iterations <= 0:
        errors.append(f"solver.max_iterations 必须大于0，实际: {config.solver.max_iterations}")

    if errors:
        raise ConfigValidationError(errors)


def _is_valid_date(date_str: str) -> bool:
    """验证日期格式是否有效（YYYY-MM-DD）"""
    if not date_str or len(date_str) != 10:
        return False
    try:
        year, month, day = date_str.split("-")
        year, month, day = int(year), int(month), int(day)
        if year < 1900 or year > 2100:
            return False
        if month < 1 or month > 12:
            return False
        if day < 1 or day > 31:
            return False
        return True
    except (ValueError, AttributeError):
        return False


def save_config(config: Config, yaml_path: str) -> None:
    """
    保存配置到YAML文件

    Args:
        config: 配置对象
        yaml_path: 输出文件路径
    """
    data = {
        "period_start": config.period_start,
        "period_end": config.period_end,
        "employees": config.employees,
        "shift_definitions": config.shift_definitions,
        "hard_constraints": config.hard_constraints,
        "soft_constraints": config.soft_constraints,
        "solver": {
            "timeout_seconds": config.solver.timeout_seconds,
            "max_iterations": config.solver.max_iterations,
            "enable_degraded_mode": config.solver.enable_degraded_mode,
            "degraded_timeout_seconds": config.solver.degraded_timeout_seconds,
        },
        "periods": config.periods,
        "cross_department_support": config.cross_department_support,
        "departments": config.departments,
    }

    os.makedirs(os.path.dirname(yaml_path) or ".", exist_ok=True)
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
