"""数据模型单元测试"""

from shift_scheduler.models import (
    Employee,
    FairnessScore,
    Qualification,
    ScheduleResult,
    ShiftAssignment,
    ShiftDefinition,
    ShiftType,
)


class TestShiftType:
    """测试班次类型枚举"""

    def test_shift_type_values(self):
        """测试班次类型枚举值"""
        assert ShiftType.DAY.value == "day"
        assert ShiftType.NIGHT.value == "night"
        assert ShiftType.SECOND.value == "second"
        assert ShiftType.OFF.value == "off"

    def test_shift_type_display_name(self):
        """测试班次类型中文显示名称"""
        assert ShiftType.DAY.display_name == "白班"
        assert ShiftType.NIGHT.display_name == "夜班"
        assert ShiftType.SECOND.display_name == "副班"
        assert ShiftType.OFF.display_name == "休息"


class TestEmployee:
    """测试员工数据模型"""

    def test_employee_creation(self):
        """测试员工创建"""
        emp = Employee(
            id="E001",
            name="张三",
            department="内科",
            qualifications=["Q001", "Q002"],
            preferred_shifts=[ShiftType.DAY],
            max_shifts_per_period=8,
            unavailable_dates=["2026-06-01", "2026-06-02"],
        )
        assert emp.id == "E001"
        assert emp.name == "张三"
        assert emp.department == "内科"
        assert len(emp.qualifications) == 2
        assert ShiftType.DAY in emp.preferred_shifts
        assert emp.max_shifts_per_period == 8

    def test_employee_has_qualification(self):
        """测试员工资质检查"""
        emp = Employee(id="E001", name="张三", department="内科", qualifications=["Q001", "Q002"])
        assert emp.has_qualification("Q001") is True
        assert emp.has_qualification("Q002") is True
        assert emp.has_qualification("Q003") is False

    def test_employee_to_dict(self):
        """测试员工转字典"""
        emp = Employee(
            id="E001",
            name="张三",
            department="内科",
            qualifications=["Q001"],
            preferred_shifts=[ShiftType.DAY],
            max_shifts_per_period=10,
        )
        d = emp.to_dict()
        assert d["id"] == "E001"
        assert d["name"] == "张三"
        assert d["qualifications"] == ["Q001"]
        assert d["preferred_shifts"] == ["day"]
        assert d["max_shifts_per_period"] == 10

    def test_employee_from_dict(self):
        """测试从字典创建员工"""
        data = {
            "id": "E001",
            "name": "张三",
            "department": "内科",
            "qualifications": ["Q001", "Q002"],
            "preferred_shifts": ["day", "night"],
            "max_shifts_per_period": 8,
            "unavailable_dates": ["2026-06-01"],
        }
        emp = Employee.from_dict(data)
        assert emp.id == "E001"
        assert emp.name == "张三"
        assert emp.department == "内科"
        assert len(emp.qualifications) == 2
        assert ShiftType.DAY in emp.preferred_shifts
        assert ShiftType.NIGHT in emp.preferred_shifts
        assert emp.max_shifts_per_period == 8
        assert len(emp.unavailable_dates) == 1

    def test_employee_from_dict_minimal(self):
        """测试从最小字典创建员工"""
        data = {"id": "E001", "name": "张三", "department": "内科"}
        emp = Employee.from_dict(data)
        assert emp.id == "E001"
        assert emp.name == "张三"
        assert emp.department == "内科"
        assert emp.qualifications == []
        assert emp.preferred_shifts == []
        assert emp.max_shifts_per_period == 10  # 默认值


class TestShiftDefinition:
    """测试班次定义"""

    def test_shift_definition_creation(self):
        """测试班次定义创建"""
        shift = ShiftDefinition(
            type=ShiftType.DAY,
            name="白班",
            required_qualifications=["Q001"],
            duration_hours=8,
            start_hour=8,
            end_hour=17,
        )
        assert shift.type == ShiftType.DAY
        assert shift.name == "白班"
        assert "Q001" in shift.required_qualifications
        assert shift.duration_hours == 8
        assert shift.start_hour == 8
        assert shift.end_hour == 17

    def test_shift_definition_to_dict(self):
        """测试班次定义转字典"""
        shift = ShiftDefinition(
            type=ShiftType.NIGHT,
            name="夜班",
            required_qualifications=["Q002"],
            duration_hours=12,
            start_hour=20,
            end_hour=8,
        )
        d = shift.to_dict()
        assert d["type"] == "night"
        assert d["name"] == "夜班"
        assert d["required_qualifications"] == ["Q002"]
        assert d["duration_hours"] == 12

    def test_shift_definition_from_dict(self):
        """测试从字典创建班次定义"""
        data = {
            "type": "day",
            "name": "白班",
            "required_qualifications": ["Q001"],
            "duration_hours": 8,
            "start_hour": 8,
            "end_hour": 17,
        }
        shift = ShiftDefinition.from_dict(data)
        assert shift.type == ShiftType.DAY
        assert shift.name == "白班"
        assert shift.required_qualifications == ["Q001"]
        assert shift.duration_hours == 8


class TestShiftAssignment:
    """测试班次分配"""

    def test_shift_assignment_creation(self):
        """测试班次分配创建"""
        assignment = ShiftAssignment(
            employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY
        )
        assert assignment.employee_id == "E001"
        assert assignment.date == "2026-06-01"
        assert assignment.shift_type == ShiftType.DAY

    def test_shift_assignment_to_dict(self):
        """测试班次分配转字典"""
        assignment = ShiftAssignment(
            employee_id="E001", date="2026-06-01", shift_type=ShiftType.NIGHT
        )
        d = assignment.to_dict()
        assert d["employee_id"] == "E001"
        assert d["date"] == "2026-06-01"
        assert d["shift_type"] == "night"

    def test_shift_assignment_from_dict(self):
        """测试从字典创建班次分配"""
        data = {"employee_id": "E001", "date": "2026-06-01", "shift_type": "night"}
        assignment = ShiftAssignment.from_dict(data)
        assert assignment.employee_id == "E001"
        assert assignment.date == "2026-06-01"
        assert assignment.shift_type == ShiftType.NIGHT


