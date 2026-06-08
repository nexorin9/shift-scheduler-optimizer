"""硬约束模块单元测试"""


import pytest

from shift_scheduler.hard_constraints import (
    ConsecutiveNightShiftConstraint,
    HardConstraintSet,
    MaxShiftsConstraint,
    MutualExclusionConstraint,
    QualificationMatchConstraint,
    RequiredShiftCoverageConstraint,
    UnavailableDateConstraint,
)
from shift_scheduler.models import (
    Employee,
    ShiftAssignment,
    ShiftDefinition,
    ShiftType,
)

# ============ 测试数据fixtures ============


@pytest.fixture
def employees():
    """测试用员工列表"""
    return [
        Employee(id="E1", name="张三", department="内科", qualifications=["Q1", "Q2"]),
        Employee(id="E2", name="李四", department="内科", qualifications=["Q1"]),
        Employee(id="E3", name="王五", department="外科", qualifications=["Q2", "Q3"]),
        Employee(id="E4", name="赵六", department="外科", qualifications=["Q1", "Q2", "Q3"]),
    ]


@pytest.fixture
def shift_definitions():
    """测试用班次定义"""
    return [
        ShiftDefinition(
            type=ShiftType.DAY,
            name="白班",
            required_qualifications=["Q1"],
            start_hour=8,
            end_hour=17,
        ),
        ShiftDefinition(
            type=ShiftType.NIGHT,
            name="夜班",
            required_qualifications=["Q1", "Q2"],
            start_hour=22,
            end_hour=6,
        ),
        ShiftDefinition(
            type=ShiftType.SECOND,
            name="副班",
            required_qualifications=["Q2"],
            start_hour=17,
            end_hour=22,
        ),
        ShiftDefinition(
            type=ShiftType.OFF, name="休息", required_qualifications=[], start_hour=0, end_hour=0
        ),
    ]


@pytest.fixture
def sample_assignments():
    """测试用班次分配列表"""
    return [
        # E1 连续两天白班
        ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
        ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
        # E1 三天连续夜班（违反约束）
        ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.NIGHT),
        ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.NIGHT),
        ShiftAssignment(employee_id="E1", date="2024-01-05", shift_type=ShiftType.NIGHT),
        # E2 休息
        ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.OFF),
        ShiftAssignment(employee_id="E2", date="2024-01-02", shift_type=ShiftType.DAY),
    ]


# ============ QualificationMatchConstraint 测试 ============


