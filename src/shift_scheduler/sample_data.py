"""模拟数据生成器 - 用于CLI演示和测试"""

import random
from datetime import date, timedelta
from typing import Any, Dict, List

from .models import Employee, ShiftType

# 常见科室列表
DEPARTMENTS = ["内科", "外科", "儿科", "妇产科", "急诊科", "ICU", "手术室", "门诊"]

# 常见资质列表
QUALIFICATIONS = [
    "N0",
    "N1",
    "N2",
    "N3",
    "N4",  # 护理层级
    "ICU资质",
    "手术室资质",
    "急诊资质",
    "儿科资质",
]

# 常见姓名列表（中文）
FIRST_NAMES = [
    "张",
    "王",
    "李",
    "刘",
    "陈",
    "杨",
    "赵",
    "黄",
    "周",
    "吴",
    "徐",
    "孙",
    "胡",
    "朱",
    "高",
    "林",
    "何",
    "郭",
    "马",
    "罗",
]
SECOND_NAMES = [
    "伟",
    "芳",
    "娜",
    "敏",
    "静",
    "丽",
    "强",
    "磊",
    "军",
    "洋",
    "艳",
    "勇",
    "秀英",
    "杰",
    "娟",
    "涛",
    "明",
    "超",
    "秀兰",
    "霞",
]


def generate_sample_employees(n: int = 20) -> List[Employee]:
    """
    生成指定数量的模拟员工

    Args:
        n:生成的员工数量

    Returns:
        员工列表
    """
    employees = []
    used_names = set()

    for i in range(n):
        # 生成不重复的姓名
        while True:
            first = random.choice(FIRST_NAMES)
            second = random.choice(SECOND_NAMES)
            name = first + second
            if name not in used_names:
                used_names.add(name)
                break

        # 随机分配科室
        department = random.choice(DEPARTMENTS)

        # 随机分配资质（1-4个）
        num_quals = random.randint(1, 4)
        qualifications = random.sample(QUALIFICATIONS, num_quals)

        # 随机偏好班次（可选）
        preferred_shifts = []
        if random.random() > 0.3:
            num_preferred = random.randint(1, 2)
            preferred_shifts = random.sample([ShiftType.DAY, ShiftType.NIGHT], num_preferred)

        # 随机最大班次数量
        max_shifts = random.randint(8, 12)

        # 偶尔添加不可用日期（10%概率）
        unavailable_dates = []
        if random.random() > 0.9:
            start_date = date.today() + timedelta(days=random.randint(1, 30))
            unavailable_dates = [
                (start_date + timedelta(days=d)).strftime("%Y-%m-%d")
                for d in range(random.randint(1, 3))
            ]

        employee = Employee(
            id=f"EMP{i+1:03d}",
            name=name,
            department=department,
            qualifications=qualifications,
            preferred_shifts=preferred_shifts,
            max_shifts_per_period=max_shifts,
            unavailable_dates=unavailable_dates,
        )
        employees.append(employee)

    return employees


def generate_sample_shifts() -> List[Dict[str, Any]]:
    """
    生成示例班次定义列表

    Returns:
        班次定义列表
    """
    return [
        {
            "type": "day",
            "name": "白班",
            "required_qualifications": ["N0", "N1", "N2", "N3", "N4"],
            "duration_hours": 8,
            "start_hour": 8,
            "end_hour": 17,
        },
        {
            "type": "night",
            "name": "夜班",
            "required_qualifications": ["N1", "N2", "N3", "N4"],
            "duration_hours": 12,
            "start_hour": 17,
            "end_hour": 5,
        },
        {
            "type": "second",
            "name": "副班",
            "required_qualifications": ["N0", "N1", "N2", "N3", "N4"],
            "duration_hours": 8,
            "start_hour": 14,
            "end_hour": 22,
        },
        {
            "type": "off",
            "name": "休息",
            "required_qualifications": [],
            "duration_hours": 0,
            "start_hour": 0,
            "end_hour": 0,
        },
    ]


