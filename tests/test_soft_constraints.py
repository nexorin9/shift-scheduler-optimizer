"""软约束模块单元测试"""

import pytest

from shift_scheduler.models import (
    Employee,
    ShiftAssignment,
    ShiftType,
)
from shift_scheduler.soft_constraints import (
    ConsecutiveShiftPenaltyConstraint,
    NightShiftEvennessConstraint,
    PreferenceConstraint,
    RestAdequacyConstraint,
    ShiftEvennessConstraint,
    SoftConstraintSet,
    WeekendBalanceConstraint,
)

# ============ 测试数据fixtures ============


@pytest.fixture
def employees():
    """测试用员工列表"""
    return [
        Employee(
            id="E1",
            name="张三",
            department="内科",
            qualifications=["Q1"],
            preferred_shifts=[ShiftType.DAY],
        ),
        Employee(
            id="E2",
            name="李四",
            department="内科",
            qualifications=["Q1"],
            preferred_shifts=[ShiftType.DAY, ShiftType.OFF],
        ),
        Employee(
            id="E3",
            name="王五",
            department="外科",
            qualifications=["Q2"],
            preferred_shifts=[ShiftType.NIGHT],
        ),
        Employee(
            id="E4",
            name="赵六",
            department="外科",
            qualifications=["Q1", "Q2"],
            preferred_shifts=[],
        ),  # 无偏好
    ]


@pytest.fixture
def sample_assignments():
    """测试用班次分配列表"""
    return [
        ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
        ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
        ShiftAssignment(
            employee_id="E1", date="2024-01-03", shift_type=ShiftType.NIGHT
        ),  # 违反偏好
        ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.OFF),
        ShiftAssignment(employee_id="E2", date="2024-01-02", shift_type=ShiftType.DAY),
        ShiftAssignment(employee_id="E3", date="2024-01-01", shift_type=ShiftType.NIGHT),
        ShiftAssignment(employee_id="E3", date="2024-01-02", shift_type=ShiftType.NIGHT),
        ShiftAssignment(employee_id="E3", date="2024-01-03", shift_type=ShiftType.NIGHT),
    ]


# ============ PreferenceConstraint 测试 ============


