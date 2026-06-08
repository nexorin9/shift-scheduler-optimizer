"""数据模型定义 - 员工、班次、约束、排班结果"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ShiftType(Enum):
    """班次类型枚举"""

    DAY = "day"  # 白班
    NIGHT = "night"  # 夜班
    SECOND = "second"  # 副班
    OFF = "off"  # 休息

    @property
    def display_name(self) -> str:
        """获取中文显示名称"""
        names = {"day": "白班", "night": "夜班", "second": "副班", "off": "休息"}
        return names.get(self.value, "未知")


class ConstraintType(Enum):
    """约束类型枚举"""

    HARD = "hard"  # 硬约束（必须满足）
    SOFT = "soft"  # 软约束（优化目标）


@dataclass
class Qualification:
    """资质定义"""

    code: str  # 资质编码
    name: str  # 资质名称


@dataclass
class Employee:
    """员工数据模型"""

    id: str  # 员工ID
    name: str  # 姓名
    department: str  # 科室
    qualifications: List[str] = field(default_factory=list)  # 资质列表（资质编码）
    preferred_shifts: List[ShiftType] = field(default_factory=list)  # 偏好班次
    max_shifts_per_period: int = 10  # 周期内最大班次数量
    unavailable_dates: List[str] = field(default_factory=list)  # 不可用日期列表（格式：YYYY-MM-DD）
    supporting_departments: List[str] = field(default_factory=list)  # 可支援的科室列表（跨科室排班用）

    def has_qualification(self, qualification_code: str) -> bool:
        """检查员工是否具有指定资质"""
        return qualification_code in self.qualifications

    def can_support_department(self, dept: str) -> bool:
        """检查员工是否可以支援指定科室"""
        return dept in self.supporting_departments or dept == self.department

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "department": self.department,
            "qualifications": self.qualifications,
            "preferred_shifts": [s.value for s in self.preferred_shifts],
            "max_shifts_per_period": self.max_shifts_per_period,
            "unavailable_dates": self.unavailable_dates,
            "supporting_departments": self.supporting_departments,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Employee":
        """从字典创建"""
        preferred_shifts = [ShiftType(s) for s in data.get("preferred_shifts", [])]
        return cls(
            id=data["id"],
            name=data["name"],
            department=data["department"],
            qualifications=data.get("qualifications", []),
            preferred_shifts=preferred_shifts,
            max_shifts_per_period=data.get("max_shifts_per_period", 10),
            unavailable_dates=data.get("unavailable_dates", []),
            supporting_departments=data.get("supporting_departments", []),
        )


@dataclass
class ShiftDefinition:
    """班次定义"""

    type: ShiftType  # 班次类型
    name: str  # 显示名称
    required_qualifications: List[str] = field(default_factory=list)  # 所需资质
    duration_hours: int = 8  # 持续时长（小时）
    start_hour: int = 8  # 开始时间（小时）
    end_hour: int = 17  # 结束时间（小时）

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "type": self.type.value,
            "name": self.name,
            "required_qualifications": self.required_qualifications,
            "duration_hours": self.duration_hours,
            "start_hour": self.start_hour,
            "end_hour": self.end_hour,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShiftDefinition":
        """从字典创建"""
        return cls(
            type=ShiftType(data["type"]),
            name=data["name"],
            required_qualifications=data.get("required_qualifications", []),
            duration_hours=data.get("duration_hours", 8),
            start_hour=data.get("start_hour", 8),
            end_hour=data.get("end_hour", 17),
        )


@dataclass
class ShiftAssignment:
    """班次分配记录"""

    employee_id: str  # 员工ID
    date: str  # 日期（格式：YYYY-MM-DD）
    shift_type: ShiftType  # 班次类型

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "employee_id": self.employee_id,
            "date": self.date,
            "shift_type": self.shift_type.value,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShiftAssignment":
        """从字典创建"""
        return cls(
            employee_id=data["employee_id"],
            date=data["date"],
            shift_type=ShiftType(data["shift_type"]),
        )


@dataclass
class Constraint:
    """约束基类"""

    name: str  # 约束名称
    constraint_type: ConstraintType  # 约束类型
    description: str = ""  # 约束描述

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """
        验证约束是否满足
        返回违规描述列表（空列表表示满足）
        """
        raise NotImplementedError

    def penalize(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """
        计算惩罚值（仅软约束）
        返回惩罚值（0表示完全满足）
        """
        raise NotImplementedError


@dataclass
class HardConstraint(Constraint):
    """硬约束 - 必须满足的约束"""

    def __post_init__(self):
        self.constraint_type = ConstraintType.HARD

    def validate(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> List[str]:
        """验证硬约束"""
        raise NotImplementedError


@dataclass
class SoftConstraint(Constraint):
    """软约束 - 优化目标"""

    def __post_init__(self):
        self.constraint_type = ConstraintType.SOFT

    def penalize(self, assignments: List[ShiftAssignment], employees: List[Employee]) -> float:
        """计算软约束惩罚值"""
        raise NotImplementedError


@dataclass
class FairnessScore:
    """公平性评分"""

    shift_evenness: float = 0.0  # 班次均衡度（0-10）
    night_shift_balance: float = 0.0  # 夜班平衡度（0-10）
    preference_satisfaction: float = 0.0  # 偏好满足率（0-10）
    rest_adequacy: float = 0.0  # 休息充分度（0-10）
    overall: float = 0.0  # 综合评分（0-10）

    def to_dict(self) -> Dict[str, float]:
        """转换为字典"""
        return {
            "shift_evenness": self.shift_evenness,
            "night_shift_balance": self.night_shift_balance,
            "preference_satisfaction": self.preference_satisfaction,
            "rest_adequacy": self.rest_adequacy,
            "overall": self.overall,
        }


@dataclass
class FairnessComparison:
    """排班公平性比较结果"""

    dimension: str  # 比较维度名称
    score_a: float  # 方案A分数
    score_b: float  # 方案B分数
    change: float  # 变化值（score_b - score_a）
    change_percent: float  # 变化百分比
    improved: bool  # 是否改进（score_b > score_a）

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "dimension": self.dimension,
            "score_a": self.score_a,
            "score_b": self.score_b,
            "change": self.change,
            "change_percent": self.change_percent,
            "improved": self.improved,
        }


@dataclass
class ComparisonResult:
    """排班比较结果"""

    schedule_a_name: str = ""  # 方案A名称
    schedule_b_name: str = ""  # 方案B名称
    score_a: FairnessScore = field(default_factory=FairnessScore)  # 方案A公平性评分
    score_b: FairnessScore = field(default_factory=FairnessScore)  # 方案B公平性评分
    comparisons: List[FairnessComparison] = field(default_factory=list)  # 各维度比较结果
    overall_improved: bool = False  # 综合是否改进

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "schedule_a_name": self.schedule_a_name,
            "schedule_b_name": self.schedule_b_name,
            "score_a": self.score_a.to_dict(),
            "score_b": self.score_b.to_dict(),
            "comparisons": [c.to_dict() for c in self.comparisons],
            "overall_improved": self.overall_improved,
        }


@dataclass
class SchedulingPeriod:
    """排班周期定义"""

    name: str  # 周期名称，如 "第一周"、"第二周"
    start_date: str  # 周期开始日期（YYYY-MM-DD）
    end_date: str  # 周期结束日期（YYYY-MM-DD）
    min_rest_days: int = 2  # 周期内最少休息天数
    max_shifts: int = None  # 周期内最大班次数量（None表示无限制）

    def get_dates(self) -> List[str]:
        """获取周期内的所有日期"""
        from datetime import datetime, timedelta

        start = datetime.strptime(self.start_date, "%Y-%m-%d")
        end = datetime.strptime(self.end_date, "%Y-%m-%d")
        dates = []
        current = start
        while current <= end:
            dates.append(current.strftime("%Y-%m-%d"))
            current += timedelta(days=1)
        return dates

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "min_rest_days": self.min_rest_days,
            "max_shifts": self.max_shifts,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SchedulingPeriod":
        """从字典创建"""
        return cls(
            name=data.get("name", ""),
            start_date=data["start_date"],
            end_date=data["end_date"],
            min_rest_days=data.get("min_rest_days", 2),
            max_shifts=data.get("max_shifts", None),
        )


@dataclass
class ScheduleResult:
    """排班结果"""

    assignments: List[ShiftAssignment] = field(default_factory=list)  # 班次分配列表
    fairness_score: FairnessScore = field(default_factory=FairnessScore)  # 公平性评分
    solver_stats: Dict[str, Any] = field(default_factory=dict)  # 求解器统计信息
    violations: List[str] = field(default_factory=list)  # 违规列表（硬约束）
    is_feasible: bool = True  # 是否可行
    degraded_mode: bool = False  # 是否降级模式（超时回退）
    periods: List[SchedulingPeriod] = field(default_factory=list)  # 排班周期列表

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "assignments": [a.to_dict() for a in self.assignments],
            "fairness_score": self.fairness_score.to_dict(),
            "solver_stats": self.solver_stats,
            "violations": self.violations,
            "is_feasible": self.is_feasible,
            "degraded_mode": self.degraded_mode,
            "periods": [p.to_dict() for p in self.periods] if self.periods else [],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScheduleResult":
        """从字典创建"""
        assignments = [ShiftAssignment.from_dict(a) for a in data.get("assignments", [])]
        fairness_data = data.get("fairness_score", {})
        fairness_score = FairnessScore(
            shift_evenness=fairness_data.get("shift_evenness", 0.0),
            night_shift_balance=fairness_data.get("night_shift_balance", 0.0),
            preference_satisfaction=fairness_data.get("preference_satisfaction", 0.0),
            rest_adequacy=fairness_data.get("rest_adequacy", 0.0),
            overall=fairness_data.get("overall", 0.0),
        )
        periods_data = data.get("periods", [])
        periods = [SchedulingPeriod.from_dict(p) for p in periods_data]
        return cls(
            assignments=assignments,
            fairness_score=fairness_score,
            solver_stats=data.get("solver_stats", {}),
            violations=data.get("violations", []),
            is_feasible=data.get("is_feasible", True),
            degraded_mode=data.get("degraded_mode", False),
            periods=periods,
        )

    def get_employee_schedule(self, employee_id: str) -> Dict[str, ShiftType]:
        """获取指定员工的排班表（日期->班次类型）"""
        schedule = {}
        for assignment in self.assignments:
            if assignment.employee_id == employee_id:
                schedule[assignment.date] = assignment.shift_type
        return schedule

    def get_date_schedule(self, date: str) -> List[ShiftAssignment]:
        """获取指定日期的所有班次分配"""
        return [a for a in self.assignments if a.date == date]

    def get_period_for_date(self, date: str) -> Optional[SchedulingPeriod]:
        """获取指定日期所属的周期"""
        for period in self.periods:
            if period.start_date <= date <= period.end_date:
                return period
        return None

    def get_assignments_in_period(self, period: SchedulingPeriod) -> List[ShiftAssignment]:
        """获取指定周期内的所有班次分配"""
        return [a for a in self.assignments if period.start_date <= a.date <= period.end_date]


@dataclass
class Department:
    """科室定义模型"""

    name: str  # 科室名称
    priority: int = 0  # 优先级（数值越大优先级越高）
    min_staff_per_shift: int = 1  # 每班次最少人手
    max_cross_dept_assignments: int = 2  # 允许跨科室支援的最大人数

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "priority": self.priority,
            "min_staff_per_shift": self.min_staff_per_shift,
            "max_cross_dept_assignments": self.max_cross_dept_assignments,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Department":
        """从字典创建"""
        return cls(
            name=data.get("name", ""),
            priority=data.get("priority", 0),
            min_staff_per_shift=data.get("min_staff_per_shift", 1),
            max_cross_dept_assignments=data.get("max_cross_dept_assignments", 2),
        )


@dataclass
class CrossDepartmentSupport:
    """跨科室支援配置模型"""

    from_department: str  # 发起支援的科室
    to_department: str  # 被支援的科室
    max_supporting_staff: int = 2  # 最大支援人数
    shift_types: List[ShiftType] = field(default_factory=list)  # 允许支援的班次类型
    priority: int = 0  # 支援优先级

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "from_department": self.from_department,
            "to_department": self.to_department,
            "max_supporting_staff": self.max_supporting_staff,
            "shift_types": [s.value for s in self.shift_types],
            "priority": self.priority,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CrossDepartmentSupport":
        """从字典创建"""
        shift_types = [ShiftType(s) for s in data.get("shift_types", [])]
        return cls(
            from_department=data.get("from_department", ""),
            to_department=data.get("to_department", ""),
            max_supporting_staff=data.get("max_supporting_staff", 2),
            shift_types=shift_types,
            priority=data.get("priority", 0),
        )