def generate_sample_config() -> Dict[str, Any]:
    """
    生成完整配置示例

    Returns:
        完整配置字典
    """
    employees = generate_sample_employees(20)
    shifts = generate_sample_shifts()

    # 生成日期范围（未来14天）
    start_date = date.today()
    dates = [(start_date + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(14)]

    config = {
        "period_start": dates[0],
        "period_end": dates[-1],
        "employees": [e.to_dict() for e in employees],
        "shift_definitions": shifts,
        "hard_constraints": [
            {
                "type": "qualification_match",
                "name": "资质匹配",
                "description": "员工资质必须覆盖班次要求",
            },
            {
                "type": "mutual_exclusion",
                "name": "互斥约束",
                "description": "某些员工不能连续值夜班",
                "employee_pairs": [["EMP001", "EMP002"], ["EMP003", "EMP004"]],
            },
            {
                "type": "consecutive_night_limit",
                "name": "连班限制",
                "description": "同一员工不能连续两天值夜班",
                "max_consecutive_nights": 2,
            },
            {
                "type": "max_shifts_per_period",
                "name": "最大班次约束",
                "description": "单人最多N个班次/周期",
                "max_shifts": 10,
            },
        ],
        "soft_constraints": [
            {
                "type": "preference",
                "name": "偏好约束",
                "description": "尽量满足员工班次偏好",
                "weight": 2.0,
            },
            {
                "type": "evenness",
                "name": "公平性约束",
                "description": "班次数量尽量均衡",
                "weight": 3.0,
            },
            {
                "type": "rest_adequacy",
                "name": "休息充分约束",
                "description": "两个班次之间至少12小时",
                "min_rest_hours": 12,
                "weight": 1.0,
            },
        ],
        "solver": {
            "timeout_seconds": 30,
            "max_iterations": 10000,
            "enable_degraded_mode": True,
            "degraded_timeout_seconds": 10,
        },
        "periods": [],  # 默认无多周期配置
    }

    return config


def generate_multi_period_config(num_periods: int = 2, days_per_period: int = 7) -> Dict[str, Any]:
    """
    生成多周期排班配置示例

    Args:
        num_periods: 周期数量（默认2周）
        days_per_period: 每个周期的天数（默认7天）

    Returns:
        多周期配置字典
    """
    employees = generate_sample_employees(20)
    shifts = generate_sample_shifts()

    # 生成多周期日期
    start_date = date.today()
    all_dates = [
        (start_date + timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range(num_periods * days_per_period)
    ]

    # 构建周期列表
    periods = []
    for i in range(num_periods):
        period_start = all_dates[i * days_per_period]
        period_end = all_dates[(i + 1) * days_per_period - 1]
        periods.append(
            {
                "name": f"第{i + 1}周",
                "start_date": period_start,
                "end_date": period_end,
                "min_rest_days": 2,
                "max_shifts": 5,  # 每周最多5个班次
            }
        )

    config = {
        "period_start": all_dates[0],
        "period_end": all_dates[-1],
        "employees": [e.to_dict() for e in employees],
        "shift_definitions": shifts,
        "hard_constraints": [
            {
                "type": "qualification_match",
                "name": "资质匹配",
                "description": "员工资质必须覆盖班次要求",
            },
            {
                "type": "consecutive_night_limit",
                "name": "连班限制",
                "description": "同一员工不能连续两天值夜班",
                "max_consecutive_nights": 2,
            },
            {
                "type": "max_shifts_per_period",
                "name": "最大班次约束",
                "description": "单人最多N个班次/周期",
                "max_shifts": 6,
            },
        ],
        "soft_constraints": [
            {
                "type": "preference",
                "name": "偏好约束",
                "description": "尽量满足员工班次偏好",
                "weight": 2.0,
            },
            {
                "type": "evenness",
                "name": "公平性约束",
                "description": "班次数量尽量均衡",
                "weight": 3.0,
            },
        ],
        "solver": {
            "timeout_seconds": 30,
            "max_iterations": 10000,
            "enable_degraded_mode": True,
            "degraded_timeout_seconds": 10,
        },
        "periods": periods,
    }

    return config


def save_config_to_yaml(config: Dict[str, Any], output_path: str) -> None:
    """
    将配置保存为YAML文件

    Args:
        config: 配置字典
        output_path: 输出文件路径
    """
    import yaml

    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False, sort_keys=False)


def load_config_from_yaml(yaml_path: str) -> Dict[str, Any]:
    """
    从YAML文件加载配置

    Args:
        yaml_path: YAML文件路径

    Returns:
        配置字典
    """
    import yaml

    with open(yaml_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def generate_cross_department_config(
    num_departments: int = 3, employees_per_dept: int = 5, days: int = 14
) -> Dict[str, Any]:
    """
    生成跨科室支援排班配置示例

    Args:
        num_departments: 科室数量（默认3个）
        employees_per_dept: 每个科室的员工数量（默认5人）
        days: 排班天数（默认14天）

    Returns:
        跨科室排班配置字典
    """
    all_employees = []
    all_departments = []

    # 常用科室列表
    depts = ["内科", "外科", "急诊科", "ICU", "儿科", "妇产科"]
    selected_depts = depts[:num_departments]

    for dept in selected_depts:
        # 创建该科室的员工
        for i in range(employees_per_dept):
            emp_id = f"EMP{len(all_employees) + 1:03d}"
            # 生成姓名
            first = random.choice(FIRST_NAMES)
            second = random.choice(SECOND_NAMES)
            name = first + second

            # 随机资质
            num_quals = random.randint(1, 3)
            qualifications = random.sample(QUALIFICATIONS, num_quals)

            # 偏好班次
            preferred_shifts = []
            if random.random() > 0.3:
                num_preferred = random.randint(1, 2)
                preferred_shifts = random.sample([ShiftType.DAY, ShiftType.NIGHT], num_preferred)

            # 支援科室配置 - 每个员工可以支援相邻科室
            supporting_departments = []
            dept_idx = selected_depts.index(dept)
            if dept_idx > 0:
                supporting_departments.append(selected_depts[dept_idx - 1])
            if dept_idx < len(selected_depts) - 1:
                supporting_departments.append(selected_depts[dept_idx + 1])

            # 某些员工可以支援急诊
            if random.random() > 0.7 and "急诊科" not in selected_depts:
                supporting_departments.append("急诊科")

            employee = Employee(
                id=emp_id,
                name=name,
                department=dept,
                qualifications=qualifications,
                preferred_shifts=preferred_shifts,
                max_shifts_per_period=random.randint(8, 12),
                unavailable_dates=[],
                supporting_departments=supporting_departments,
            )
            all_employees.append(employee)

        # 添加科室定义
        all_departments.append(
            {
                "name": dept,
                "priority": random.randint(0, 3),
                "min_staff_per_shift": 1,
                "max_cross_dept_assignments": 2,
            }
        )

    shifts = generate_sample_shifts()

    # 生成日期范围
    start_date = date.today()
    all_dates = [(start_date + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days)]

    # 构建跨科室支援规则
    cross_dept_support = []
    for i, from_dept in enumerate(selected_depts):
        for j, to_dept in enumerate(selected_depts):
            if i != j:
                cross_dept_support.append(
                    {
                        "from_department": from_dept,
                        "to_department": to_dept,
                        "max_supporting_staff": 2,
                        "shift_types": ["day", "night", "second"],
                        "priority": random.randint(0, 3),
                    }
                )

    config = {
        "period_start": all_dates[0],
        "period_end": all_dates[-1],
        "employees": [e.to_dict() for e in all_employees],
        "shift_definitions": shifts,
        "departments": all_departments,
        "cross_department_support": cross_dept_support,
        "hard_constraints": [
            {
                "type": "qualification_match",
                "name": "资质匹配约束",
                "description": "员工资质必须覆盖班次要求",
            },
            {
                "type": "consecutive_night_limit",
                "name": "连班限制",
                "description": "同一员工不能连续两天值夜班",
                "max_consecutive_nights": 2,
            },
            {
                "type": "max_shifts_per_period",
                "name": "最大班次约束",
                "description": "单人最多N个班次/周期",
                "max_shifts": 10,
            },
            {
                "type": "daily_min_staff",
                "name": "每日最低人数约束",
                "description": "每天每个科室至少需要N名护士在岗",
                "params": {"min_per_department": 1},
            },
        ],
        "soft_constraints": [
            {
                "type": "preference",
                "name": "偏好约束",
                "description": "尽量满足员工班次偏好",
                "weight": 2.0,
            },
            {
                "type": "evenness",
                "name": "公平性约束",
                "description": "班次数量尽量均衡",
                "weight": 3.0,
            },
            {
                "type": "rest_adequacy",
                "name": "休息充分约束",
                "description": "两个班次之间至少12小时",
                "min_rest_hours": 12,
                "weight": 1.0,
            },
        ],
        "solver": {
            "timeout_seconds": 30,
            "max_iterations": 10000,
            "enable_degraded_mode": True,
            "degraded_timeout_seconds": 10,
        },
        "periods": [],
    }

    return config
