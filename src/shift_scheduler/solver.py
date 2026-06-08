"""OR-Tools CP-SAT 排班优化求解器"""

import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

from .hard_constraints import HardConstraintSet
from .models import (
    Employee,
    ScheduleResult,
    SchedulingPeriod,
    ShiftAssignment,
    ShiftDefinition,
    ShiftType,
)
from .soft_constraints import SoftConstraintSet

# 日志级别常量
LOG_LEVEL = logging.DEBUG


class ScheduleSolver:
    """基于 OR-Tools CP-SAT 的排班优化求解器"""

    def __init__(
        self,
        employees: List[Employee],
        shift_definitions: List[ShiftDefinition],
        hard_constraints: HardConstraintSet,
        soft_constraints: SoftConstraintSet,
        dates: List[str],
        periods: List[SchedulingPeriod] = None,
        logger: Optional[Any] = None,
    ):
        """
        初始化求解器

        Args:
            employees: 员工列表
            shift_definitions: 班次定义列表
            hard_constraints: 硬约束集合
            soft_constraints: 软约束集合
            dates: 排班日期列表（YYYY-MM-DD格式）
            periods: 排班周期列表（可选，用于多周期排班）
            logger: 日志记录器（可选）
        """
        self.employees = employees
        self.shift_definitions = {sd.type: sd for sd in shift_definitions}
        self.hard_constraints = hard_constraints
        self.soft_constraints = soft_constraints
        self.dates = sorted(dates)
        self.periods = periods or []
        self.logger = logger

        # 员工和班次类型索引
        self.employee_ids = [e.id for e in employees]
        self.employee_idx = {eid: i for i, eid in enumerate(self.employee_ids)}
        self.shift_types = [st for st in ShiftType]
        self.shift_idx = {st: i for i, st in enumerate(self.shift_types)}
        self.date_idx = {d: i for i, d in enumerate(self.dates)}

        # 构建日期到周期的映射
        self.date_to_period_idx: Dict[str, int] = {}
        self.period_idx_map: Dict[int, SchedulingPeriod] = {}
        for period_idx, period in enumerate(self.periods):
            self.period_idx_map[period_idx] = period
            for date in period.get_dates():
                if date in self.date_idx:
                    self.date_to_period_idx[date] = period_idx

        # CP-SAT 模型
        self.model = None
        self.assignments = None  # 3D变量: [emp_idx][date_idx][shift_idx] -> Bool

        # 记录求解开始
        if self.logger:
            self.logger.log_solver_start(
                len(employees), len(dates), len(self.shift_types)
            )

    def build_model(self) -> cp_model.CpModel:
        """
        构建 CP-SAT 模型

        Returns:
            CpModel: 构建好的模型
        """
        model = cp_model.CpModel()

        n_employees = len(self.employees)
        n_dates = len(self.dates)
        n_shift_types = len(self.shift_types)

        # 创建3D决策变量: x[emp][date][shift] = 1 表示该员工在该日期被安排该班次
        self.assignments = {}
        for emp_idx in range(n_employees):
            for date_idx in range(n_dates):
                for shift_idx in range(n_shift_types):
                    self.assignments[(emp_idx, date_idx, shift_idx)] = model.NewBoolVar(
                        f"emp_{emp_idx}_date_{date_idx}_shift_{shift_idx}"
                    )

        if self.logger:
            self.logger.debug(f"创建 {n_employees * n_dates * n_shift_types} 个布尔变量")

        # 约束1: 每天每个员工只能有一个班次（可以是休息）
        for emp_idx in range(n_employees):
            for date_idx in range(n_dates):
                date_shifts = [
                    self.assignments[(emp_idx, date_idx, shift_idx)]
                    for shift_idx in range(n_shift_types)
                ]
                model.AddAtMostOne(date_shifts)

        # 约束2: 每天每个员工必须有班次（不能空着）
        for emp_idx in range(n_employees):
            for date_idx in range(n_dates):
                date_shifts = [
                    self.assignments[(emp_idx, date_idx, shift_idx)]
                    for shift_idx in range(n_shift_types)
                ]
                model.AddExactlyOne(date_shifts)

        if self.logger:
            self.logger.log_constraint_added("每天每人恰好一个班次", f"{n_employees * n_dates} 个约束")

        # 约束3: 资质匹配（硬约束）
        self._add_qualification_constraints(model, n_employees, n_dates)

        # 约束4: 不可用日期约束（硬约束）
        self._add_unavailable_date_constraints(model, n_employees, n_dates)

        # 约束5: 互斥约束（硬约束）
        self._add_mutual_exclusion_constraints(model, n_employees, n_dates)

        # 约束6: 连续夜班限制（硬约束）
        self._add_consecutive_night_constraints(model, n_employees, n_dates)

        # 约束7: 最大班次约束（硬约束）
        self._add_max_shifts_constraints(model, n_employees, n_dates)

        # 约束8: 必需班次覆盖约束（硬约束）
        self._add_coverage_constraints(model, n_employees, n_dates)

        # 约束9: 周期内最少休息天数约束（多周期支持）
        self._add_period_min_rest_constraints(model, n_employees, n_dates)

        # 约束10: 周期内最大班次约束（多周期支持）
        self._add_period_max_shifts_constraints(model, n_employees, n_dates)

        # 添加软约束目标（惩罚项）
        self._add_soft_constraint_objectives(model, n_employees, n_dates)

        self.model = model

        if self.logger:
            n_variables = n_employees * n_dates * n_shift_types
            self.logger.log_model_built(n_variables, n_variables * 3)  # 粗略估计约束数

        return model

    def _add_qualification_constraints(
        self, model: cp_model.CpModel, n_employees: int, n_dates: int
    ):
        """添加资质匹配约束"""
        constraint_count = 0
        for emp_idx, emp in enumerate(self.employees):
            for date_idx in range(n_dates):
                for shift_type, shift_def in self.shift_definitions.items():
                    shift_idx = self.shift_idx[shift_type]
                    required_quals = set(shift_def.required_qualifications)
                    if required_quals:
                        emp_quals = set(emp.qualifications)
                        # 如果员工缺少所需资质，则该班次变量必须为0
                        if not required_quals.issubset(emp_quals):
                            model.Add(self.assignments[(emp_idx, date_idx, shift_idx)] == 0)
                            constraint_count += 1
                            if self.logger:
                                self.logger.log_qualification_constraint(
                                    emp.id, shift_type.name,
                                    f"缺少资质: {required_quals - emp_quals}"
                                )

        if self.logger and constraint_count > 0:
            self.logger.log_constraint_added("资质匹配", f"添加 {constraint_count} 个约束")

    def _add_unavailable_date_constraints(
        self, model: cp_model.CpModel, n_employees: int, n_dates: int
    ):
        """添加不可用日期约束"""
        constraint_count = 0
        for emp_idx, emp in enumerate(self.employees):
            for date in emp.unavailable_dates:
                if date in self.date_idx:
                    date_idx = self.date_idx[date]
                    # 员工在不可用日期不能安排任何非休息班次
                    for shift_type in self.shift_types:
                        if shift_type != ShiftType.OFF:
                            shift_idx = self.shift_idx[shift_type]
                            model.Add(self.assignments[(emp_idx, date_idx, shift_idx)] == 0)
                            constraint_count += 1
                            if self.logger:
                                self.logger.log_unavailable_date_constraint(emp.id, date)

        if self.logger and constraint_count > 0:
            self.logger.log_constraint_added("不可用日期", f"添加 {constraint_count} 个约束")

    def _add_mutual_exclusion_constraints(
        self, model: cp_model.CpModel, n_employees: int, n_dates: int
    ):
        """添加互斥约束"""
        constraint_count = 0
        # 遍历硬约束集合找到互斥约束
        for constraint in self.hard_constraints.constraints:
            if hasattr(constraint, "exclusion_pairs"):
                for emp1_id, emp2_id in constraint.exclusion_pairs:
                    if emp1_id in self.employee_idx and emp2_id in self.employee_idx:
                        emp1_idx = self.employee_idx[emp1_id]
                        emp2_idx = self.employee_idx[emp2_id]
                        for date_idx in range(n_dates):
                            for shift_idx in range(len(self.shift_types)):
                                # 两个人不能在同一班次
                                model.Add(
                                    self.assignments[(emp1_idx, date_idx, shift_idx)]
                                    + self.assignments[(emp2_idx, date_idx, shift_idx)]
                                    <= 1
                                )
                                constraint_count += 1
                                if self.logger:
                                    self.logger.log_mutual_exclusion(
                                        emp1_id, emp2_id, self.dates[date_idx]
                                    )

        if self.logger and constraint_count > 0:
            self.logger.log_constraint_added("互斥约束", f"添加 {constraint_count} 个约束")

    def _add_consecutive_night_constraints(
        self, model: cp_model.CpModel, n_employees: int, n_dates: int
    ):
        """添加连续夜班限制约束"""
        night_idx = self.shift_idx[ShiftType.NIGHT]
        constraint_count = 0

        for emp_idx in range(n_employees):
            for date_idx in range(n_dates - 1):
                # 如果今天安排夜班，明天不能安排夜班
                model.Add(
                    self.assignments[(emp_idx, date_idx, night_idx)]
                    + self.assignments[(emp_idx, date_idx + 1, night_idx)]
                    <= 1
                )
                constraint_count += 1
                if self.logger:
                    self.logger.log_consecutive_night_constraint(
                        self.employees[emp_idx].id, self.dates[date_idx]
                    )

        if self.logger and constraint_count > 0:
            self.logger.log_constraint_added("连续夜班限制", f"添加 {constraint_count} 个约束")

    def _add_max_shifts_constraints(self, model: cp_model.CpModel, n_employees: int, n_dates: int):
        """添加最大班次约束"""
        constraint_count = 0
        for emp_idx, emp in enumerate(self.employees):
            max_shifts = emp.max_shifts_per_period
            if max_shifts is not None and max_shifts > 0:
                # 统计非休息班次数量
                total_shifts = []
                for date_idx in range(n_dates):
                    for shift_type in self.shift_types:
                        if shift_type != ShiftType.OFF:
                            total_shifts.append(
                                self.assignments[(emp_idx, date_idx, self.shift_idx[shift_type])]
                            )
                if total_shifts:
                    model.Add(sum(total_shifts) <= max_shifts)
                    constraint_count += 1
                    if self.logger:
                        self.logger.log_max_shifts_constraint(emp.id, max_shifts)

        if self.logger and constraint_count > 0:
            self.logger.log_constraint_added("最大班次", f"添加 {constraint_count} 个约束")

    def _add_period_min_rest_constraints(
        self, model: cp_model.CpModel, n_employees: int, n_dates: int
    ):
        """添加周期内最少休息天数约束（仅在配置了多周期时生效）"""
        if not self.periods or not self.date_to_period_idx:
            return  # 没有配置多周期，跳过

        off_idx = self.shift_idx[ShiftType.OFF]

        for emp_idx in range(n_employees):
            for period in self.periods:
                period_dates = period.get_dates()
                period_date_indices = [self.date_idx[d] for d in period_dates if d in self.date_idx]

                if not period_date_indices:
                    continue

                # 统计该周期内的休息天数
                rest_vars = [
                    self.assignments[(emp_idx, date_idx, off_idx)]
                    for date_idx in period_date_indices
                ]

                # 约束：该周期内休息天数 >= min_rest_days
                if rest_vars and period.min_rest_days > 0:
                    model.Add(sum(rest_vars) >= period.min_rest_days)

    def _add_period_max_shifts_constraints(
        self, model: cp_model.CpModel, n_employees: int, n_dates: int
    ):
        """添加周期内最大班次约束（仅在配置了多周期时生效）"""
        if not self.periods or not self.date_to_period_idx:
            return  # 没有配置多周期，跳过

        for emp_idx in range(n_employees):
            for period in self.periods:
                if period.max_shifts is None:
                    continue

                period_dates = period.get_dates()
                period_date_indices = [self.date_idx[d] for d in period_dates if d in self.date_idx]

                if not period_date_indices:
                    continue

                # 统计该周期内的非休息班次数量
                shift_vars = []
                for date_idx in period_date_indices:
                    for shift_type in self.shift_types:
                        if shift_type != ShiftType.OFF:
                            shift_vars.append(
                                self.assignments[(emp_idx, date_idx, self.shift_idx[shift_type])]
                            )

                if shift_vars:
                    model.Add(sum(shift_vars) <= period.max_shifts)

    def _add_coverage_constraints(self, model: cp_model.CpModel, n_employees: int, n_dates: int):
        """添加必需班次覆盖约束"""
        for constraint in self.hard_constraints.constraints:
            if hasattr(constraint, "coverage_requirements"):
                coverage = constraint.coverage_requirements
                for (date, dept, shift_type), required_count in coverage.items():
                    if date in self.date_idx and shift_type in self.shift_idx:
                        date_idx = self.date_idx[date]
                        shift_idx = self.shift_idx[shift_type]
                        # 统计该科室具有相应资质的员工
                        qualified_emp_indices = [
                            i
                            for i, e in enumerate(self.employees)
                            if e.department == dept
                            and shift_type in self.shift_definitions
                            and set(
                                self.shift_definitions[shift_type].required_qualifications
                            ).issubset(set(e.qualifications))
                        ]
                        if qualified_emp_indices:
                            shifts = [
                                self.assignments[(emp_idx, date_idx, shift_idx)]
                                for emp_idx in qualified_emp_indices
                            ]
                            model.Add(sum(shifts) >= required_count)

    def _add_soft_constraint_objectives(
        self, model: cp_model.CpModel, n_employees: int, n_dates: int
    ):
        """添加软约束目标函数"""
        penalty_terms = []

        # 1. 偏好约束惩罚
        for constraint in self.soft_constraints.constraints:
            if isinstance(constraint, type) and issubclass(
                constraint.__class__.__bases__[0], object
            ):
                pass  # Skip base class check
        # 简化处理：直接遍历实例
        for emp_idx, emp in enumerate(self.employees):
            for date_idx in range(n_dates):
                for shift_type in emp.preferred_shifts:
                    shift_idx = self.shift_idx[shift_type]
                    # 变量为0时产生惩罚（即不满足偏好时）
                    penalty_var = model.NewIntVar(0, 10, f"pref_penalty_{emp_idx}_{date_idx}")
                    model.Add(
                        penalty_var == 1 - self.assignments[(emp_idx, date_idx, shift_idx)]
                    ).OnlyEnforceIf(self.assignments[(emp_idx, date_idx, shift_idx)])
                    model.Add(penalty_var == 0).OnlyEnforceIf(
                        self.assignments[(emp_idx, date_idx, shift_idx)].Not()
                    )
                    penalty_terms.append(penalty_var)

        # 目标：最小化惩罚项之和
        if penalty_terms:
            model.Minimize(sum(penalty_terms))

    def solve(
        self, model: cp_model.CpModel = None, timeout_seconds: int = 30
    ) -> Tuple[Optional[List[ShiftAssignment]], Dict[str, Any]]:
        """
        求解排班问题

        Args:
            model: CP模型（如果为None则使用build_model构建的模型）
            timeout_seconds: 超时时间（秒）

        Returns:
            Tuple[Optional[List[ShiftAssignment]], Dict[str, Any]]:
                - 班次分配列表（None表示无解）
                - 统计信息字典
        """
        if model is None:
            if self.model is None:
                model = self.build_model()
            else:
                model = self.model

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = timeout_seconds
        solver.parameters.log_search_progress = False

        # 求解
        status = solver.Solve(model)

        stats = {
            "status": solver.StatusName(status),
            "runtime": solver.WallTime(),
            "objective_value": (
                solver.ObjectiveValue() if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None
            ),
            "num_booleans": solver.NumBooleans(),
            "num_branches": solver.NumBranches(),
            "num_conflicts": solver.NumConflicts(),
            "degraded_mode": False,
        }

        # 记录统计信息
        if self.logger:
            self.logger.log_stats(
                stats["num_booleans"],
                stats["num_branches"],
                stats["num_conflicts"]
            )

        # 关键修复：当超时但已有可行解时，提取该解而非返回None
        if status == cp_model.OPTIMAL:
            assignments = self._extract_solution(solver, model)
            if self.logger:
                self.logger.log_solve_status("OPTIMAL", stats["runtime"])
                self.logger.log_feasible_solution(len(assignments))
            return assignments, stats
        elif status == cp_model.FEASIBLE:
            # 超时或达到限制，但仍有可行解 - 返回该解并标记为降级模式
            assignments = self._extract_solution(solver, model)
            stats["degraded_mode"] = True
            stats["status"] = "FEASIBLE_TIMEOUT"
            if self.logger:
                self.logger.log_solve_status("FEASIBLE_TIMEOUT", stats["runtime"], degraded_mode=True)
                self.logger.log_feasible_solution(len(assignments), degraded=True)
            return assignments, stats
        else:
            # 无解（INFEASIBLE）或未知错误
            if self.logger:
                self.logger.log_no_solution()
            return None, stats

    def _extract_solution(
        self, solver: cp_model.CpSolver, model: cp_model.CpModel
    ) -> List[ShiftAssignment]:
        """
        从求解结果中提取班次分配

        Args:
            solver: CP求解器
            model: CP模型

        Returns:
            List[ShiftAssignment]: 班次分配列表
        """
        assignments = []

        for emp_idx, emp in enumerate(self.employees):
            for date_idx, date in enumerate(self.dates):
                for shift_type in self.shift_types:
                    shift_idx = self.shift_idx[shift_type]
                    var = self.assignments[(emp_idx, date_idx, shift_idx)]
                    if solver.Value(var) == 1:
                        assignment = ShiftAssignment(
                            employee_id=emp.id, date=date, shift_type=shift_type
                        )
                        assignments.append(assignment)

        return assignments

    def solve_with_fallback(self, timeout_seconds: int = 30) -> Tuple[ScheduleResult, bool]:
        """
        求解排班问题，带有贪心回退机制

        Args:
            timeout_seconds: 超时时间（秒）

        Returns:
            Tuple[ScheduleResult, bool]:
                - 排班结果
                - 是否降级模式（True表示使用了贪心回退）
        """
        # 尝试 CP-SAT 求解
        assignments, stats = self.solve(timeout_seconds=timeout_seconds)

        if assignments is not None:
            # 检查是否来自超时降级
            is_degraded = stats.get("degraded_mode", False)
            result = ScheduleResult(
                assignments=assignments,
                solver_stats=stats,
                is_feasible=True,
                degraded_mode=is_degraded,
            )

            # 验证硬约束（降级解可能违反约束）
            from .validator import validate_schedule

            validation = validate_schedule(result, self.hard_constraints, self.employees)
            result.violations = validation.violations

            return result, is_degraded

        # CP-SAT 无解，尝试贪心回退
        if self.logger:
            self.logger.log_fallback_triggered("贪心算法")
        assignments = self._greedy_fallback()
        result = ScheduleResult(
            assignments=assignments,
            solver_stats={
                "status": "GREEDY_FALLBACK",
                "runtime": 0,
                "note": "CP-SAT 无解，使用贪心算法回退",
                "degraded_mode": True,
            },
            is_feasible=True,
            degraded_mode=True,
        )

        # 验证硬约束
        from .validator import validate_schedule

        validation = validate_schedule(result, self.hard_constraints, self.employees)
        result.violations = validation.violations

        return result, True

    def _greedy_fallback(self) -> List[ShiftAssignment]:
        """
        贪心算法回退 - 更鲁棒的启发式求解

        策略：
        1. 优先满足资质匹配（硬约束）
        2. 避开不可用日期
        3. 尽量均匀分配班次类型
        4. 避免连续夜班

        Returns:
            List[ShiftAssignment]: 贪心生成的班次分配
        """

        assignments_dict = {}  # (emp_id, date) -> shift_type
        emp_shift_counts = defaultdict(int)  # 跟踪每个员工的班次数量

        # 按科室分组员工，用于平衡分配
        dept_employees = defaultdict(list)
        for emp in self.employees:
            dept_employees[emp.department].append(emp)

        # 构建资质到员工的映射
        qual_to_emps = defaultdict(list)
        for emp in self.employees:
            for qual in emp.qualifications:
                qual_to_emps[qual].append(emp)

        # 跟踪每天每个班次的已分配数量
        date_shift_counts = defaultdict(lambda: defaultdict(int))
        shift_cycle = [ShiftType.DAY, ShiftType.NIGHT, ShiftType.SECOND]

        for date_idx, date in enumerate(self.dates):
            for emp in self.employees:
                # 跳过不可用日期
                if date in emp.unavailable_dates:
                    assignments_dict[(emp.id, date)] = ShiftType.OFF
                    continue

                # 找到该员工可以做的班次（资质匹配）
                qualified_shifts = []
                for shift_type in shift_cycle:
                    shift_def = self.shift_definitions.get(shift_type)
                    if shift_def and shift_def.required_qualifications:
                        required = set(shift_def.required_qualifications)
                        if required.issubset(set(emp.qualifications)):
                            qualified_shifts.append(shift_type)
                    else:
                        # 没有资质要求的班次都可以做
                        qualified_shifts.append(shift_type)

                if not qualified_shifts:
                    # 没有资质匹配，设为休息
                    assignments_dict[(emp.id, date)] = ShiftType.OFF
                    continue

                # 贪心选择：选择当天分配最少的班次类型
                best_shift = None
                min_count = float("inf")
                for shift_type in qualified_shifts:
                    count = date_shift_counts[date][shift_type]
                    if count < min_count:
                        min_count = count
                        best_shift = shift_type

                assignments_dict[(emp.id, date)] = best_shift
                date_shift_counts[date][best_shift] += 1
                emp_shift_counts[emp.id] += 1

        # 检查连续夜班约束（硬约束），如有违规则调整
        for emp in self.employees:
            prev_shift = None
            for date_idx, date in enumerate(self.dates):
                current_shift = assignments_dict.get((emp.id, date))
                if current_shift == ShiftType.NIGHT and prev_shift == ShiftType.NIGHT:
                    # 违反连续夜班约束，尝试调整为白班
                    if ShiftType.DAY in self._get_qualified_shifts(emp, date):
                        assignments_dict[(emp.id, date)] = ShiftType.DAY
                prev_shift = current_shift

        # 转换为列表
        assignments = []
        for (emp_id, date), shift_type in assignments_dict.items():
            assignment = ShiftAssignment(employee_id=emp_id, date=date, shift_type=shift_type)
            assignments.append(assignment)

        return assignments

    def _get_qualified_shifts(self, emp: Employee, date: str) -> List[ShiftType]:
        """获取员工在指定日期可以做的班次（资质匹配）"""
        qualified = []
        for shift_type, shift_def in self.shift_definitions.items():
            if shift_type == ShiftType.OFF:
                qualified.append(shift_type)
                continue
            if shift_def.required_qualifications:
                required = set(shift_def.required_qualifications)
                if required.issubset(set(emp.qualifications)):
                    qualified.append(shift_type)
            else:
                qualified.append(shift_type)
        return qualified


def solve_schedule(
    employees: List[Employee],
    shift_definitions: List[ShiftDefinition],
    hard_constraints: HardConstraintSet,
    soft_constraints: SoftConstraintSet,
    dates: List[str],
    timeout_seconds: int = 30,
    logger: Optional[Any] = None,
) -> Tuple[Optional[ScheduleResult], Dict[str, Any]]:
    """
    便捷函数：求解排班问题

    Args:
        employees: 员工列表
        shift_definitions: 班次定义列表
        hard_constraints: 硬约束集合
        soft_constraints: 软约束集合
        dates: 排班日期列表
        timeout_seconds: 超时时间
        logger: 日志记录器（可选）

    Returns:
        Tuple[Optional[ScheduleResult], Dict[str, Any]]: 排班结果和统计信息
    """
    solver = ScheduleSolver(
        employees=employees,
        shift_definitions=shift_definitions,
        hard_constraints=hard_constraints,
        soft_constraints=soft_constraints,
        dates=dates,
        logger=logger,
    )
    solver.build_model()
    assignments, stats = solver.solve(timeout_seconds=timeout_seconds)

    if assignments is None:
        return None, stats

    result = ScheduleResult(assignments=assignments, solver_stats=stats, is_feasible=True)

    return result, stats
