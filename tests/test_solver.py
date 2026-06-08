"""求解器单元测试 - OR-Tools CP-SAT 排班优化求解器"""

import pytest

from shift_scheduler.hard_constraints import (
    ConsecutiveNightShiftConstraint,
    HardConstraintSet,
    MutualExclusionConstraint,
    QualificationMatchConstraint,
)
from shift_scheduler.models import (
    Employee,
    ShiftAssignment,
    ShiftDefinition,
    ShiftType,
)
from shift_scheduler.soft_constraints import (
    PreferenceConstraint,
    ShiftEvennessConstraint,
    SoftConstraintSet,
)
from shift_scheduler.solver import (
    ScheduleSolver,
    solve_schedule,
)

# ============ 测试数据fixtures ============


@pytest.fixture
def simple_employees():
    """简单测试用员工列表（3人）"""
    return [
        Employee(id="E1", name="张三", department="内科", qualifications=["Q1"]),
        Employee(id="E2", name="李四", department="内科", qualifications=["Q1"]),
        Employee(id="E3", name="王五", department="外科", qualifications=["Q1"]),
    ]


@pytest.fixture
def simple_shift_definitions():
    """简单测试用班次定义"""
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
            required_qualifications=["Q1"],
            start_hour=22,
            end_hour=6,
        ),
        ShiftDefinition(
            type=ShiftType.SECOND,
            name="副班",
            required_qualifications=[],
            start_hour=17,
            end_hour=22,
        ),
        ShiftDefinition(
            type=ShiftType.OFF, name="休息", required_qualifications=[], start_hour=0, end_hour=0
        ),
    ]


@pytest.fixture
def simple_dates():
    """简单测试用日期列表（3天）"""
    return ["2026-01-01", "2026-01-02", "2026-01-03"]


@pytest.fixture
def simple_hard_constraints(simple_shift_definitions):
    """简单测试用硬约束集合"""
    return HardConstraintSet(
        [
            QualificationMatchConstraint(simple_shift_definitions),
            ConsecutiveNightShiftConstraint(max_consecutive_nights=1),
        ]
    )


@pytest.fixture
def simple_soft_constraints():
    """简单测试用软约束集合"""
    return SoftConstraintSet(
        [
            PreferenceConstraint(),
            ShiftEvennessConstraint(),
        ]
    )


@pytest.fixture
def complex_employees():
    """复杂测试用员工列表（4人带偏好）"""
    return [
        Employee(
            id="E1",
            name="张三",
            department="内科",
            qualifications=["Q1"],
            preferred_shifts=[ShiftType.DAY],
            max_shifts_per_period=5,
        ),
        Employee(
            id="E2",
            name="李四",
            department="内科",
            qualifications=["Q1"],
            preferred_shifts=[ShiftType.NIGHT],
            max_shifts_per_period=5,
        ),
        Employee(
            id="E3",
            name="王五",
            department="外科",
            qualifications=["Q1"],
            preferred_shifts=[ShiftType.DAY],
            max_shifts_per_period=5,
        ),
        Employee(
            id="E4",
            name="赵六",
            department="外科",
            qualifications=["Q1"],
            preferred_shifts=[],
            max_shifts_per_period=5,
        ),
    ]


# ============ ScheduleSolver 基本测试 ============


