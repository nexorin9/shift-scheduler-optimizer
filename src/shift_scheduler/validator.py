"""约束验证器 - 对排班结果进行二次验证"""

from dataclasses import dataclass, field
from typing import Any, Dict, List

from .hard_constraints import HardConstraintSet
from .models import Employee, ScheduleResult


@dataclass
class ValidationResult:
    """验证结果"""

    is_valid: bool = True  # 是否通过所有硬约束验证
    violations: List[str] = field(default_factory=list)  # 违规列表
    violations_by_type: Dict[str, List[str]] = field(default_factory=dict)  # 按约束类型分组的违规
    total_violations: int = 0  # 违规总数
    validated_constraints: int = 0  # 已验证的约束数量

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "is_valid": self.is_valid,
            "violations": self.violations,
            "violations_by_type": self.violations_by_type,
            "total_violations": self.total_violations,
            "validated_constraints": self.validated_constraints,
        }

    def add_violations(self, constraint_name: str, violations: List[str]):
        """
        添加违规

        Args:
            constraint_name: 约束名称
            violations: 违规描述列表
        """
        if violations:
            self.violations_by_type[constraint_name] = violations
            self.violations.extend(violations)
            self.total_violations += len(violations)
            self.is_valid = False


def validate_schedule(
    schedule_result: ScheduleResult,
    hard_constraints: HardConstraintSet,
    employees: List[Employee] = None,
) -> ValidationResult:
    """
    验证排班结果是否满足所有硬约束

    Args:
        schedule_result: 排班结果
        hard_constraints: 硬约束集合
        employees: 员工列表（如果为None，则从班次分配中提取，但可能不完整）

    Returns:
        ValidationResult: 验证结果
    """
    result = ValidationResult()

    if hard_constraints is None or not hard_constraints.constraints:
        result.validated_constraints = 0
        return result

    if employees is None:
        employees = _extract_employees_from_assignments(schedule_result.assignments)

    result.validated_constraints = len(hard_constraints.constraints)

    # 逐个验证硬约束
    for constraint in hard_constraints.constraints:
        violations = constraint.validate(schedule_result.assignments, employees)
        result.add_violations(constraint.name, violations)

    return result


def validate_schedule_detailed(
    schedule_result: ScheduleResult, hard_constraints: HardConstraintSet, employees: List[Employee]
) -> ValidationResult:
    """
    验证排班结果（使用提供的员工列表）

    Args:
        schedule_result: 排班结果
        hard_constraints: 硬约束集合
        employees: 员工列表

    Returns:
        ValidationResult: 验证结果
    """
    result = ValidationResult()

    if hard_constraints is None or not hard_constraints.constraints:
        result.validated_constraints = 0
        return result

    result.validated_constraints = len(hard_constraints.constraints)

    # 逐个验证硬约束
    for constraint in hard_constraints.constraints:
        violations = constraint.validate(schedule_result.assignments, employees)
        result.add_violations(constraint.name, violations)

    return result


def _extract_employees_from_assignments(assignments: List) -> List[Employee]:
    """
    从班次分配中提取员工列表（用于验证）

    注意：这是一个简化实现，实际使用时应该传入完整的员工列表

    Args:
        assignments: 班次分配列表

    Returns:
        员工列表（从分配中提取的）
    """
    from .models import Employee

    # 收集所有员工ID
    employee_ids = set()
    for assignment in assignments:
        employee_ids.add(assignment.employee_id)

    # 构建最小员工信息（实际使用时应传入完整员工列表）
    employees = []
    for emp_id in employee_ids:
        # 创建一个最小化的员工对象
        employees.append(Employee(id=emp_id, name=emp_id, department="unknown"))  # 使用ID作为名称

    return employees


class ScheduleValidator:
    """排班结果验证器类"""

    def __init__(self, hard_constraints: HardConstraintSet):
        """
        初始化验证器

        Args:
            hard_constraints: 硬约束集合
        """
        self.hard_constraints = hard_constraints

    def validate(
        self, schedule_result: ScheduleResult, employees: List[Employee]
    ) -> ValidationResult:
        """
        验证排班结果

        Args:
            schedule_result: 排班结果
            employees: 员工列表

        Returns:
            ValidationResult: 验证结果
        """
        return validate_schedule_detailed(schedule_result, self.hard_constraints, employees)

    def validate_and_raise(self, schedule_result: ScheduleResult, employees: List[Employee]):
        """
        验证排班结果，如果不通过则抛出异常

        Args:
            schedule_result: 排班结果
            employees: 员工列表

        Raises:
            ValidationError: 当验证失败时
        """
        result = self.validate(schedule_result, employees)
        if not result.is_valid:
            raise ValidationError(result)
        return result


class ValidationError(Exception):
    """验证错误异常"""

    def __init__(self, validation_result: ValidationResult):
        """
        初始化验证错误

        Args:
            validation_result: 验证结果
        """
        self.validation_result = validation_result
        message = f"排班验证失败，共{validation_result.total_violations}项违规：\n"
        for constraint_name, violations in validation_result.violations_by_type.items():
            message += f"\n【{constraint_name}】\n"
            for v in violations:
                message += f"  - {v}\n"
        super().__init__(message)