class TestFairnessScore:
    """测试公平性评分"""

    def test_fairness_score_creation(self):
        """测试公平性评分创建"""
        score = FairnessScore(
            shift_evenness=8.5,
            night_shift_balance=7.0,
            preference_satisfaction=9.0,
            rest_adequacy=8.0,
            overall=8.1,
        )
        assert score.shift_evenness == 8.5
        assert score.night_shift_balance == 7.0
        assert score.preference_satisfaction == 9.0
        assert score.rest_adequacy == 8.0
        assert score.overall == 8.1

    def test_fairness_score_defaults(self):
        """测试公平性评分默认值"""
        score = FairnessScore()
        assert score.shift_evenness == 0.0
        assert score.night_shift_balance == 0.0
        assert score.preference_satisfaction == 0.0
        assert score.rest_adequacy == 0.0
        assert score.overall == 0.0

    def test_fairness_score_to_dict(self):
        """测试公平性评分转字典"""
        score = FairnessScore(
            shift_evenness=8.0,
            night_shift_balance=7.5,
            preference_satisfaction=9.0,
            rest_adequacy=8.5,
            overall=8.3,
        )
        d = score.to_dict()
        assert d["shift_evenness"] == 8.0
        assert d["night_shift_balance"] == 7.5
        assert d["preference_satisfaction"] == 9.0
        assert d["rest_adequacy"] == 8.5
        assert d["overall"] == 8.3


class TestScheduleResult:
    """测试排班结果"""

    def test_schedule_result_creation(self):
        """测试排班结果创建"""
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.NIGHT),
        ]
        fairness = FairnessScore(shift_evenness=8.0, overall=8.0)
        result = ScheduleResult(
            assignments=assignments,
            fairness_score=fairness,
            solver_stats={"solve_time": 1.5},
            violations=[],
            is_feasible=True,
            degraded_mode=False,
        )
        assert len(result.assignments) == 2
        assert result.fairness_score.shift_evenness == 8.0
        assert result.solver_stats["solve_time"] == 1.5
        assert result.is_feasible is True
        assert result.degraded_mode is False

    def test_schedule_result_get_employee_schedule(self):
        """测试获取员工排班表"""
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        result = ScheduleResult(assignments=assignments)

        emp_schedule = result.get_employee_schedule("E001")
        assert len(emp_schedule) == 2
        assert emp_schedule["2026-06-01"] == ShiftType.DAY
        assert emp_schedule["2026-06-02"] == ShiftType.NIGHT

        emp_schedule_e002 = result.get_employee_schedule("E002")
        assert len(emp_schedule_e002) == 1

        emp_schedule_e003 = result.get_employee_schedule("E003")
        assert len(emp_schedule_e003) == 0

    def test_schedule_result_get_date_schedule(self):
        """测试获取指定日期的排班"""
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
            ShiftAssignment(employee_id="E002", date="2026-06-01", shift_type=ShiftType.NIGHT),
            ShiftAssignment(employee_id="E001", date="2026-06-02", shift_type=ShiftType.DAY),
        ]
        result = ScheduleResult(assignments=assignments)

        date_schedule = result.get_date_schedule("2026-06-01")
        assert len(date_schedule) == 2

        date_schedule_06_02 = result.get_date_schedule("2026-06-02")
        assert len(date_schedule_06_02) == 1

        date_schedule_06_03 = result.get_date_schedule("2026-06-03")
        assert len(date_schedule_06_03) == 0

    def test_schedule_result_to_dict(self):
        """测试排班结果转字典"""
        assignments = [
            ShiftAssignment(employee_id="E001", date="2026-06-01", shift_type=ShiftType.DAY),
        ]
        fairness = FairnessScore(shift_evenness=8.0, overall=8.0)
        result = ScheduleResult(
            assignments=assignments,
            fairness_score=fairness,
            solver_stats={"solve_time": 1.2},
            is_feasible=True,
        )
        d = result.to_dict()
        assert len(d["assignments"]) == 1
        assert d["fairness_score"]["shift_evenness"] == 8.0
        assert d["solver_stats"]["solve_time"] == 1.2
        assert d["is_feasible"] is True

    def test_schedule_result_from_dict(self):
        """测试从字典创建排班结果"""
        data = {
            "assignments": [
                {"employee_id": "E001", "date": "2026-06-01", "shift_type": "day"},
                {"employee_id": "E002", "date": "2026-06-01", "shift_type": "night"},
            ],
            "fairness_score": {
                "shift_evenness": 8.0,
                "night_shift_balance": 7.5,
                "preference_satisfaction": 9.0,
                "rest_adequacy": 8.5,
                "overall": 8.3,
            },
            "solver_stats": {"solve_time": 2.1},
            "violations": [],
            "is_feasible": True,
            "degraded_mode": False,
        }
        result = ScheduleResult.from_dict(data)
        assert len(result.assignments) == 2
        assert result.fairness_score.overall == 8.3
        assert result.solver_stats["solve_time"] == 2.1
        assert result.is_feasible is True


class TestQualification:
    """测试资质定义"""

    def test_qualification_creation(self):
        """测试资质创建"""
        qual = Qualification(code="Q001", name="心电图操作资质")
        assert qual.code == "Q001"
        assert qual.name == "心电图操作资质"
