"""配置加载和验证单元测试"""

import os
import tempfile

import pytest

from shift_scheduler.config import (
    Config,
    ConfigValidationError,
    HardConstraintRule,
    SoftConstraintRule,
    SolverConfig,
    _is_valid_date,
    load_config,
    save_config,
    validate_config,
)


class TestSolverConfig:
    """测试求解器配置"""

    def test_solver_config_creation(self):
        """测试求解器配置创建"""
        config = SolverConfig(
            timeout_seconds=60,
            max_iterations=20000,
            enable_degraded_mode=True,
            degraded_timeout_seconds=15,
        )
        assert config.timeout_seconds == 60
        assert config.max_iterations == 20000
        assert config.enable_degraded_mode is True
        assert config.degraded_timeout_seconds == 15

    def test_solver_config_defaults(self):
        """测试求解器配置默认值"""
        config = SolverConfig()
        assert config.timeout_seconds == 30
        assert config.max_iterations == 10000
        assert config.enable_degraded_mode is True
        assert config.degraded_timeout_seconds == 10

    def test_solver_config_from_dict(self):
        """测试从字典创建求解器配置"""
        data = {
            "timeout_seconds": 120,
            "max_iterations": 50000,
            "enable_degraded_mode": False,
            "degraded_timeout_seconds": 30,
        }
        config = SolverConfig.from_dict(data)
        assert config.timeout_seconds == 120
        assert config.max_iterations == 50000
        assert config.enable_degraded_mode is False
        assert config.degraded_timeout_seconds == 30

    def test_solver_config_from_dict_partial(self):
        """测试从部分字典创建求解器配置"""
        data = {"timeout_seconds": 60}
        config = SolverConfig.from_dict(data)
        assert config.timeout_seconds == 60
        assert config.max_iterations == 10000  # 默认值


class TestHardConstraintRule:
    """测试硬约束规则"""

    def test_hard_constraint_rule_creation(self):
        """测试硬约束规则创建"""
        rule = HardConstraintRule(type="qualification_match", params={"required": ["Q001"]})
        assert rule.type == "qualification_match"
        assert rule.params["required"] == ["Q001"]

    def test_hard_constraint_rule_from_dict(self):
        """测试从字典创建硬约束规则"""
        data = {"type": "mutual_exclusion", "params": {"employee_ids": ["E001", "E002"]}}
        rule = HardConstraintRule.from_dict(data)
        assert rule.type == "mutual_exclusion"
        assert rule.params["employee_ids"] == ["E001", "E002"]


class TestSoftConstraintRule:
    """测试软约束规则"""

    def test_soft_constraint_rule_creation(self):
        """测试软约束规则创建"""
        rule = SoftConstraintRule(type="fairness", weight=2.0, params={})
        assert rule.type == "fairness"
        assert rule.weight == 2.0

    def test_soft_constraint_rule_defaults(self):
        """测试软约束规则默认值"""
        rule = SoftConstraintRule(type="preference")
        assert rule.type == "preference"
        assert rule.weight == 1.0
        assert rule.params == {}

    def test_soft_constraint_rule_from_dict(self):
        """测试从字典创建软约束规则"""
        data = {"type": "rest_adequacy", "weight": 1.5, "params": {"min_hours": 12}}
        rule = SoftConstraintRule.from_dict(data)
        assert rule.type == "rest_adequacy"
        assert rule.weight == 1.5
        assert rule.params["min_hours"] == 12


