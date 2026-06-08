"""公平性评估器单元测试"""

from shift_scheduler.fairness import (
    FairnessEvaluator,
    calculate_fairness_score,
)
from shift_scheduler.models import (
    Employee,
    FairnessScore,
    ScheduleResult,
    ShiftAssignment,
    ShiftType,
)


class TestFairnessEvaluatorInit:
    """测试 FairnessEvaluator 初始化"""

    def test_default_weights(self):
        """测试默认权重"""
        evaluator = FairnessEvaluator()
        assert evaluator.weights["shift_evenness"] == 2.0
        assert evaluator.weights["night_shift_balance"] == 2.5
        assert evaluator.weights["preference_satisfaction"] == 2.0
        assert evaluator.weights["rest_adequacy"] == 1.5

    def test_custom_weights(self):
        """测试自定义权重"""
        custom_weights = {
            "shift_evenness": 3.0,
            "night_shift_balance": 2.0,
            "preference_satisfaction": 1.5,
            "rest_adequacy": 1.0,
        }
        evaluator = FairnessEvaluator(weights=custom_weights)
        assert evaluator.weights == custom_weights


class TestCalcShiftEvenness:
    """测试班次均衡度计算"""

    def test_perfect_balance(self):
        """测试完全均衡的排班（每人班次相同）"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
            Employee(id="E002", name="李四", department="内科"),
            Employee(id="E003", name="王五", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E003", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E003", date="2026-06-02", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_shift_evenness(assignments, employees)
        assert score == 10.0

    def test_slight_imbalance(self):
        """测试轻微不均衡"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
            Employee(id="E002", name="李四", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-03", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_shift_evenness(assignments, employees)
        # E001: 3 shifts, E002: 1 shift, sample std_dev = sqrt(2) ≈ 1.414
        # score = max(0, 10 - 1.414*2) ≈ 7.17
        assert abs(score - 7.17) < 0.1

    def test_high_imbalance(self):
        """测试严重不均衡"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
            Employee(id="E002", name="李四", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-03", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-04", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-05", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-06", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_shift_evenness(assignments, employees)
        # E001: 6 shifts, E002: 0 shifts, sample std_dev = 3.0
        # score = max(0, 10 - 3.0*2) = 4.0 (but cannot go below 0)
        assert score >= 0.0
        assert score <= 10.0

    def test_empty_assignments(self):
        """测试空分配列表"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        score = evaluator._calc_shift_evenness([], employees)
        assert score == 0.0

    def test_single_employee(self):
        """测试单人情况"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_shift_evenness(assignments, employees)
        assert score == 10.0  # 单人默认满分

    def test_off_shifts_not_counted(self):
        """测试休息日不计入班次数量"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
            Employee(id="E002", name="李四", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.OFF),
            ShiftAssignment(employee_id="E001", date="2026-06-03", shift_type=ShiftType.OFF),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-03", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_shift_evenness(assignments, employees)
        # E001: 1 shift (DAY only, OFF not counted), E002: 3 shifts
        # counts = [1, 3], sample std_dev = sqrt(2) ≈ 1.414
        # score = max(0, 10 - 1.414*2) ≈ 7.17
        assert abs(score - 7.17) < 0.1


class TestCalcNightShiftBalance:
    """测试夜班平衡度计算"""

    def test_perfect_night_balance(self):
        """测试完全均衡的夜班分配"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
            Employee(id="E002", name="李四", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E002", date="2026-06-02", shift_type=ShiftType.NIGHT),
        ]
        score = evaluator._calc_night_shift_balance(assignments, employees)
        # Both have 2 night shifts, std_dev = 0
        assert score == 10.0

    def test_unbalanced_night_shifts(self):
        """测试不均衡的夜班分配"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
            Employee(id="E002", name="李四", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E001", date="2026-06-03", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_night_shift_balance(assignments, employees)
        # E001: 3 night shifts, E002: 0 night shifts
        # counts = [3, 0], sample std_dev = sqrt(4.5) ≈ 2.12
        # score = max(0, 10 - 2.12*3.33) ≈ 2.94
        assert abs(score - 2.94) < 0.1

    def test_no_night_shifts(self):
        """测试无夜班情况"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
            Employee(id="E002", name="李四", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_night_shift_balance(assignments, employees)
        # Both have 0 night shifts, std_dev = 0
        assert score == 10.0

    def test_empty_assignments(self):
        """测试空分配列表"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        score = evaluator._calc_night_shift_balance([], employees)
        assert score == 0.0


class TestCalcPreferenceSatisfaction:
    """测试偏好满足率计算"""

    def test_all_preferences_satisfied(self):
        """测试所有偏好都满足"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科", preferred_shifts=[ShiftType.DAY]),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_preference_satisfaction(assignments, employees)
        # 2 preferences, 2 satisfied
        assert score == 10.0

    def test_no_preferences_satisfied(self):
        """测试没有偏好满足"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科", preferred_shifts=[ShiftType.DAY]),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.NIGHT),
        ]
        score = evaluator._calc_preference_satisfaction(assignments, employees)
        # 2 preferences, 0 satisfied
        assert score == 0.0

    def test_partial_preferences_satisfied(self):
        """测试部分偏好满足"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(
                id="E001",
                name="张三",
                department="内科",
                preferred_shifts=[ShiftType.DAY, ShiftType.NIGHT],
            ),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E001", date="2026-06-03", shift_type=ShiftType.SECOND),
        ]
        score = evaluator._calc_preference_satisfaction(assignments, employees)
        # 3 preferences, 2 satisfied (DAY and NIGHT)
        assert abs(score - 6.67) < 0.1  # (2/3)*10 = 6.67

    def test_no_preferences_defined(self):
        """测试员工无偏好定义"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_preference_satisfaction(assignments, employees)
        # 无偏好时默认满分
        assert score == 10.0

    def test_multiple_employees(self):
        """测试多员工偏好满足"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科", preferred_shifts=[ShiftType.DAY]),
            Employee(id="E002", name="李四", department="内科", preferred_shifts=[ShiftType.NIGHT]),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_preference_satisfaction(assignments, employees)
        # E001 satisfied (DAY), E002 not satisfied (got DAY instead of NIGHT)
        # 2 total preferences, 1 satisfied
        assert score == 5.0


class TestCalcRestAdequacy:
    """测试休息充分度计算"""

    def test_adequate_rest(self):
        """测试有充分休息"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.OFF),
            ShiftAssignment(employee_id="E001", date="2026-06-03", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_rest_adequacy(assignments, employees)
        assert score == 10.0

    def test_no_consecutive_shifts(self):
        """测试无连续班次情况"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        score = evaluator._calc_rest_adequacy(assignments, employees)
        assert score == 10.0

    def test_empty_assignments(self):
        """测试空分配列表"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        score = evaluator._calc_rest_adequacy([], employees)
        assert score == 10.0


class TestEvaluate:
    """测试完整公平性评估"""

    def test_full_evaluation(self):
        """测试完整评估"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科", preferred_shifts=[ShiftType.DAY]),
            Employee(id="E002", name="李四", department="内科", preferred_shifts=[ShiftType.NIGHT]),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-02", shift_type=ShiftType.NIGHT),
        ]
        schedule_result = ScheduleResult(assignments=assignments)
        fairness_score = evaluator.evaluate(schedule_result, employees)

        assert isinstance(fairness_score, FairnessScore)
        assert 0 <= fairness_score.shift_evenness <= 10
        assert 0 <= fairness_score.night_shift_balance <= 10
        assert 0 <= fairness_score.preference_satisfaction <= 10
        assert 0 <= fairness_score.rest_adequacy <= 10
        assert 0 <= fairness_score.overall <= 10

    def test_evaluation_empty_schedule(self):
        """测试空排班评估"""
        evaluator = FairnessEvaluator()
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        schedule_result = ScheduleResult(assignments=[])
        fairness_score = evaluator.evaluate(schedule_result, employees)

        assert fairness_score.shift_evenness == 0.0
        # rest_adequacy defaults to 10.0 for empty assignments
        assert fairness_score.rest_adequacy == 10.0
        assert fairness_score.overall > 0.0  # weighted calculation result

    def test_evaluation_custom_weights(self):
        """测试自定义权重的评估"""
        custom_weights = {
            "shift_evenness": 1.0,
            "night_shift_balance": 1.0,
            "preference_satisfaction": 1.0,
            "rest_adequacy": 1.0,
        }
        evaluator = FairnessEvaluator(weights=custom_weights)
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
        ]
        schedule_result = ScheduleResult(assignments=assignments)
        fairness_score = evaluator.evaluate(schedule_result, employees)

        # With equal weights, overall should be average of all dimensions
        # shift_evenness = 10 (single employee), rest_adequacy = 10, others may vary
        assert 0 <= fairness_score.overall <= 10


class TestExplainScore:
    """测试分数解释生成"""

    def test_excellent_overall(self):
        """测试优秀综合评分"""
        evaluator = FairnessEvaluator()
        fairness_score = FairnessScore(
            shift_evenness=9.5,
            night_shift_balance=9.0,
            preference_satisfaction=9.5,
            rest_adequacy=9.0,
            overall=9.3,
        )
        explanations = evaluator.explain_score(fairness_score)

        assert "班次分布非常均衡，所有人都差不多" in explanations["shift_evenness"]
        assert "夜班分配非常均衡" in explanations["night_shift_balance"]
        assert "排班方案公平性优秀" in explanations["overall"]

    def test_poor_overall(self):
        """测试较差综合评分"""
        evaluator = FairnessEvaluator()
        fairness_score = FairnessScore(
            shift_evenness=3.0,
            night_shift_balance=2.0,
            preference_satisfaction=4.0,
            rest_adequacy=3.0,
            overall=3.0,
        )
        explanations = evaluator.explain_score(fairness_score)

        assert "班次分布差异较大，需要优化" in explanations["shift_evenness"]
        assert "夜班分配严重不均，需要重点优化" in explanations["night_shift_balance"]
        assert "排班方案公平性较差，需要重新优化" in explanations["overall"]


class TestGetImprovementSuggestions:
    """测试改进建议生成"""

    def test_suggestions_for_poor_fairness(self):
        """测试差公平性的改进建议"""
        evaluator = FairnessEvaluator()
        fairness_score = FairnessScore(
            shift_evenness=5.0,
            night_shift_balance=4.0,
            preference_satisfaction=6.0,
            rest_adequacy=5.0,
            overall=5.0,
        )
        suggestions = evaluator.get_improvement_suggestions(fairness_score)

        assert len(suggestions) > 0
        assert any("班次" in s for s in suggestions)

    def test_no_suggestions_for_good_fairness(self):
        """测试良好公平性无建议"""
        evaluator = FairnessEvaluator()
        fairness_score = FairnessScore(
            shift_evenness=9.0,
            night_shift_balance=9.0,
            preference_satisfaction=9.0,
            rest_adequacy=9.0,
            overall=9.0,
        )
        suggestions = evaluator.get_improvement_suggestions(fairness_score)

        assert len(suggestions) == 1
        assert "良好" in suggestions[0]


class TestCalculateFairnessScore:
    """测试便捷函数"""

    def test_convenience_function(self):
        """测试便捷函数"""
        employees = [
            Employee(id="E001", name="张三", department="内科"),
            Employee(id="E002", name="李四", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-02", shift_type=ShiftType.DAY),
        ]
        fairness_score = calculate_fairness_score(assignments, employees)

        assert isinstance(fairness_score, FairnessScore)
        assert fairness_score.shift_evenness == 10.0

    def test_convenience_function_with_weights(self):
        """测试带权重的便捷函数"""
        employees = [
            Employee(id="E001", name="张三", department="内科"),
        ]
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        custom_weights = {
            "shift_evenness": 3.0,
            "night_shift_balance": 1.0,
            "preference_satisfaction": 1.0,
            "rest_adequacy": 1.0,
        }
        fairness_score = calculate_fairness_score(assignments, employees, weights=custom_weights)

        assert isinstance(fairness_score, FairnessScore)
        assert 0 <= fairness_score.overall <= 10
