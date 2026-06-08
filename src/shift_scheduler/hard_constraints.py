"""硬约束规则库 - 必须满足的约束"""

from collections import defaultdict
from typing import Dict, List, Set, Tuple

from .models import (
    ConstraintType,
    Employee,
    HardConstraint,
    ShiftAssignment,
    ShiftDefinition,
    ShiftType,
)


class QualificationMatchConstraint(HardConstraint):
    """资质匹配约束 - 员工资质必须覆盖班次要求"""

    def __init__(self, shift_definitions: List[ShiftDefinition]):
        """
        初始化资质匹配约束

        Args:
            shift_definitions: 班次定义列表，包含每个班次所需的资质
        """
        self.shift_definitions = {sd.type: sd for sd in shift_definitions}
        super().__init__(
            name="资质匹配约束",
            constraint_type=ConstraintType.HARD,
            description="员工必须具有班次所需的资质才能安排该班次",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证资质匹配约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 构建员工资质字典
        emp_qualifications: Dict[str, Set[str]] = defaultdict(set)
        for emp in employees:
            emp_qualifications[emp.id] = set(emp.qualifications)

        for assignment in assignments:
            emp_id = assignment.employee_id
            shift_type = assignment.shift_type

            # 获取该班次所需的资质
            if shift_type in self.shift_definitions:
                required_quals = set(self.shift_definitions[shift_type].required_qualifications)

                # 获取员工资质
                employee_quals = emp_qualifications.get(emp_id, set())

                # 检查是否覆盖所有所需资质
                missing_quals = required_quals - employee_quals
                if missing_quals:
                    emp_name = next((e.name for e in employees if e.id == emp_id), emp_id)
                    shift_name = self.shift_definitions[shift_type].name
                    violations.append(
                        f"员工「{emp_name}」(ID:{emp_id})安排{shift_name}时缺少资质: {', '.join(missing_quals)}"
                    )

        return violations


class MutualExclusionConstraint(HardConstraint):
    """互斥约束 - 某些员工不能连续或同一班次"""

    def __init__(self, exclusion_rules: List[Tuple[str, str]]):
        """
        初始化互斥约束

        Args:
            exclusion_rules: 互斥规则列表，每条规则为 (employee_id_1, employee_id_2)
                           表示这两个员工不能安排在同一班次
        """
        self.exclusion_rules = exclusion_rules
        # 构建互斥查找表
        self.exclusion_pairs: Set[Tuple[str, str]] = set()
        for e1, e2 in exclusion_rules:
            self.exclusion_pairs.add((e1, e2))
            self.exclusion_pairs.add((e2, e1))

        super().__init__(
            name="互斥约束",
            constraint_type=ConstraintType.HARD,
            description="某些员工不能安排在同一班次",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证互斥约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 按日期分组班次
        date_assignments: Dict[str, List[ShiftAssignment]] = defaultdict(list)
        for assignment in assignments:
            date_assignments[assignment.date].append(assignment)

        # 构建员工姓名查找表
        emp_names: Dict[str, str] = {e.id: e.name for e in employees}

        # 检查每一天的互斥约束
        for date, day_assignments in date_assignments.items():
            # 获取该日期所有员工的ID集合
            assigned_emp_ids = {a.employee_id for a in day_assignments}

            # 检查所有互斥对
            for emp1_id, emp2_id in self.exclusion_pairs:
                if emp1_id in assigned_emp_ids and emp2_id in assigned_emp_ids:
                    emp1_name = emp_names.get(emp1_id, emp1_id)
                    emp2_name = emp_names.get(emp2_id, emp2_id)
                    violations.append(
                        f"日期{date}：员工「{emp1_name}」和「{emp2_name}」不能安排在同一班次（互斥约束）"
                    )

        return violations


class ConsecutiveNightShiftConstraint(HardConstraint):
    """连班限制约束 - 同一员工不能连续两天值夜班"""

    def __init__(self, max_consecutive_nights: int = 1):
        """
        初始化连班限制约束

        Args:
            max_consecutive_nights: 允许的最大连续夜班天数，默认1天（即不能连续两天）
        """
        self.max_consecutive_nights = max_consecutive_nights
        super().__init__(
            name="连班限制约束",
            constraint_type=ConstraintType.HARD,
            description=f"同一员工不能连续超过{self.max_consecutive_nights}天值夜班",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证连班限制约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 按员工分组并按日期排序
        emp_assignments: Dict[str, List[ShiftAssignment]] = defaultdict(list)
        for assignment in assignments:
            emp_assignments[assignment.employee_id].append(assignment)

        # 对每个员工的排班按日期排序
        for emp_id in emp_assignments:
            emp_assignments[emp_id].sort(key=lambda a: a.date)

        # 构建员工姓名查找表
        emp_names: Dict[str, str] = {e.id: e.name for e in employees}

        # 检查每个员工的连续夜班情况
        for emp_id, emp_schedules in emp_assignments.items():
            consecutive_count = 0

            for i, assignment in enumerate(emp_schedules):
                if assignment.shift_type == ShiftType.NIGHT:
                    consecutive_count += 1
                    if consecutive_count > self.max_consecutive_nights:
                        emp_name = emp_names.get(emp_id, emp_id)
                        # 找到连续夜班的起始日期
                        start_idx = i - consecutive_count + 1
                        start_date = emp_schedules[start_idx].date
                        end_date = assignment.date
                        violations.append(
                            f"员工「{emp_name}」(ID:{emp_id})在{start_date}至{end_date}期间连续{consecutive_count}天值夜班，超过限制（最多{self.max_consecutive_nights}天）"
                        )
                else:
                    consecutive_count = 0

        return violations


class MaxShiftsConstraint(HardConstraint):
    """最大班次约束 - 单人最多N个班次/周期"""

    def __init__(self, max_shifts_per_period: int = None):
        """
        初始化最大班次约束

        Args:
            max_shifts_per_period: 周期内最大班次数量，默认使用员工自身配置
        """
        self.max_shifts_per_period = max_shifts_per_period
        super().__init__(
            name="最大班次约束",
            constraint_type=ConstraintType.HARD,
            description="单人周期内班次数量不能超过限制",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证最大班次约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 统计每人班次数量（不含休息）
        shift_counts: Dict[str, int] = defaultdict(int)
        for assignment in assignments:
            if assignment.shift_type != ShiftType.OFF:
                shift_counts[assignment.employee_id] += 1

        # 构建员工最大班次查找表
        emp_max_shifts: Dict[str, int] = {}
        for emp in employees:
            if self.max_shifts_per_period is not None:
                emp_max_shifts[emp.id] = self.max_shifts_per_period
            else:
                emp_max_shifts[emp.id] = emp.max_shifts_per_period

        # 检查每个员工
        for emp_id, count in shift_counts.items():
            max_allowed = emp_max_shifts.get(emp_id, 10)  # 默认10
            if count > max_allowed:
                emp_name = next((e.name for e in employees if e.id == emp_id), emp_id)
                violations.append(
                    f"员工「{emp_name}」(ID:{emp_id})周期内共安排{count}个班次，超过最大限制{max_allowed}个"
                )

        return violations


class UnavailableDateConstraint(HardConstraint):
    """不可用日期约束 - 员工在特定日期不能安排班次"""

    def __init__(self):
        """初始化不可用日期约束"""
        super().__init__(
            name="不可用日期约束",
            constraint_type=ConstraintType.HARD,
            description="员工在标记为不可用的日期不能安排班次",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证不可用日期约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 构建员工不可用日期字典
        emp_unavailable: Dict[str, Set[str]] = defaultdict(set)
        for emp in employees:
            emp_unavailable[emp.id] = set(emp.unavailable_dates)

        for assignment in assignments:
            if assignment.shift_type == ShiftType.OFF:
                continue  # 休息日不算违规

            emp_id = assignment.employee_id
            date = assignment.date

            if date in emp_unavailable.get(emp_id, set()):
                emp_name = next((e.name for e in employees if e.id == emp_id), emp_id)
                violations.append(
                    f"员工「{emp_name}」(ID:{emp_id})在{date}被标记为不可用，但仍安排了班次"
                )

        return violations


class RequiredShiftCoverageConstraint(HardConstraint):
    """必需班次覆盖约束 - 每天每个科室必须至少有N人值班"""

    def __init__(self, coverage_requirements: Dict[Tuple[str, ShiftType], int]):
        """
        初始化必需班次覆盖约束

        Args:
            coverage_requirements: 覆盖要求字典，key为(科室, 班次类型)，value为最少人数
        """
        self.coverage_requirements = coverage_requirements
        super().__init__(
            name="必需班次覆盖约束",
            constraint_type=ConstraintType.HARD,
            description="每天每个科室必须至少有规定人数值班",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证必需班次覆盖约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 构建员工科室字典
        emp_departments: Dict[str, str] = {e.id: e.department for e in employees}

        # 按日期和科室分组统计
        date_dept_shift_counts: Dict[Tuple[str, str, ShiftType], int] = defaultdict(int)

        for assignment in assignments:
            if assignment.shift_type == ShiftType.OFF:
                continue
            emp_id = assignment.employee_id
            dept = emp_departments.get(emp_id, "unknown")
            key = (assignment.date, dept, assignment.shift_type)
            date_dept_shift_counts[key] += 1

        # 检查覆盖要求
        for (date, dept, shift_type), required_count in self.coverage_requirements.items():
            key = (date, dept, shift_type)
            actual_count = date_dept_shift_counts.get(key, 0)
            if actual_count < required_count:
                violations.append(
                    f"日期{date}，科室「{dept}」，班次「{shift_type.value}」只有{actual_count}人值班，少于最低要求{required_count}人"
                )

        return violations


class MinRestDaysPerPeriodConstraint(HardConstraint):
    """周期内最少休息天数约束 - 每个周期内员工必须至少有N天休息"""

    def __init__(self, periods: List, min_rest_days: int = 2):
        """
        初始化周期内最少休息天数约束

        Args:
            periods: 排班周期列表
            min_rest_days: 每个周期内最少休息天数
        """
        self.periods = periods
        self.min_rest_days = min_rest_days
        super().__init__(
            name="周期内最少休息天数约束",
            constraint_type=ConstraintType.HARD,
            description=f"每个周期内员工必须至少有{self.min_rest_days}天休息",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证周期内最少休息天数约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 构建员工姓名查找表
        emp_names: Dict[str, str] = {e.id: e.name for e in employees}

        # 按员工分组
        emp_assignments: Dict[str, List[ShiftAssignment]] = defaultdict(list)
        for assignment in assignments:
            emp_assignments[assignment.employee_id].append(assignment)

        # 对每个员工检查每个周期
        for emp_id, emp_schedules in emp_assignments.items():
            for period in self.periods:
                period_dates = set(period.get_dates())

                # 统计该周期内的休息天数
                rest_days = 0
                for assignment in emp_schedules:
                    if assignment.date in period_dates and assignment.shift_type == ShiftType.OFF:
                        rest_days += 1

                if rest_days < self.min_rest_days:
                    emp_name = emp_names.get(emp_id, emp_id)
                    violations.append(
                        f"员工「{emp_name}」(ID:{emp_id})在周期「{period.name}」({period.start_date}至{period.end_date})只有{rest_days}天休息，少于最低要求{self.min_rest_days}天"
                    )

        return violations


class CrossDepartmentSupportConstraint(HardConstraint):
    """跨科室支援约束 - 控制跨科室排班的人数和班次"""

    def __init__(self, cross_dept_rules: List):
        """
        初始化跨科室支援约束

        Args:
            cross_dept_rules: 跨科室支援规则列表，每条规则为 CrossDepartmentSupport 对象
        """
        self.cross_dept_rules = cross_dept_rules
        # 构建查询表：(from_dept, to_dept, shift_type) -> max_count
        self.rules_map: Dict[Tuple[str, str, ShiftType], int] = {}
        for rule in cross_dept_rules:
            for shift_type in rule.shift_types or [ShiftType.DAY, ShiftType.NIGHT, ShiftType.SECOND]:
                key = (rule.from_department, rule.to_department, shift_type)
                self.rules_map[key] = rule.max_supporting_staff

        super().__init__(
            name="跨科室支援约束",
            constraint_type=ConstraintType.HARD,
            description="控制跨科室排班的人数不超过限制",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证跨科室支援约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 构建员工科室字典
        emp_dept: Dict[str, str] = {e.id: e.department for e in employees}
        emp_names: Dict[str, str] = {e.id: e.name for e in employees}

        # 按 (日期, 科室, 班次类型) 分组统计跨科室支援人数
        cross_dept_counts: Dict[Tuple[str, str, ShiftType], Dict[str, int]] = defaultdict(
            lambda: defaultdict(int)
        )

        for assignment in assignments:
            if assignment.shift_type == ShiftType.OFF:
                continue

            emp_id = assignment.employee_id
            emp_department = emp_dept.get(emp_id, "unknown")
            date = assignment.date
            shift_type = assignment.shift_type

            # 检查是否是跨科室分配（本科室与员工所属科室不同）
            for rule in self.cross_dept_rules:
                if rule.to_department == emp_department:
                    # 获取该员工实际被安排到的科室（通过 supporting_departments 判断）
                    emp = next((e for e in employees if e.id == emp_id), None)
                    if emp and emp.department != emp_department:
                        # 这是跨科室支援
                        key = (date, emp_department, shift_type)
                        cross_dept_counts[key][emp.department] += 1

        # 检查是否有违规
        for (date, to_dept, shift_type), dept_counts in cross_dept_counts.items():
            for from_dept, count in dept_counts.items():
                key = (from_dept, to_dept, shift_type)
                max_allowed = self.rules_map.get(key, 0)
                if max_allowed > 0 and count > max_allowed:
                    violations.append(
                        f"日期{date}，科室「{to_dept}」接受来自「{from_dept}」的{shift_type.display_name}支援{count}人，超过最大限制{max_allowed}人"
                    )

        return violations


class HardConstraintSet:
    """硬约束集合 - 方便批量验证"""

    def __init__(self, constraints: List[HardConstraint] = None):
        """
        初始化硬约束集合

        Args:
            constraints: 硬约束列表
        """
        self.constraints = constraints or []

    def add(self, constraint: HardConstraint):
        """添加硬约束"""
        self.constraints.append(constraint)

    def validate_all(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> List[str]:
        """
        验证所有硬约束

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            所有违规描述列表
        """
        all_violations = []

        for constraint in self.constraints:
            violations = constraint.validate(assignments, employees)
            all_violations.extend(violations)

        return all_violations

    def get_violations_by_type(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> Dict[str, List[str]]:
        """
        按约束类型分组获取违规

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            按约束类型分组的违规字典
        """
        result: Dict[str, List[str]] = {}

        for constraint in self.constraints:
            violations = constraint.validate(assignments, employees)
            if violations:
                result[constraint.name] = violations

        return result


class DailyMinStaffConstraint(HardConstraint):
    """每日最少人手约束 - 支持跨科室支援版本"""

    def __init__(self, min_per_dept: int = 1, cross_dept_enabled: bool = False):
        """
        初始化每日最少人手约束

        Args:
            min_per_dept: 每个科室每班次最少人手
            cross_dept_enabled: 是否启用跨科室支援模式
        """
        self.min_per_dept = min_per_dept
        self.cross_dept_enabled = cross_dept_enabled
        super().__init__(
            name="每日最低人数约束",
            constraint_type=ConstraintType.HARD,
            description=f"每天每个科室至少需要{self.min_per_dept}名护士在岗（{'启用' if cross_dept_enabled else '未启用'}跨科室支援）",
        )

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证每日最少人手约束（支持跨科室支援）

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违规描述列表（空列表表示满足约束）
        """
        violations = []

        # 构建员工信息字典
        emp_dept: Dict[str, str] = {e.id: e.department for e in employees}
        emp_supporting: Dict[str, List[str]] = {e.id: e.supporting_departments for e in employees}

        # 按 (日期, 科室, 班次类型) 分组统计
        date_dept_shift_counts: Dict[Tuple[str, str, ShiftType], int] = defaultdict(int)

        for assignment in assignments:
            if assignment.shift_type == ShiftType.OFF:
                continue

            emp_id = assignment.employee_id
            date = assignment.date
            shift_type = assignment.shift_type
            assigned_dept = emp_dept.get(emp_id, "unknown")

            # 统计本科室人员
            date_dept_shift_counts[(date, assigned_dept, shift_type)] += 1

            # 如果启用跨科室支援，且员工有支援科室配置，统计被支援科室
            if self.cross_dept_enabled:
                for supporting_dept in emp_supporting.get(emp_id, []):
                    if supporting_dept != assigned_dept:
                        date_dept_shift_counts[(date, supporting_dept, shift_type)] += 1

        # 检查是否有科室不满足最低人数要求
        all_dates = set(a.date for a in assignments)
        all_depts = set(emp_dept.values())

        for date in all_dates:
            for dept in all_depts:
                for shift_type in [ShiftType.DAY, ShiftType.NIGHT, ShiftType.SECOND]:
                    key = (date, dept, shift_type)
                    count = date_dept_shift_counts.get(key, 0)
                    if count < self.min_per_dept:
                        violations.append(
                            f"日期{date}，科室「{dept}」，班次「{shift_type.display_name}」只有{count}人值班，少于最低要求{self.min_per_dept}人"
                        )

        return violations