class TestPreferenceConstraint:
    """偏好约束测试"""

    def test_no_violation(self, employees):
        """测试：完全满足偏好，惩罚为0"""
        constraint = PreferenceConstraint(penalty_per_violation=1.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_with_violation(self, employees):
        """测试：有偏好违反"""
        constraint = PreferenceConstraint(penalty_per_violation=2.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(
                employee_id="E1", date="2024-01-02", shift_type=ShiftType.NIGHT
            ),  # 违反偏好
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 2.0

    def test_no_preference_employee(self, employees):
        """测试：无偏好的员工不产生惩罚"""
        constraint = PreferenceConstraint(penalty_per_violation=1.0)
        assignments = [
            ShiftAssignment(employee_id="E4", date="2024-01-01", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_empty_assignments(self, employees):
        """测试：空分配列表"""
        constraint = PreferenceConstraint()
        penalty = constraint.penalize([], employees)
        assert penalty == 0.0

    def test_get_violation_details(self, employees):
        """测试：获取违规详情"""
        constraint = PreferenceConstraint(penalty_per_violation=1.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
        ]
        details = constraint.get_violation_details(assignments, employees)
        assert len(details) == 1
        assert "张三" in details[0]


# ============ ShiftEvennessConstraint 测试 ============


class TestShiftEvennessConstraint:
    """班次均衡约束测试"""

    def test_perfect_evenness(self, employees):
        """测试：完全均衡，惩罚为0"""
        constraint = ShiftEvennessConstraint(target_std_dev=1.0, penalty_per_unit=2.0)
        # 每人都是2个班次，完全均衡
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E2", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E3", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E3", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="EE4", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E4", date="2024-01-02", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_uneven_shifts(self, employees):
        """测试：不均衡产生惩罚"""
        constraint = ShiftEvennessConstraint(target_std_dev=0.5, penalty_per_unit=2.0)
        # 班次数量差异大
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.DAY),
            # E2, E3, E4 只有休息
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty > 0.0

    def test_off_not_counted(self, employees):
        """测试：休息不计入班次数量"""
        constraint = ShiftEvennessConstraint(target_std_dev=1.0, penalty_per_unit=2.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.OFF),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0  # 只有2个工作班次

    def test_single_employee(self, employees):
        """测试：单人情况不计算标准差"""
        constraint = ShiftEvennessConstraint(target_std_dev=1.0, penalty_per_unit=2.0)
        single_employee = [employees[0]]
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, single_employee)
        assert penalty == 0.0


# ============ NightShiftEvennessConstraint 测试 ============


class TestNightShiftEvennessConstraint:
    """夜班均衡约束测试"""

    def test_balanced_night_shifts(self, employees):
        """测试：夜班均衡（每个员工夜班数相同）"""
        constraint = NightShiftEvennessConstraint(target_std_dev=0.5, penalty_per_unit=3.0)
        # 每个员工都有相同的夜班数（标准差为0）
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E3", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E4", date="2024-01-01", shift_type=ShiftType.NIGHT),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_unbalanced_night_shifts(self, employees):
        """测试：夜班不均衡"""
        constraint = NightShiftEvennessConstraint(target_std_dev=0.5, penalty_per_unit=3.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.NIGHT),
            # E2, E3, E4 无夜班
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty > 0.0

    def test_only_day_shifts(self, employees):
        """测试：只有白班，无夜班惩罚"""
        constraint = NightShiftEvennessConstraint(target_std_dev=0.5, penalty_per_unit=3.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E2", date="2024-01-01", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0


# ============ RestAdequacyConstraint 测试 ============


class TestRestAdequacyConstraint:
    """休息充分约束测试"""

    def test_adequate_rest(self, employees):
        """测试：休息充足"""
        constraint = RestAdequacyConstraint(min_rest_hours=12, penalty_per_violation=2.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.OFF),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_inadequate_rest_after_night(self, employees):
        """测试：夜班后接白班休息不足"""
        constraint = RestAdequacyConstraint(min_rest_hours=12, penalty_per_violation=2.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty > 0.0

    def test_night_to_off_allowed(self, employees):
        """测试：夜班后接休息不算违规"""
        constraint = RestAdequacyConstraint(min_rest_hours=12, penalty_per_violation=2.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.OFF),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_day_to_night_allowed(self, employees):
        """测试：白班后接夜班（假设排班间隔一天）"""
        constraint = RestAdequacyConstraint(min_rest_hours=12, penalty_per_violation=2.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.OFF),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.NIGHT),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_get_violation_details(self, employees):
        """测试：获取违规详情"""
        constraint = RestAdequacyConstraint(min_rest_hours=12, penalty_per_violation=2.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
        ]
        details = constraint.get_violation_details(assignments, employees)
        assert len(details) == 1


# ============ ConsecutiveShiftPenaltyConstraint 测试 ============


class TestConsecutiveShiftPenaltyConstraint:
    """连续班次惩罚约束测试"""

    def test_no_excess_consecutive(self, employees):
        """测试：连续工作天数未超限"""
        constraint = ConsecutiveShiftPenaltyConstraint(
            max_consecutive_days=6, penalty_per_extra_day=1.5
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-05", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-06", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_excess_consecutive_days(self, employees):
        """测试：连续工作超过限制"""
        constraint = ConsecutiveShiftPenaltyConstraint(
            max_consecutive_days=6, penalty_per_extra_day=1.5
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-05", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-06", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-07", shift_type=ShiftType.DAY),  # 第7天
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 1.5

    def test_off_resets_consecutive(self, employees):
        """测试：休息日重置连续计数"""
        constraint = ConsecutiveShiftPenaltyConstraint(
            max_consecutive_days=6, penalty_per_extra_day=1.5
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.OFF),
            ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-05", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-06", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-07", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-08", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_get_violation_details(self, employees):
        """测试：获取违规详情"""
        constraint = ConsecutiveShiftPenaltyConstraint(
            max_consecutive_days=6, penalty_per_extra_day=1.5
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-03", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-04", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-05", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-06", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-07", shift_type=ShiftType.DAY),
        ]
        details = constraint.get_violation_details(assignments, employees)
        assert len(details) >= 1


# ============ WeekendBalanceConstraint 测试 ============


class TestWeekendBalanceConstraint:
    """周末均衡约束测试"""

    def test_balanced_weekends(self, employees):
        """测试：周末班次均衡"""
        constraint = WeekendBalanceConstraint(target_std_dev=1.0, penalty_per_unit=2.0)
        assignments = [
            # 2024-01-06 是周六
            ShiftAssignment(employee_id="E1", date="2024-01-06", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E2", date="2024-01-06", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E3", date="2024-01-06", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E4", date="2024-01-06", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty == 0.0

    def test_unbalanced_weekends(self, employees):
        """测试：周末班次不均衡"""
        constraint = WeekendBalanceConstraint(target_std_dev=0.5, penalty_per_unit=2.0)
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-06", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-07", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-13", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E1", date="2024-01-14", shift_type=ShiftType.DAY),
        ]
        penalty = constraint.penalize(assignments, employees)
        assert penalty > 0.0


# ============ SoftConstraintSet 测试 ============


class TestSoftConstraintSet:
    """软约束集合测试"""

    def test_empty_set(self, employees):
        """测试：空约束集合"""
        constraint_set = SoftConstraintSet()
        penalty = constraint_set.penalize_all([], employees)
        assert penalty == 0.0

    def test_add_constraint(self):
        """测试：添加约束"""
        constraint_set = SoftConstraintSet()
        constraint = PreferenceConstraint()
        constraint_set.add(constraint)
        assert len(constraint_set.constraints) == 1

    def test_penalize_all(self, employees):
        """测试：计算所有惩罚"""
        constraint_set = SoftConstraintSet(
            [
                PreferenceConstraint(penalty_per_violation=1.0),
                ShiftEvennessConstraint(target_std_dev=0.5, penalty_per_unit=2.0),
            ]
        )
        assignments = [
            ShiftAssignment(
                employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT
            ),  # 违反偏好
        ]
        penalty = constraint_set.penalize_all(assignments, employees)
        assert penalty >= 1.0

    def test_get_penalty_breakdown(self, employees):
        """测试：获取惩罚明细"""
        constraint_set = SoftConstraintSet(
            [
                PreferenceConstraint(penalty_per_violation=2.0),
                ShiftEvennessConstraint(target_std_dev=0.5, penalty_per_unit=1.0),
            ]
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
        ]
        breakdown = constraint_set.get_penalty_breakdown(assignments, employees)
        assert "偏好约束" in breakdown
        assert "班次均衡约束" in breakdown

    def test_get_all_violation_details(self, employees):
        """测试：获取所有违规详情"""
        constraint_set = SoftConstraintSet(
            [
                PreferenceConstraint(penalty_per_violation=1.0),
            ]
        )
        assignments = [
            ShiftAssignment(employee_id="E1", date="2024-01-01", shift_type=ShiftType.NIGHT),
        ]
        details = constraint_set.get_all_violation_details(assignments, employees)
        assert "偏好约束" in details