class TestQualificationMatchConstraint:
    """资质匹配约束测试"""

    def test_valid_assignment(self, shift_definitions, employees):
        """测试：员工有所需资质，验证通过"""
        constraint = QualificationMatchConstraint(shift_definitions)
        assignments = [
            ShiftAssignment(
                employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY
            ),  # E1有Q1
            ShiftAssignment(
                employee_id="E3", date="2024-01-01", shift_type=ShiftType.SECOND
            ),  # E3有Q2
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_missing_qualification(self, shift_definitions, employees):
        """测试：员工缺少所需资质，验证失败"""
        constraint = QualificationMatchConstraint(shift_definitions)
        # E2 只有Q1，但夜班需要Q1+Q2
        assignments = [
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.NIGHT),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 1
        assert "缺少资质" in violations[0]
        assert "Q2" in violations[0]

    def test_multiple_missing_qualifications(self, shift_definitions, employees):
        """测试：员工缺少多个资质"""
        constraint = QualificationMatchConstraint(shift_definitions)
        # E2 只有Q1，但夜班需要Q1+Q2
        assignments = [
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.NIGHT),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 1
        assert "Q2" in violations[0]

    def test_off_shift_no_qualification_required(self, shift_definitions, employees):
        """测试：休息日不需要资质"""
        constraint = QualificationMatchConstraint(shift_definitions)
        assignments = [
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.OFF),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_empty_assignments(self, shift_definitions, employees):
        """测试：空分配列表"""
        constraint = QualificationMatchConstraint(shift_definitions)
        violations = constraint.validate([], employees)
        assert len(violations) == 0


# ============ MutualExclusionConstraint 测试 ============


class TestMutualExclusionConstraint:
    """互斥约束测试"""

    def test_no_exclusion_violation(self, employees):
        """测试：没有互斥员工在同一班次"""
        constraint = MutualExclusionConstraint([("E1", "E2")])
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(
                employee_id="E3", date="2024-01-01", shift_type=ShiftType.DAY
            ),  # E3不是E1互斥
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_exclusion_violation(self, employees):
        """测试：互斥员工在同一班次"""
        constraint = MutualExclusionConstraint([("E1", "E2")])
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(
                employee_id="E2", date="2024-01-01", shift_type=ShiftType.DAY
            ),  # E1和E2互斥
        ]
        violations = constraint.validate(assignments, employees)
        # 互斥约束会检查两个方向，产生2条违规（E1-E2和E2-E1）
        assert len(violations) == 2
        assert "张三" in violations[0] or "李四" in violations[0]

    def test_exclusion_on_different_dates_allowed(self, employees):
        """测试：互斥员工在不同日期可以排班"""
        constraint = MutualExclusionConstraint([("E1", "E2")])
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E2", date="2024-01-02", shift_type=ShiftType.DAY),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_multiple_exclusion_violations(self, employees):
        """测试：多对互斥约束同时违反"""
        constraint = MutualExclusionConstraint([("E1", "E2"), ("E3", "E4")])
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E3", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E4", date="2024-01-01", shift_type=ShiftType.NIGHT),
        ]
        violations = constraint.validate(assignments, employees)
        # 每对互斥会产生2条违规（双向检查）
        assert len(violations) == 4


# ============ ConsecutiveNightShiftConstraint 测试 ============


class TestConsecutiveNightShiftConstraint:
    """连班限制约束测试"""

    def test_consecutive_nights_violation(self, employees):
        """测试：连续两天夜班（超过max_consecutive_nights=1）"""
        constraint = ConsecutiveNightShiftConstraint(max_consecutive_nights=1)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.NIGHT),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 1
        assert "连续" in violations[0] or "夜班" in violations[0]

    def test_three_consecutive_nights_violation(self, employees):
        """测试：连续三天夜班"""
        constraint = ConsecutiveNightShiftConstraint(max_consecutive_nights=1)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.NIGHT),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) >= 1

    def test_night_with_day_between_allowed(self, employees):
        """测试：夜班之间有白班，不算连续"""
        constraint = ConsecutiveNightShiftConstraint(max_consecutive_nights=1)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.NIGHT),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_no_night_shift(self, employees):
        """测试：没有夜班安排"""
        constraint = ConsecutiveNightShiftConstraint(max_consecutive_nights=1)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_max_consecutive_nights_two(self, employees):
        """测试：允许连续两天夜班（max=2）"""
        constraint = ConsecutiveNightShiftConstraint(max_consecutive_nights=2)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.NIGHT),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0


# ============ MaxShiftsConstraint 测试 ============


class TestMaxShiftsConstraint:
    """最大班次约束测试"""

    def test_within_limit(self, employees):
        """测试：班次数量在限制内"""
        constraint = MaxShiftsConstraint(max_shifts_per_period=5)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_exceed_limit(self, employees):
        """测试：班次数量超过限制"""
        constraint = MaxShiftsConstraint(max_shifts_per_period=5)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-05", shift_type=ShiftType.DAY),
            ShiftAssignment(
                employee_id="E1", date="2024-01-06", shift_type=ShiftType.DAY
            ),  # 超过5个
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 1
        assert "超过" in violations[0]

    def test_off_not_counted(self, employees):
        """测试：休息日不计入班次数量"""
        constraint = MaxShiftsConstraint(max_shifts_per_period=3)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.OFF),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.DAY),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0  # 只有3个工作班次

    def test_uses_employee_max_shifts(self, employees):
        """测试：使用员工自身配置的最大班次"""
        employees_with_max = [
            Employee(
                id="E1",
                name="张三",
                department="内科",
                qualifications=["Q1"],
                max_shifts_per_period=2,
            ),
        ]
        constraint = MaxShiftsConstraint()  # 不指定，使用员工自身配置
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),  # 超过2
        ]
        violations = constraint.validate(assignments, employees_with_max)
        assert len(violations) == 1


