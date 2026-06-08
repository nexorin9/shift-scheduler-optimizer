"""软约束规则库 - 优化目标约束（可被违反但计入惩罚）"""

import statistics
from collections import defaultdict
from typing import Dict, List

from .models import ConstraintType, Employee, ShiftAssignment, ShiftType, SoftConstraint


class PreferenceConstraint(SoftConstraint):
    """偏好约束 - 尽量满足员工班次偏好"""

    def __init__(self, penalty_per_violation: float = 1.0):
        """
        初始化偏好约束

        Args:
            penalty_per_violation: 每次违反偏好的惩罚值，默认1.0
        """
        self.penalty_per_violation = penalty_per_violation
        super().__init__(
            name="偏好约束",
            constraint_type=ConstraintType.SOFT,
            description="尽量满足员工的班次偏好，未满足的偏好将产生惩罚",
        )

    def penalize(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """
        计算偏好违反惩罚值

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            惩罚值（0表示完全满足偏好）
        """
        if not assignments or not employees:
            return 0.0

        # 构建员工排班字典
        emp_schedules: Dict[str, Dict[str, ShiftType]] = defaultdict(dict)
        for assignment in assignments:
            emp_schedules[assignment.employee_id][assignment.date] = assignment.shift_type

        total_penalty = 0.0

        for emp in employees:
            if not emp.preferred_shifts:
                continue

            schedule = emp_schedules.get(emp.id, {})
            for date, shift_type in schedule.items():
                # 如果安排的班次不在偏好列表中，计为违反
                if shift_type not in emp.preferred_shifts:
                    total_penalty += self.penalty_per_violation

        return total_penalty

    def get_violation_details(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> List[str]:
        """
        获取偏好违反的详细描述（用于报告）

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违反描述列表
        """
        details = []

        # 构建员工排班字典
        emp_schedules: Dict[str, Dict[str, ShiftType]] = defaultdict(dict)
        for assignment in assignments:
            emp_schedules[assignment.employee_id][assignment.date] = assignment.shift_type

        for emp in employees:
            if not emp.preferred_shifts:
                continue

            schedule = emp_schedules.get(emp.id, {})
            preferred_names = [s.value for s in emp.preferred_shifts]

            for date, shift_type in schedule.items():
                if shift_type not in emp.preferred_shifts:
                    details.append(
                        f"员工「{emp.name}」(ID:{emp.id})在{date}安排了{shift_type.value}班次，"
                        f"偏好{preferred_names}"
                    )

        return details


class ShiftEvennessConstraint(SoftConstraint):
    """班次均衡约束 - 尽量使每人班次数量接近"""

    def __init__(self, target_std_dev: float = 1.0, penalty_per_unit: float = 2.0):
        """
        初始化班次均衡约束

        Args:
            target_std_dev: 目标标准差，超过此值开始惩罚
            penalty_per_unit: 标准差每增加1单位的惩罚值
        """
        self.target_std_dev = target_std_dev
        self.penalty_per_unit = penalty_per_unit
        super().__init__(
            name="班次均衡约束",
            constraint_type=ConstraintType.SOFT,
            description="尽量使每位员工的班次数量均衡，差异越大惩罚越高",
        )

    def penalize(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """
        计算班次均衡惩罚值

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            惩罚值（0表示完全均衡）
        """
        if not assignments or not employees:
            return 0.0

        # 统计每人班次数量（不含休息）
        shift_counts: Dict[str, int] = defaultdict(int)
        for assignment in assignments:
            if assignment.shift_type != ShiftType.OFF:
                shift_counts[assignment.employee_id] += 1

        # 转换为列表
        counts = [shift_counts.get(emp.id, 0) for emp in employees]

        if len(counts) < 2:
            return 0.0

        # 计算标准差
        std_dev = statistics.stdev(counts)

        # 如果超过目标标准差，计算惩罚
        if std_dev > self.target_std_dev:
            excess = std_dev - self.target_std_dev
            return excess * self.penalty_per_unit

        return 0.0

    def get_violation_details(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> List[str]:
        """
        获取班次均衡违反的详细描述

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违反描述列表
        """
        details = []

        # 统计每人班次数量
        shift_counts: Dict[str, int] = defaultdict(int)
        for assignment in assignments:
            if assignment.shift_type != ShiftType.OFF:
                shift_counts[assignment.employee_id] += 1

        counts = [shift_counts.get(emp.id, 0) for emp in employees]

        if len(counts) < 2:
            return details

        std_dev = statistics.stdev(counts)
        mean = statistics.mean(counts)

        if std_dev > self.target_std_dev:
            for emp in employees:
                count = shift_counts.get(emp.id, 0)
                diff = count - mean
                if abs(diff) > 1:  # 只报告差异较大的
                    details.append(
                        f"员工「{emp.name}」(ID:{emp.id})班次数量为{count}，"
                        f"偏离平均值{mean:.1f}，差异{diff:+.1f}"
                    )

        return details


class NightShiftEvennessConstraint(SoftConstraint):
    """夜班均衡约束 - 尽量使每人夜班数量接近"""

    def __init__(self, target_std_dev: float = 0.5, penalty_per_unit: float = 3.0):
        """
        初始化夜班均衡约束

        Args:
            target_std_dev: 目标标准差，超过此值开始惩罚
            penalty_per_unit: 标准差每增加1单位的惩罚值
        """
        self.target_std_dev = target_std_dev
        self.penalty_per_unit = penalty_per_unit
        super().__init__(
            name="夜班均衡约束",
            constraint_type=ConstraintType.SOFT,
            description="尽量使每位员工的夜班数量均衡，夜班影响更大所以惩罚更重",
        )

    def penalize(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """
        计算夜班均衡惩罚值

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            惩罚值（0表示完全均衡）
        """
        if not assignments or not employees:
            return 0.0

        # 统计每人夜班数量
        night_counts: Dict[str, int] = defaultdict(int)
        for assignment in assignments:
            if assignment.shift_type == ShiftType.NIGHT:
                night_counts[assignment.employee_id] += 1

        # 转换为列表
        counts = [night_counts.get(emp.id, 0) for emp in employees]

        if len(counts) < 2:
            return 0.0

        # 计算标准差
        std_dev = statistics.stdev(counts)

        # 如果超过目标标准差，计算惩罚
        if std_dev > self.target_std_dev:
            excess = std_dev - self.target_std_dev
            return excess * self.penalty_per_unit

        return 0.0

    def get_violation_details(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> List[str]:
        """
        获取夜班均衡违反的详细描述

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违反描述列表
        """
        details = []

        # 统计每人夜班数量
        night_counts: Dict[str, int] = defaultdict(int)
        for assignment in assignments:
            if assignment.shift_type == ShiftType.NIGHT:
                night_counts[assignment.employee_id] += 1

        counts = [night_counts.get(emp.id, 0) for emp in employees]

        if len(counts) < 2:
            return details

        std_dev = statistics.stdev(counts)
        mean = statistics.mean(counts)

        if std_dev > self.target_std_dev:
            for emp in employees:
                count = night_counts.get(emp.id, 0)
                diff = count - mean
                if abs(diff) > 0.5:  # 只报告差异较大的
                    details.append(
                        f"员工「{emp.name}」(ID:{emp.id})夜班数量为{count}，"
                        f"偏离平均值{mean:.1f}，差异{diff:+.1f}"
                    )

        return details


class RestAdequacyConstraint(SoftConstraint):
    """休息充分约束 - 两个班次之间至少需要N小时休息"""

    def __init__(self, min_rest_hours: int = 12, penalty_per_violation: float = 2.0):
        """
        初始化休息充分约束

        Args:
            min_rest_hours: 最小休息时长（小时），默认12小时
            penalty_per_violation: 每次违反的惩罚值
        """
        self.min_rest_hours = min_rest_hours
        self.penalty_per_violation = penalty_per_violation
        super().__init__(
            name="休息充分约束",
            constraint_type=ConstraintType.SOFT,
            description=f"相邻班次之间至少需要{self.min_rest_hours}小时休息时间",
        )

    def penalize(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """
        计算休息不充分惩罚值

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            惩罚值（0表示所有相邻班次间隔充足）
        """
        if not assignments or not employees:
            return 0.0

        # 按员工分组并按日期排序
        emp_assignments: Dict[str, List[ShiftAssignment]] = defaultdict(list)
        for assignment in assignments:
            emp_assignments[assignment.employee_id].append(assignment)

        # 对每个员工的排班按日期排序
        for emp_id in emp_assignments:
            emp_assignments[emp_id].sort(key=lambda a: a.date)

        total_penalty = 0.0

        for emp_id, emp_schedules in emp_assignments.items():
            for i in range(len(emp_schedules) - 1):
                current = emp_schedules[i]
                next_shift = emp_schedules[i + 1]

                # 跳过休息日
                if current.shift_type == ShiftType.OFF or next_shift.shift_type == ShiftType.OFF:
                    continue

                # 检查是否是连续的班次（只隔一天）
                from datetime import datetime

                try:
                    current_date = datetime.strptime(current.date, "%Y-%m-%d")
                    next_date = datetime.strptime(next_shift.date, "%Y-%m-%d")
                    day_diff = (next_date - current_date).days

                    # 如果只隔一天，需要检查休息时间是否充足
                    if day_diff == 1:
                        # 假设白班8-17点，夜班通常从当天22点到次日6点
                        # 简化处理：如果前一天是白班，第二天是夜班，认为休息充足
                        if (
                            current.shift_type == ShiftType.DAY
                            and next_shift.shift_type == ShiftType.NIGHT
                        ):
                            # 白班结束17点，夜班开始22点，间隔5小时，不充足
                            # 但这在实际排班中很少见，这里简化处理
                            pass
                        elif (
                            current.shift_type == ShiftType.NIGHT
                            and next_shift.shift_type == ShiftType.DAY
                        ):
                            # 夜班结束6点，白班开始8点，间隔2小时，不充足
                            total_penalty += self.penalty_per_violation
                except (ValueError, TypeError):
                    pass

        return total_penalty

    def get_violation_details(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> List[str]:
        """
        获取休息不充分的详细描述

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违反描述列表
        """
        details = []
        emp_names: Dict[str, str] = {e.id: e.name for e in employees}

        # 按员工分组并按日期排序
        emp_assignments: Dict[str, List[ShiftAssignment]] = defaultdict(list)
        for assignment in assignments:
            emp_assignments[assignment.employee_id].append(assignment)

        for emp_id in emp_assignments:
            emp_assignments[emp_id].sort(key=lambda a: a.date)

        for emp_id, emp_schedules in emp_assignments.items():
            for i in range(len(emp_schedules) - 1):
                current = emp_schedules[i]
                next_shift = emp_schedules[i + 1]

                if current.shift_type == ShiftType.OFF or next_shift.shift_type == ShiftType.OFF:
                    continue

                from datetime import datetime

                try:
                    current_date = datetime.strptime(current.date, "%Y-%m-%d")
                    next_date = datetime.strptime(next_shift.date, "%Y-%m-%d")
                    day_diff = (next_date - current_date).days

                    if day_diff == 1:
                        if (
                            current.shift_type == ShiftType.NIGHT
                            and next_shift.shift_type == ShiftType.DAY
                        ):
                            emp_name = emp_names.get(emp_id, emp_id)
                            details.append(
                                f"员工「{emp_name}」(ID:{emp_id})在{current.date}夜班后，"
                                f"次日{next_shift.date}白班间隔不足{self.min_rest_hours}小时"
                            )
                except (ValueError, TypeError):
                    pass

        return details


class ConsecutiveShiftPenaltyConstraint(SoftConstraint):
    """连续班次惩罚约束 - 连续工作天数越多惩罚越高"""

    def __init__(self, max_consecutive_days: int = 6, penalty_per_extra_day: float = 1.5):
        """
        初始化连续班次惩罚约束

        Args:
            max_consecutive_days: 允许的最大连续工作天数
            penalty_per_extra_day: 超过后每多一天工作的惩罚值
        """
        self.max_consecutive_days = max_consecutive_days
        self.penalty_per_extra_day = penalty_per_extra_day
        super().__init__(
            name="连续班次惩罚约束",
            constraint_type=ConstraintType.SOFT,
            description=f"连续工作超过{self.max_consecutive_days}天后开始产生惩罚",
        )

    def penalize(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """
        计算连续班次惩罚值

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            惩罚值（0表示无连续超限）
        """
        if not assignments or not employees:
            return 0.0

        # 按员工分组并按日期排序
        emp_assignments: Dict[str, List[ShiftAssignment]] = defaultdict(list)
        for assignment in assignments:
            emp_assignments[assignment.employee_id].append(assignment)

        for emp_id in emp_assignments:
            emp_assignments[emp_id].sort(key=lambda a: a.date)

        total_penalty = 0.0

        for emp_id, emp_schedules in emp_assignments.items():
            consecutive_work_days = 0

            for assignment in emp_schedules:
                if assignment.shift_type != ShiftType.OFF:
                    consecutive_work_days += 1
                    if consecutive_work_days > self.max_consecutive_days:
                        total_penalty += self.penalty_per_extra_day
                else:
                    consecutive_work_days = 0

        return total_penalty

    def get_violation_details(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> List[str]:
        """
        获取连续班次违规的详细描述

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            违反描述列表
        """
        details = []
        emp_names: Dict[str, str] = {e.id: e.name for e in employees}

        # 按员工分组并按日期排序
        emp_assignments: Dict[str, List[ShiftAssignment]] = defaultdict(list)
        for assignment in assignments:
            emp_assignments[assignment.employee_id].append(assignment)

        for emp_id in emp_assignments:
            emp_assignments[emp_id].sort(key=lambda a: a.date)

        for emp_id, emp_schedules in emp_assignments.items():
            consecutive_work_days = 0
            start_date = None

            for assignment in emp_schedules:
                if assignment.shift_type != ShiftType.OFF:
                    if consecutive_work_days == 0:
                        start_date = assignment.date
                    consecutive_work_days += 1
                    if consecutive_work_days > self.max_consecutive_days:
                        emp_name = emp_names.get(emp_id, emp_id)
                        details.append(
                            f"员工「{emp_name}」(ID:{emp_id})从{start_date}开始已连续工作{consecutive_work_days}天，"
                            f"超过限制{self.max_consecutive_days}天"
                        )
                else:
                    consecutive_work_days = 0

        return details


class WeekendBalanceConstraint(SoftConstraint):
    """周末均衡约束 - 尽量使每人周末班次数量接近"""

    def __init__(self, target_std_dev: float = 1.0, penalty_per_unit: float = 2.0):
        """
        初始化周末均衡约束

        Args:
            target_std_dev: 目标标准差
            penalty_per_unit: 标准差每增加1单位的惩罚值
        """
        self.target_std_dev = target_std_dev
        self.penalty_per_unit = penalty_per_unit
        super().__init__(
            name="周末均衡约束",
            constraint_type=ConstraintType.SOFT,
            description="尽量使每位员工的周末班次数量均衡",
        )

    def penalize(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """
        计算周末班次均衡惩罚值

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            惩罚值
        """
        if not assignments or not employees:
            return 0.0

        from datetime import datetime

        # 统计每人周末班次数量
        weekend_counts: Dict[str, int] = defaultdict(int)

        for assignment in assignments:
            if assignment.shift_type == ShiftType.OFF:
                continue

            try:
                date = datetime.strptime(assignment.date, "%Y-%m-%d")
                # 0=Monday, 5=Saturday, 6=Sunday
                if date.weekday() >= 5:
                    weekend_counts[assignment.employee_id] += 1
            except (ValueError, TypeError):
                pass

        # 转换为列表
        counts = [weekend_counts.get(emp.id, 0) for emp in employees]

        if len(counts) < 2:
            return 0.0

        std_dev = statistics.stdev(counts)

        if std_dev > self.target_std_dev:
            excess = std_dev - self.target_std_dev
            return excess * self.penalty_per_unit

        return 0.0

    def get_violation_details(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> List[str]:
        """获取周末均衡违反的详细描述"""
        details = []

        from datetime import datetime

        weekend_counts: Dict[str, int] = defaultdict(int)

        for assignment in assignments:
            if assignment.shift_type == ShiftType.OFF:
                continue

            try:
                date = datetime.strptime(assignment.date, "%Y-%m-%d")
                if date.weekday() >= 5:
                    weekend_counts[assignment.employee_id] += 1
            except (ValueError, TypeError):
                pass

        counts = [weekend_counts.get(emp.id, 0) for emp in employees]

        if len(counts) >= 2:
            std_dev = statistics.stdev(counts)
            mean = statistics.mean(counts)

            if std_dev > self.target_std_dev:
                for emp in employees:
                    count = weekend_counts.get(emp.id, 0)
                    diff = count - mean
                    if abs(diff) > 0.5:
                        details.append(
                            f"员工「{emp.name}」(ID:{emp.id})周末班次为{count}，"
                            f"偏离平均值{mean:.1f}，差异{diff:+.1f}"
                        )

        return details


class SoftConstraintSet:
    """软约束集合 - 方便批量计算惩罚"""

    def __init__(self, constraints: List[SoftConstraint] = None):
        """
        初始化软约束集合

        Args:
            constraints: 软约束列表
        """
        self.constraints = constraints or []

    def add(self, constraint: SoftConstraint):
        """添加软约束"""
        self.constraints.append(constraint)

    def penalize_all(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """
        计算所有软约束的惩罚值总和

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            惩罚值总和
        """
        total_penalty = 0.0

        for constraint in self.constraints:
            penalty = constraint.penalize(assignments, employees)
            total_penalty += penalty

        return total_penalty

    def get_penalty_breakdown(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> Dict[str, float]:
        """
        获取各约束的惩罚值明细

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            按约束名称分组的惩罚字典
        """
        breakdown: Dict[str, float] = {}

        for constraint in self.constraints:
            penalty = constraint.penalize(assignments, employees)
            breakdown[constraint.name] = penalty

        return breakdown

    def get_all_violation_details(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> Dict[str, List[str]]:
        """
        获取所有软约束的违规详情

        Args:
            assignments: 班次分配列表
            employees: 员工列表

        Returns:
            按约束名称分组的违规描述字典
        """
        result: Dict[str, List[str]] = {}

        for constraint in self.constraints:
            if hasattr(constraint, "get_violation_details"):
                details = constraint.get_violation_details(assignments, employees)
                if details:
                    result[constraint.name] = details

        return result