class TestConfig:
    """测试完整配置"""

    def test_config_creation(self):
        """测试配置创建"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        assert config.period_start == "2026-06-01"
        assert config.period_end == "2026-06-30"
        assert len(config.employees) == 1
        assert len(config.shift_definitions) == 1

    def test_config_get_employee_count(self):
        """测试获取员工数量"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[
                {"id": "E001", "name": "张三", "department": "内科"},
                {"id": "E002", "name": "李四", "department": "内科"},
            ],
        )
        assert config.get_employee_count() == 2

    def test_config_get_shift_type_count(self):
        """测试获取班次类型数量"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[],
            shift_definitions=[
                {"type": "day", "name": "白班"},
                {"type": "night", "name": "夜班"},
                {"type": "off", "name": "休息"},
            ],
        )
        assert config.get_shift_type_count() == 3

    def test_config_get_hard_constraint_count(self):
        """测试获取硬约束数量"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[],
            shift_definitions=[],
            hard_constraints=[
                {"type": "qualification_match"},
                {"type": "mutual_exclusion"},
            ],
        )
        assert config.get_hard_constraint_count() == 2

    def test_config_get_soft_constraint_count(self):
        """测试获取软约束数量"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[],
            shift_definitions=[],
            hard_constraints=[],
            soft_constraints=[
                {"type": "fairness"},
                {"type": "preference"},
                {"type": "rest_adequacy"},
            ],
        )
        assert config.get_soft_constraint_count() == 3


class TestIsValidDate:
    """测试日期验证"""

    def test_valid_date_format(self):
        """测试有效日期格式"""
        assert _is_valid_date("2026-06-01") is True
        assert _is_valid_date("2026-12-31") is True
        assert _is_valid_date("2025-01-01") is True

    def test_invalid_date_format(self):
        """测试无效日期格式"""
        assert _is_valid_date("") is False
        assert _is_valid_date("2026-6-1") is False  # 非标准格式
        assert _is_valid_date("2026/06/01") is False
        assert _is_valid_date("06-01-2026") is False
        assert _is_valid_date("2026-06-01 12:00") is False

    def test_invalid_date_values(self):
        """测试无效日期值"""
        assert _is_valid_date("2026-13-01") is False  # 月份无效
        assert _is_valid_date("2026-00-01") is False  # 月份无效
        assert _is_valid_date("2026-06-32") is False  # 日期无效
        assert _is_valid_date("2026-06-00") is False  # 日期无效

    def test_invalid_year(self):
        """测试无效年份"""
        assert _is_valid_date("1800-06-01") is False  # 年份过小
        assert _is_valid_date("2200-06-01") is False  # 年份过大


class TestValidateConfig:
    """测试配置验证"""

    def test_valid_config(self):
        """测试有效配置"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        # 不应抛出异常
        validate_config(config)

    def test_missing_period_start(self):
        """测试缺少period_start"""
        config = Config(
            period_start="",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("period_start" in e for e in exc_info.value.errors)

    def test_missing_period_end(self):
        """测试缺少period_end"""
        config = Config(
            period_start="2026-06-01",
            period_end="",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("period_end" in e for e in exc_info.value.errors)

    def test_invalid_date_order(self):
        """测试日期顺序错误"""
        config = Config(
            period_start="2026-06-30",
            period_end="2026-06-01",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("period_start" in e and "period_end" in e for e in exc_info.value.errors)

    def test_missing_employees(self):
        """测试缺少员工列表"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("employees" in e for e in exc_info.value.errors)

    def test_employee_missing_id(self):
        """测试员工缺少id字段"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("id" in e for e in exc_info.value.errors)

    def test_employee_missing_name(self):
        """测试员工缺少name字段"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("name" in e for e in exc_info.value.errors)

    def test_employee_missing_department(self):
        """测试员工缺少department字段"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("department" in e for e in exc_info.value.errors)

    def test_missing_shift_definitions(self):
        """测试缺少班次定义"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("shift_definitions" in e for e in exc_info.value.errors)

    def test_shift_definition_missing_type(self):
        """测试班次定义缺少type字段"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"name": "白班"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("班次定义" in e and "type" in e for e in exc_info.value.errors)

    def test_shift_definition_missing_name(self):
        """测试班次定义缺少name字段"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day"}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("班次定义" in e and "name" in e for e in exc_info.value.errors)

    def test_invalid_solver_timeout(self):
        """测试无效的求解器超时配置"""
        solver_config = SolverConfig(timeout_seconds=0)
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
            solver=solver_config,
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("timeout" in e for e in exc_info.value.errors)

    def test_invalid_solver_iterations(self):
        """测试无效的求解器迭代次数配置"""
        solver_config = SolverConfig(max_iterations=-1)
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
            solver=solver_config,
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("max_iterations" in e for e in exc_info.value.errors)

    def test_invalid_soft_constraint_weight(self):
        """测试软约束权重无效"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
            soft_constraints=[{"type": "fairness", "weight": -1.0}],
        )
        with pytest.raises(ConfigValidationError) as exc_info:
            validate_config(config)
        assert any("weight" in e for e in exc_info.value.errors)


class TestLoadConfig:
    """测试配置加载"""

    def test_load_config_file_not_found(self):
        """测试配置文件不存在"""
        with pytest.raises(FileNotFoundError):
            load_config("nonexistent_config.yaml")

    def test_load_and_save_config(self):
        """测试保存和加载配置"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[
                {"id": "E001", "name": "张三", "department": "内科"},
                {"id": "E002", "name": "李四", "department": "外科"},
            ],
            shift_definitions=[
                {"type": "day", "name": "白班", "duration_hours": 8},
                {"type": "night", "name": "夜班", "duration_hours": 12},
            ],
            hard_constraints=[{"type": "qualification_match", "params": {}}],
            soft_constraints=[{"type": "fairness", "weight": 1.0, "params": {}}],
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = os.path.join(tmpdir, "test_config.yaml")
            save_config(config, config_path)

            # 验证文件已创建
            assert os.path.exists(config_path)

            # 加载配置
            loaded_config = load_config(config_path)
            assert loaded_config.period_start == "2026-06-01"
            assert loaded_config.period_end == "2026-06-30"
            assert len(loaded_config.employees) == 2
            assert len(loaded_config.shift_definitions) == 2
            assert len(loaded_config.hard_constraints) == 1
            assert len(loaded_config.soft_constraints) == 1

    def test_load_config_with_minimal_data(self):
        """测试加载最小配置"""
        config_data = """
period_start: "2026-06-01"
period_end: "2026-06-30"
employees:
  - id: "E001"
    name: "张三"
    department: "内科"
shift_definitions:
  - type: "day"
    name: "白班"
"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = os.path.join(tmpdir, "minimal_config.yaml")
            with open(config_path, "w", encoding="utf-8") as f:
                f.write(config_data)

            config = load_config(config_path)
            assert config.period_start == "2026-06-01"
            assert config.period_end == "2026-06-30"
            assert len(config.employees) == 1
            assert len(config.shift_definitions) == 1


class TestSaveConfig:
    """测试配置保存"""

    def test_save_config_creates_directory(self):
        """测试保存配置时自动创建目录"""
        config = Config(
            period_start="2026-06-01",
            period_end="2026-06-30",
            employees=[{"id": "E001", "name": "张三", "department": "内科"}],
            shift_definitions=[{"type": "day", "name": "白班"}],
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            nested_path = os.path.join(tmpdir, "subdir", "test_config.yaml")
            save_config(config, nested_path)
            assert os.path.exists(nested_path)