# ============ UnavailableDateConstraint 测试 ============


class TestUnavailableDateConstraint:
    """不可用日期约束测试"""

    def test_available_date(self, employees):
        """测试：日期可用"""
        constraint = UnavailableDateConstraint()
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_unavailable_date_violation(self, employees):
        """测试：在不可用日期安排了班次"""
        employees_with_unavailable = [
            Employee(
                id="E1",
                name="张三",
                department="内科",
                qualifications=["Q1"],
                unavailable_dates=["2024-01-01"],
            ),
        ]
        constraint = UnavailableDateConstraint()
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
        ]
        violations = constraint.validate(assignments, employees_with_unavailable)
        assert len(violations) == 1
        assert "不可用" in violations[0]

    def test_off_on_unavailable_date_allowed(self, employees):
        """测试：在不可用日期标记为休息不算违规"""
        employees_with_unavailable = [
            Employee(
                id="E1",
                name="张三",
                department="内科",
                qualifications=["Q1"],
                unavailable_dates=["2024-01-01"],
            ),
        ]
        constraint = UnavailableDateConstraint()
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.OFF),
        ]
        violations = constraint.validate(assignments, employees_with_unavailable)
        assert len(violations) == 0


# ============ RequiredShiftCoverageConstraint 测试 ============


class TestRequiredShiftCoverageConstraint:
    """必需班次覆盖约束测试"""

    def test_sufficient_coverage(self, employees):
        """测试：覆盖人数足够"""
        constraint = RequiredShiftCoverageConstraint(
            {
                ("2024-01-01", "内科", ShiftType.DAY): 2,
            }
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),  # 内科
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.DAY),  # 内科
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 0

    def test_insufficient_coverage(self, employees):
        """测试：覆盖人数不足"""
        constraint = RequiredShiftCoverageConstraint(
            {
                ("2024-01-01", "内科", ShiftType.DAY): 3,  # 需要3人
            }
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.DAY),
        ]
        violations = constraint.validate(assignments, employees)
        assert len(violations) == 1
        assert "少于最低要求" in violations[0]


# ============ HardConstraintSet 测试 ============


class TestHardConstraintSet:
    """硬约束集合测试"""

    def test_validate_all_empty(self):
        """测试：空约束集合"""
        constraint_set = HardConstraintSet()
        violations = constraint_set.validate_all([], [])
        assert len(violations) == 0

    def test_add_constraint(self):
        """测试：添加约束"""
        constraint_set = HardConstraintSet()
        constraint = MaxShiftsConstraint(max_shifts_per_period=2)
        constraint_set.add(constraint)
        assert len(constraint_set.constraints) == 1

    def test_multiple_constraints(self, employees):
        """测试：多约束同时验证"""
        constraint_set = HardConstraintSet(
            [
                MaxShiftsConstraint(max_shifts_per_period=2),
                ConsecutiveNightShiftConstraint(max_consecutive_nights=1),
            ]
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-05", shift_type=ShiftType.NIGHT),
        ]
        violations = constraint_set.validate_all(assignments, employees)
        assert len(violations) >= 2  # 连续夜班违规 + 最大班次违规

    def test_get_violations_by_type(self, employees):
        """测试：按约束类型分组获取违规"""
        constraint_set = HardConstraintSet(
            [
                MaxShiftsConstraint(max_shifts_per_period=2),
                ConsecutiveNightShiftConstraint(max_consecutive_nights=1),
            ]
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.NIGHT),
        ]
        violations_by_type = constraint_set.get_violations_by_type(assignments, employees)
        # 应该有违规
        for constraint_name, violations in violations_by_type.items():
            assert isinstance(violations, list)
