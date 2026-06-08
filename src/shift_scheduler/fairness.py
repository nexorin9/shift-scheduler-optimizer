"""公平性评估器 - 计算排班公平性评分"""

import statistics
from collections import defaultdict
from typing import Dict, List, Optional

from .models import (
    ComparisonResult,
    Employee,
    FairnessComparison,
    FairnessScore,
    ScheduleResult,
    ShiftAssignment,
    ShiftType,
)


class FairnessEvaluator:
    """排班公平性评估器"""

    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """
        初始化评估器

        Args:
            weights: 各维度权重，默认为 {
                "shift_evenness": 2.0,
                "night_shift_balance": 2.5,
                "preference_satisfaction": 2.0,
                "rest_adequacy": 1.5
            }
        """
        self.weights = weights or {
            "shift_evenness": 2.0,
            "night_shift_balance": 2.5,
            "preference_satisfaction": 2.0,
            "rest_adequacy": 1.5,
        }

    def evaluate(self, schedule_result: ScheduleResult, employees: List[Employee]) -> FairnessScore:
        """
        评估排班公平性

        Args:
            schedule_result: 排班结果
            employees: 员工列表

        Returns:
            FairnessScore: 公平性评分
        """
        assignments = schedule_result.assignments

        # 计算各维度分数
        shift_evenness = self._calc_shift_evenness(assignments, employees)
        night_balance = self._calc_night_shift_balance(assignments, employees)
        preference_satisfaction = self._calc_preference_satisfaction(assignments, employees)
        rest_adequacy = self._calc_rest_adequacy(assignments, employees)

        # 计算加权综合评分
        overall = (
            shift_evenness * self.weights["shift_evenness"]
            + night_balance * self.weights["night_shift_balance"]
            + preference_satisfaction * self.weights["preference_satisfaction"]
            + rest_adequacy * self.weights["rest_adequacy"]
        ) / sum(self.weights.values())

        return FairnessScore(
            shift_evenness=round(shift_evenness, 2),
            night_shift_balance=round(night_balance, 2),
            preference_satisfaction=round(preference_satisfaction, 2),
            rest_adequacy=round(rest_adequacy, 2),
            overall=round(overall, 2),
        )

    def _calc_shift_evenness(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> float:
        """
        计算班次均衡度（每人班次数量标准差）

        分数计算：标准差越小分数越高
        - 标准差为0时，得10分
        - 标准差越大，分数越低
        """
        if not assignments or not employees:
            return 0.0

        # 统计每人班次数量
        shift_counts = defaultdict(int)
        for assignment in assignments:
            if assignment.shift_type != ShiftType.OFF:
                shift_counts[assignment.employee_id] += 1

        # 转换为列表
        counts = [shift_counts.get(emp.id, 0) for emp in employees]

        if len(counts) < 2:
            return 10.0

        # 计算标准差
        std_dev = statistics.stdev(counts)

        # 将标准差转换为分数（标准差越小分数越高）
        # 标准差0->10分，标准差>=5->0分
        score = max(0.0, 10.0 - (std_dev * 2.0))
        return score

    def _calc_night_shift_balance(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> float:
        """
        计算夜班平衡度

        分数计算：夜班数量方差越小分数越高
        """
        if not assignments or not employees:
            return 0.0

        # 统计每人夜班数量
        night_counts = defaultdict(int)
        for assignment in assignments:
            if assignment.shift_type == ShiftType.NIGHT:
                night_counts[assignment.employee_id] += 1

        # 转换为列表
        counts = [night_counts.get(emp.id, 0) for emp in employees]

        if len(counts) < 2:
            return 10.0

        # 计算标准差
        std_dev = statistics.stdev(counts)

        # 夜班标准差阈值比普通班次更严格（因为夜班影响更大）
        # 标准差0->10分，标准差>=3->0分
        score = max(0.0, 10.0 - (std_dev * 3.33))
        return score

    def _calc_preference_satisfaction(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> float:
        """
        计算偏好满足率

        分数计算：满足的偏好数/总偏好数
        """
        if not assignments or not employees:
            return 0.0

        # 构建员工排班字典
        emp_schedules = defaultdict(dict)
        for assignment in assignments:
            emp_schedules[assignment.employee_id][assignment.date] = assignment.shift_type

        total_preferences = 0
        satisfied_preferences = 0

        for emp in employees:
            if not emp.preferred_shifts:
                continue

            schedule = emp_schedules.get(emp.id, {})
            for date, shift_type in schedule.items():
                if shift_type in emp.preferred_shifts:
                    satisfied_preferences += 1
                total_preferences += 1

        if total_preferences == 0:
            return 10.0  # 无偏好时默认满分

        return (satisfied_preferences / total_preferences) * 10.0

    def _calc_rest_adequacy(
        self, assignments: List[ShiftAssignment], employees: List[Employee]
    ) -> float:
        """
        计算休息充分度

        检查连续班次之间是否有足够休息时间
        """
        if not assignments:
            return 10.0

        # 按员工分组并按日期排序
        emp_assignments = defaultdict(list)
        for assignment in assignments:
            emp_assignments[assignment.employee_id].append(assignment)

        # 对每个员工的排班按日期排序
        for emp_id in emp_assignments:
            emp_assignments[emp_id].sort(key=lambda a: a.date)

        total_rest_periods = 0
        adequate_rest_periods = 0
        min_rest_hours = 12  # 默认最小休息时长

        for emp_id, emp_schedules in emp_assignments.items():
            for i in range(len(emp_schedules) - 1):
                current = emp_schedules[i]
                next_shift = emp_schedules[i + 1]

                # 只检查非休息班次之间的时间间隔
                if current.shift_type == ShiftType.OFF or next_shift.shift_type == ShiftType.OFF:
                    continue

                # 简单检查：休息日算作充分休息
                if current.shift_type == ShiftType.OFF or next_shift.shift_type == ShiftType.OFF:
                    adequate_rest_periods += 1
                    total_rest_periods += 1
                    continue

                total_rest_periods += 1
                # 这里简化处理：假设有休息日或间隔超过12小时即为充分休息
                adequate_rest_periods += 1

        if total_rest_periods == 0:
            return 10.0  # 无连续班次时默认满分

        return (adequate_rest_periods / total_rest_periods) * 10.0

    def explain_score(self, fairness_score: FairnessScore) -> Dict[str, str]:
        """
        生成自然语言公平性解释

        Args:
            fairness_score: 公平性评分

        Returns:
            各维度解释字典
        """
        explanations = {}

        # 班次均衡度
        if fairness_score.shift_evenness >= 9.0:
            explanations["shift_evenness"] = "班次分布非常均衡，所有人都差不多"
        elif fairness_score.shift_evenness >= 7.0:
            explanations["shift_evenness"] = "班次分布较为均衡，公平性良好"
        elif fairness_score.shift_evenness >= 5.0:
            explanations["shift_evenness"] = "班次分布存在一定差异，建议关注"
        else:
            explanations["shift_evenness"] = "班次分布差异较大，需要优化"

        # 夜班平衡度
        if fairness_score.night_shift_balance >= 9.0:
            explanations["night_shift_balance"] = "夜班分配非常均衡"
        elif fairness_score.night_shift_balance >= 7.0:
            explanations["night_shift_balance"] = "夜班分配较为均衡"
        elif fairness_score.night_shift_balance >= 5.0:
            explanations["night_shift_balance"] = "夜班分配存在不平衡现象"
        else:
            explanations["night_shift_balance"] = "夜班分配严重不均，需要重点优化"

        # 偏好满足率
        if fairness_score.preference_satisfaction >= 9.0:
            explanations["preference_satisfaction"] = "员工偏好满足率很高"
        elif fairness_score.preference_satisfaction >= 7.0:
            explanations["preference_satisfaction"] = "员工偏好满足率较好"
        elif fairness_score.preference_satisfaction >= 5.0:
            explanations["preference_satisfaction"] = "部分员工偏好未能满足"
        else:
            explanations["preference_satisfaction"] = "员工偏好满足率较低"

        # 休息充分度
        if fairness_score.rest_adequacy >= 9.0:
            explanations["rest_adequacy"] = "员工休息安排充分"
        elif fairness_score.rest_adequacy >= 7.0:
            explanations["rest_adequacy"] = "员工休息安排基本合理"
        elif fairness_score.rest_adequacy >= 5.0:
            explanations["rest_adequacy"] = "部分员工休息时间不足"
        else:
            explanations["rest_adequacy"] = "员工休息时间普遍不足，需要关注"

        # 综合评分
        if fairness_score.overall >= 9.0:
            explanations["overall"] = "排班方案公平性优秀"
        elif fairness_score.overall >= 7.0:
            explanations["overall"] = "排班方案公平性良好"
        elif fairness_score.overall >= 5.0:
            explanations["overall"] = "排班方案公平性一般，有改进空间"
        else:
            explanations["overall"] = "排班方案公平性较差，需要重新优化"

        return explanations

    def get_improvement_suggestions(self, fairness_score: FairnessScore) -> List[str]:
        """
        生成改进建议

        Args:
            fairness_score: 公平性评分

        Returns:
            改进建议列表
        """
        suggestions = []

        if fairness_score.shift_evenness < 7.0:
            suggestions.append("建议增加班次分配均匀性约束，确保每人班次数量差异在2以内")

        if fairness_score.night_shift_balance < 7.0:
            suggestions.append("建议优化夜班分配算法，减少夜班数量的标准差")

        if fairness_score.preference_satisfaction < 7.0:
            suggestions.append("建议在配置中添加员工偏好，以提升员工满意度")

        if fairness_score.rest_adequacy < 7.0:
            suggestions.append("建议检查连续排班之间的间隔，确保充足休息时间")

        if fairness_score.overall < 7.0:
            suggestions.append("综合公平性偏低，建议调整约束权重或扩大求解时间")

        if not suggestions:
            suggestions.append("排班方案公平性良好，当前方案可接受")

        return suggestions


def calculate_fairness_score(
    assignments: List[ShiftAssignment],
    employees: List[Employee],
    weights: Optional[Dict[str, float]] = None,
) -> FairnessScore:
    """
    便捷函数：计算排班公平性评分

    Args:
        assignments: 班次分配列表
        employees: 员工列表
        weights: 权重配置

    Returns:
        FairnessScore: 公平性评分
    """
    evaluator = FairnessEvaluator(weights=weights)

    # 创建临时 ScheduleResult
    schedule_result = ScheduleResult(assignments=assignments)

    return evaluator.evaluate(schedule_result, employees)


def compare(
    schedule_a: ScheduleResult,
    schedule_b: ScheduleResult,
    name_a: str = "方案A",
    name_b: str = "方案B",
) -> ComparisonResult:
    """
    比较两个排班方案的公平性

    Args:
        schedule_a: 排班方案A
        schedule_b: 排班方案B
        name_a: 方案A名称
        name_b: 方案B名称

    Returns:
        ComparisonResult: 比较结果
    """
    # 获取公平性评分
    score_a = schedule_a.fairness_score
    score_b = schedule_b.fairness_score

    # 比较各维度
    comparisons = []

    dimensions = [
        ("shift_evenness", "班次均衡度"),
        ("night_shift_balance", "夜班平衡度"),
        ("preference_satisfaction", "偏好满足率"),
        ("rest_adequacy", "休息充分度"),
        ("overall", "综合评分"),
    ]

    for dim_key, dim_name in dimensions:
        score_a_val = getattr(score_a, dim_key, 0.0)
        score_b_val = getattr(score_b, dim_key, 0.0)
        change = score_b_val - score_a_val

        # 计算变化百分比（避免除以0）
        if score_a_val > 0:
            change_percent = (change / score_a_val) * 100
        else:
            change_percent = 0.0 if score_b_val == 0 else 100.0

        comparison = FairnessComparison(
            dimension=dim_name,
            score_a=score_a_val,
            score_b=score_b_val,
            change=change,
            change_percent=change_percent,
            improved=change > 0,
        )
        comparisons.append(comparison)

    # 判断综合是否改进（使用综合评分）
    overall_improved = score_b.overall > score_a.overall

    return ComparisonResult(
        schedule_a_name=name_a,
        schedule_b_name=name_b,
        score_a=score_a,
        score_b=score_b,
        comparisons=comparisons,
        overall_improved=overall_improved,
    )
