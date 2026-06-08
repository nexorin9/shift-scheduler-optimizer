"""求解统计信息收集和报告模块"""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from .models import ScheduleResult


@dataclass
class SolverStats:
    """求解器统计信息"""

    status: str = "UNKNOWN"  # 求解状态
    runtime: float = 0.0  # 运行时间（秒）
    objective_value: Optional[float] = None  # 目标函数值
    num_booleans: int = 0  # 布尔变量数量
    num_branches: int = 0  # 分支数量
    num_conflicts: int = 0  # 冲突数量
    objective_bound: Optional[float] = None  # 目标函数边界
    is_feasible: bool = False  # 是否可行
    degraded_mode: bool = False  # 是否降级模式
    timestamp: str = ""  # 求解时间戳

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SolverStats":
        """从字典创建"""
        return cls(**data)

    def to_json(self, indent: int = 2) -> str:
        """导出为 JSON 字符串"""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


@dataclass
class ScheduleStats:
    """排班统计信息"""

    total_assignments: int = 0  # 总分配数
    employee_count: int = 0  # 员工数
    date_count: int = 0  # 天数
    shift_type_counts: Dict[str, int] = field(default_factory=dict)  # 各班次类型数量
    department_coverage: Dict[str, int] = field(default_factory=dict)  # 各科室覆盖人数

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "total_assignments": self.total_assignments,
            "employee_count": self.employee_count,
            "date_count": self.date_count,
            "shift_type_counts": self.shift_type_counts,
            "department_coverage": self.department_coverage,
        }

    @classmethod
    def from_result(cls, result: ScheduleResult, employees: List) -> "ScheduleStats":
        """从排班结果生成统计信息"""
        shift_counts = {}
        dept_coverage: Dict[str, int] = {}

        # 统计班次类型
        for assignment in result.assignments:
            shift_val = assignment.shift_type.value
            shift_counts[shift_val] = shift_counts.get(shift_val, 0) + 1

        # 统计科室覆盖
        emp_depts = {e.id: e.department for e in employees}
        for assignment in result.assignments:
            dept = emp_depts.get(assignment.employee_id, "未知")
            dept_coverage[dept] = dept_coverage.get(dept, 0) + 1

        # 获取唯一员工和日期
        unique_employees = len(set(a.employee_id for a in result.assignments))
        unique_dates = len(set(a.date for a in result.assignments))

        return cls(
            total_assignments=len(result.assignments),
            employee_count=unique_employees,
            date_count=unique_dates,
            shift_type_counts=shift_counts,
            department_coverage=dept_coverage,
        )


@dataclass
class ConstraintStats:
    """约束统计信息"""

    hard_constraints_count: int = 0  # 硬约束数量
    soft_constraints_count: int = 0  # 软约束数量
    violations_count: int = 0  # 违规数量
    violation_details: List[str] = field(default_factory=list)  # 违规详情

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "hard_constraints_count": self.hard_constraints_count,
            "soft_constraints_count": self.soft_constraints_count,
            "violations_count": self.violations_count,
            "violation_details": self.violation_details,
        }