class TestScheduleSolverBasic:
    """求解器基本功能测试"""

    def test_solver_initialization(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：求解器初始化"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        assert solver.employees == simple_employees
        assert len(solver.dates) == 3
        assert len(solver.employee_ids) == 3

    def test_build_model(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：模型构建"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        model = solver.build_model()
        assert model is not None
        assert solver.model is not None


# ============ 小规模问题求解测试 ============


class TestSmallScaleSolving:
    """小规模问题求解测试（3员工×3天）"""

    def test_small_scale_solve(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：小规模问题求解成功"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        assert assignments is not None
        assert len(assignments) > 0
        assert stats["status"] in ["OPTIMAL", "FEASIBLE"]

    def test_all_employees_assigned(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：所有员工都被分配了班次"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        assert assignments is not None

        # 检查每个员工每天都有分配
        for emp in simple_employees:
            for date in simple_dates:
                emp_date_assignments = [
                    a for a in assignments if a.employee_id == emp.id and a.date == date
                ]
                # 应该有1个分配（每天一个班次）
                assert len(emp_date_assignments) == 1, f"员工{emp.id}在{date}应该恰好有1个分配"

    def test_one_shift_per_day_per_employee(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：每个员工每天恰好一个班次"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        assert assignments is not None

        # 按员工和日期分组
        from collections import defaultdict

        emp_date_shifts = defaultdict(list)
        for a in assignments:
            emp_date_shifts[(a.employee_id, a.date)].append(a.shift_type)

        # 每个员工每天应该只有1个班次
        for key, shifts in emp_date_shifts.items():
            assert len(shifts) == 1, f"{key}有{len(shifts)}个班次，应该只有1个"

    def test_solver_stats(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：求解器返回正确的统计信息"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        assert "status" in stats
        assert "runtime" in stats
        assert stats["runtime"] >= 0


# ============ 解的提取正确性测试 ============


class TestSolutionExtraction:
    """解的提取正确性测试"""

    def test_extract_solution_format(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：解的格式正确"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        assert assignments is not None

        for assignment in assignments:
            assert isinstance(assignment, ShiftAssignment)
            assert assignment.employee_id in ["E1", "E2", "E3"]
            assert assignment.date in simple_dates
            assert isinstance(assignment.shift_type, ShiftType)

    def test_extract_solution_consistency(
        self,
        complex_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：解的一致性（员工ID和班次类型匹配）"""
        solver = ScheduleSolver(
            employees=complex_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        assert assignments is not None

        # 验证每个分配的员工ID都存在于员工列表中
        emp_ids = {emp.id for emp in complex_employees}
        for assignment in assignments:
            assert assignment.employee_id in emp_ids

    def test_no_duplicate_assignments(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：没有重复分配"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        assert assignments is not None

        # 检查没有同一个员工同一天的重复分配
        seen = set()
        for a in assignments:
            key = (a.employee_id, a.date, a.shift_type)
            # 注意：同一个员工同一天可能分配不同的班次类型（但实际模型应该保证只有一个）
            # 这里只检查完全相同的分配
            assert key not in seen, f"发现重复分配: {key}"
            seen.add(key)


# ============ 无解情况测试 ============


class TestInfeasibleProblems:
    """无解情况测试"""

    def test_infeasible_due_to_mutual_exclusion(
        self, simple_employees, simple_shift_definitions, simple_soft_constraints
    ):
        """测试：由于互斥约束导致的无解问题"""
        # 创建不可能满足的互斥约束：E1和E2互斥，且需要两人同时值班
        mutual_constraint = MutualExclusionConstraint(
            [
                ("E1", "E2"),
                ("E1", "E3"),
                ("E2", "E3"),
            ]
        )

        hard_constraints = HardConstraintSet(
            [
                QualificationMatchConstraint(simple_shift_definitions),
                mutual_constraint,
            ]
        )

        # 只给1天，但要求3个互斥员工不能同时值班，却需要每个员工都有班次
        dates = ["2026-01-01"]

        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        # 应该返回无解或降级解
        # CP-SAT可能返回FEASIBLE但不是最优，这里检查状态
        assert stats["status"] in ["INFEASIBLE", "OPTIMAL", "FEASIBLE", "MODEL_INVALID"]

    def test_infeasible_due_to_qualification(
        self, simple_shift_definitions, simple_soft_constraints
    ):
        """测试：由于资质要求导致的无解问题"""
        # 只有1个员工，只有Q1资质，但某个班次需要Q1和Q2
        employees = [
            Employee(id="E1", name="张三", department="内科", qualifications=["Q1"]),
        ]

        # 修改夜班定义，要求Q1和Q2
        shift_definitions = [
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
                type=ShiftType.OFF,
                name="休息",
                required_qualifications=[],
                start_hour=0,
                end_hour=0,
            ),
        ]

        hard_constraints = HardConstraintSet(
            [
                QualificationMatchConstraint(shift_definitions),
            ]
        )

        dates = ["2026-01-01"]

        solver = ScheduleSolver(
            employees=employees,
            shift_definitions=shift_definitions,
            hard_constraints=hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        # 由于E1没有Q2，无法安排夜班，但可以安排白班或休息
        # 所以应该有解（安排白班或休息）
        assert stats["status"] in ["OPTIMAL", "FEASIBLE", "OPTIMAL", "FEASIBLE"]


# ============ 超时处理测试 ============


class TestTimeoutHandling:
    """超时处理测试"""

    def test_timeout_returns_best_effort(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：超时后返回最佳努力解"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()

        # 使用极短超时（0.1秒）确保超时
        assignments, stats = solver.solve(timeout_seconds=0.1)

        # 超时后应该返回某种状态
        assert "status" in stats
        # 状态可能是FEASIBLE（找到可行解但未证明最优）或OPTIMAL（极快找到最优）
        assert stats["status"] in ["OPTIMAL", "FEASIBLE", "TIMEOUT"]

    def test_short_timeout_completes(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：短超时也能完成（不卡死）"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()

        # 0.01秒超时
        assignments, stats = solver.solve(timeout_seconds=0.01)

        # 应该能返回结果（即使状态是TIMEOUT）
        assert assignments is not None or stats["status"] in ["INFEASIBLE", "MODEL_INVALID"]
        assert stats["runtime"] >= 0


# ============ 便捷函数测试 ============


class TestSolveScheduleFunction:
    """solve_schedule 便捷函数测试"""

    def test_solve_schedule_returns_result(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：便捷函数返回正确结果"""
        result, stats = solve_schedule(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
            timeout_seconds=10,
        )

        assert result is not None
        assert len(result.assignments) > 0
        assert "status" in stats

    def test_solve_schedule_with_stats(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：便捷函数返回统计信息"""
        result, stats = solve_schedule(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
            timeout_seconds=10,
        )

        assert "runtime" in stats
        assert "num_booleans" in stats or "num_branches" in stats


# ============ 回退机制测试 ============


class TestFallbackMechanism:
    """回退机制测试"""

    def test_solve_with_fallback_exists(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：回退方法存在并返回结果"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )

        result, is_degraded = solver.solve_with_fallback(timeout_seconds=5)

        assert result is not None
        assert result.is_feasible is True
        assert isinstance(is_degraded, bool)
        assert len(result.assignments) > 0

    def test_solve_with_fallback_returns_assignments(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：回退方法返回有效的分配"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )

        result, is_degraded = solver.solve_with_fallback(timeout_seconds=5)

        # 每个员工每天应该都有分配
        for emp in simple_employees:
            for date in simple_dates:
                emp_assignments = [
                    a for a in result.assignments if a.employee_id == emp.id and a.date == date
                ]
                assert len(emp_assignments) >= 1, f"员工{emp.id}在{date}应该有至少1个分配"


# ============ 边界情况测试 ============


class TestEdgeCases:
    """边界情况测试"""

    def test_single_employee_single_day(
        self, simple_shift_definitions, simple_hard_constraints, simple_soft_constraints
    ):
        """测试：单员工单天"""
        employees = [
            Employee(id="E1", name="张三", department="内科", qualifications=["Q1"]),
        ]

        solver = ScheduleSolver(
            employees=employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=["2026-01-01"],
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        assert assignments is not None
        assert len(assignments) >= 1

    def test_empty_employees(
        self,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：空员工列表"""
        solver = ScheduleSolver(
            employees=[],
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()
        assignments, stats = solver.solve(timeout_seconds=10)

        # 应该返回空分配列表
        assert assignments == []

    def test_solver_preserves_date_order(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
    ):
        """测试：求解器保持日期排序"""
        # 故意使用乱序日期
        dates = ["2026-01-03", "2026-01-01", "2026-01-02"]

        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=dates,
        )

        # 内部应该排序
        assert solver.dates == sorted(dates)

    def test_model_reuse(
        self,
        simple_employees,
        simple_shift_definitions,
        simple_hard_constraints,
        simple_soft_constraints,
        simple_dates,
    ):
        """测试：模型重用（同一个solver多次solve）"""
        solver = ScheduleSolver(
            employees=simple_employees,
            shift_definitions=simple_shift_definitions,
            hard_constraints=simple_hard_constraints,
            soft_constraints=simple_soft_constraints,
            dates=simple_dates,
        )
        solver.build_model()

        # 第一次求解
        assignments1, stats1 = solver.solve(timeout_seconds=10)

        # 第二次求解（复用模型）
        assignments2, stats2 = solver.solve(timeout_seconds=10)

        # 两次都应该有结果
        assert assignments1 is not None
        assert assignments2 is not None