@dataclass
class FullStatsReport:
    """完整统计报告"""

    solver_stats: SolverStats
    schedule_stats: ScheduleStats
    constraint_stats: ConstraintStats

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "solver_stats": self.solver_stats.to_dict(),
            "schedule_stats": self.schedule_stats.to_dict(),
            "constraint_stats": self.constraint_stats.to_dict(),
        }

    def to_json(self, indent: int = 2) -> str:
        """导出为 JSON 字符串"""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def save_to_file(self, filepath: str):
        """保存到文件"""
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(self.to_json())

    @classmethod
    def from_schedule_result(
        cls,
        result: ScheduleResult,
        employees: List,
        hard_constraints_count: int = 0,
        soft_constraints_count: int = 0,
    ) -> "FullStatsReport":
        """从排班结果生成完整报告"""
        # 构建求解器统计
        solver_stats_dict = result.solver_stats.copy() if result.solver_stats else {}
        solver_stats = SolverStats(
            status=solver_stats_dict.get("status", "UNKNOWN"),
            runtime=solver_stats_dict.get("runtime", 0.0),
            objective_value=solver_stats_dict.get("objective_value"),
            num_booleans=solver_stats_dict.get("num_booleans", 0),
            num_branches=solver_stats_dict.get("num_branches", 0),
            num_conflicts=solver_stats_dict.get("num_conflicts", 0),
            objective_bound=solver_stats_dict.get("objective_bound"),
            is_feasible=result.is_feasible,
            degraded_mode=result.degraded_mode,
            timestamp=datetime.now().isoformat(),
        )

        # 构建排班统计
        schedule_stats = ScheduleStats.from_result(result, employees)

        # 构建约束统计
        constraint_stats = ConstraintStats(
            hard_constraints_count=hard_constraints_count,
            soft_constraints_count=soft_constraints_count,
            violations_count=len(result.violations),
            violation_details=result.violations[:10],  # 最多保留10条违规详情
        )

        return cls(
            solver_stats=solver_stats,
            schedule_stats=schedule_stats,
            constraint_stats=constraint_stats,
        )


def collect_solver_stats(result: ScheduleResult) -> SolverStats:
    """从排班结果收集求解器统计"""
    stats_dict = result.solver_stats.copy() if result.solver_stats else {}
    return SolverStats(
        status=stats_dict.get("status", "UNKNOWN"),
        runtime=stats_dict.get("runtime", 0.0),
        objective_value=stats_dict.get("objective_value"),
        num_booleans=stats_dict.get("num_booleans", 0),
        num_branches=stats_dict.get("num_branches", 0),
        num_conflicts=stats_dict.get("num_conflicts", 0),
        objective_bound=stats_dict.get("objective_bound"),
        is_feasible=result.is_feasible,
        degraded_mode=result.degraded_mode,
        timestamp=datetime.now().isoformat(),
    )


def format_stats_summary(result: ScheduleResult, employees: List) -> str:
    """格式化统计摘要为可读字符串"""
    stats = collect_solver_stats(result)

    lines = []
    lines.append("=" * 50)
    lines.append("           求解统计摘要")
    lines.append("=" * 50)

    # 求解状态
    status_icon = "✓" if stats.is_feasible else "✗"
    status_text = "可行" if stats.is_feasible else "不可行"
    if stats.degraded_mode:
        status_text += " (降级模式)"
    lines.append(f"  状态: {status_icon} {stats.status} - {status_text}")

    # 运行时间
    if stats.runtime > 0:
        lines.append(f"  运行时间: {stats.runtime:.3f} 秒")

    # 目标函数值
    if stats.objective_value is not None:
        lines.append(f"  目标函数值: {stats.objective_value:.2f}")

    # 布尔变量和分支
    if stats.num_booleans > 0:
        lines.append(f"  布尔变量: {stats.num_booleans:,}")
    if stats.num_branches > 0:
        lines.append(f"  分支数: {stats.num_branches:,}")

    # 排班统计
    schedule_stats = ScheduleStats.from_result(result, employees)
    lines.append("")
    lines.append("  排班统计:")
    lines.append(f"    总分配数: {schedule_stats.total_assignments}")
    lines.append(f"    员工数: {schedule_stats.employee_count}")
    lines.append(f"    天数: {schedule_stats.date_count}")

    # 班次分布
    if schedule_stats.shift_type_counts:
        lines.append("    班次分布:")
        for shift_type, count in sorted(schedule_stats.shift_type_counts.items()):
            lines.append(f"      {shift_type}: {count}")

    # 违规
    if result.violations:
        lines.append(f"  违规数: {len(result.violations)}")
        for v in result.violations[:3]:
            lines.append(f"    - {v}")
        if len(result.violations) > 3:
            lines.append(f"    ... 还有 {len(result.violations) - 3} 条")

    lines.append("=" * 50)

    return "\n".join(lines)


def export_stats_to_json(result: ScheduleResult, employees: List, output_path: str):
    """导出统计信息到 JSON 文件"""
    report = FullStatsReport.from_schedule_result(result, employees)
    report.save_to_file(output_path)
