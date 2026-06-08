"""HTML 报告生成模块"""

import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import Employee, FairnessScore, ScheduleResult, ShiftAssignment, ShiftType


class DateInfo:
    """日期信息（用于模板渲染）"""

    def __init__(self, date_str: str, shift_map: Dict[str, ShiftType]):
        self.date_str = date_str
        self.day = date_str[5:]  # MM-DD format
        self.shift_map = shift_map

        # 解析星期
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        weekday_map = {0: "周一", 1: "周二", 2: "周三", 3: "周四", 4: "周五", 5: "周六", 6: "周日"}
        self.weekday = weekday_map[dt.weekday()]
        self.is_weekend = dt.weekday() >= 5
        self.is_holiday = False  # 可扩展节假日判断


def generate_html_report(
    schedule_result: ScheduleResult,
    fairness_score: FairnessScore,
    employees: List[Employee],
    dates: List[str],
    output_path: str,
    department: Optional[str] = None,
    template_path: Optional[str] = None,
) -> None:
    """
    生成 HTML 排班报告

    Args:
        schedule_result: 排班结果
        fairness_score: 公平性评分
        employees: 员工列表
        dates: 日期列表
        output_path: 输出文件路径
        department: 科室名称（可选）
        template_path: 模板路径（可选，默认使用 templates/schedule_template.html）
    """
    # 获取模板目录
    if template_path is None:
        template_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "templates"
        )
    else:
        template_dir = os.path.dirname(template_path)

    template_name = os.path.basename(template_path) if template_path else "schedule_template.html"

    # 创建 Jinja2 环境
    env = Environment(
        loader=FileSystemLoader(template_dir), autoescape=select_autoescape(["html", "xml"])
    )

    # 加载模板
    template = env.get_template(template_name)

    # 构建员工排班映射：(员工ID, 日期) ->班次
    assignment_map: Dict[tuple, ShiftType] = {}
    for assignment in schedule_result.assignments:
        assignment_map[(assignment.employee_id, assignment.date)] = assignment.shift_type

    # 构建员工ID到员工对象的映射
    employee_map: Dict[str, Employee] = {emp.id: emp for emp in employees}

    # 构建日期信息列表
    date_infos = []
    for date_str in dates:
        shift_map = {}
        for emp in employees:
            shift_map[emp.id] = assignment_map.get((emp.id, date_str), ShiftType.OFF)
        date_infos.append(DateInfo(date_str, shift_map))

    # 获取违规列表
    violations = schedule_result.violations or []

    # 渲染模板
    html_content = template.render(
        department=department,
        degraded_mode=schedule_result.degraded_mode,
        fairness_score=fairness_score,
        employees=employees,
        dates=date_infos,
        violations=violations,
    )

    # 写入文件
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)


def export_csv(
    schedule_result: ScheduleResult, employees: List[Employee], dates: List[str], output_path: str
) -> None:
    """
    导出排班结果为 CSV 格式

    Args:
        schedule_result: 排班结果
        employees: 员工列表
        dates: 日期列表
        output_path: 输出文件路径
    """
    # 构建员工排班映射
    assignment_map: Dict[tuple, ShiftType] = {}
    for assignment in schedule_result.assignments:
        assignment_map[(assignment.employee_id, assignment.date)] = assignment.shift_type

    lines = []
    lines.append("员工ID,员工姓名,科室,日期,班次类型,班次名称")

    for emp in employees:
        for date_str in dates:
            shift_type = assignment_map.get((emp.id, date_str), ShiftType.OFF)
            shift_name = _get_shift_display_name(shift_type)
            lines.append(
                f"{emp.id},{emp.name},{emp.department},{date_str},"
                f"{shift_type.value},{shift_name}"
            )

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def _get_shift_display_name(shift_type: ShiftType) -> str:
    """获取班次显示名称"""
    name_map = {
        ShiftType.DAY: "白班",
        ShiftType.NIGHT: "夜班",
        ShiftType.SECOND: "副班",
        ShiftType.OFF: "休息",
    }
    return name_map.get(shift_type, "未知")


def import_schedule_from_csv(csv_path: str) -> tuple:
    """
    从 CSV 文件导入排班结果

    Args:
        csv_path: CSV 文件路径
        CSV格式: 员工ID,员工姓名,科室,日期,班次类型,班次名称

    Returns:
        (schedule_result, employees, dates):排班结果、员工列表、日期列表
    """
    import csv

    assignments = []
    employee_map = {}  # employee_id -> Employee
    dates_set = set()

    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            employee_id = row["员工ID"]
            employee_name = row["员工姓名"]
            department = row["科室"]
            date_str = row["日期"]
            shift_type_str = row["班次类型"]

            # 解析班次类型
            shift_type_map = {
                "day": ShiftType.DAY,
                "night": ShiftType.NIGHT,
                "second": ShiftType.SECOND,
                "off": ShiftType.OFF,
            }
            shift_type = shift_type_map.get(shift_type_str, ShiftType.OFF)

            # 添加分配记录
            assignments.append(
                ShiftAssignment(employee_id=employee_id, date=date_str, shift_type=shift_type)
            )

            # 记录日期
            dates_set.add(date_str)

            # 创建或更新员工信息
            if employee_id not in employee_map:
                employee_map[employee_id] = Employee(
                    id=employee_id, name=employee_name, department=department
                )

    # 构建排班结果
    schedule_result = ScheduleResult(assignments=assignments)

    # 构建员工列表
    employees = list(employee_map.values())

    # 构建日期列表（排序）
    dates = sorted(list(dates_set))

    return schedule_result, employees, dates


def save_history(schedule_result: ScheduleResult, config: Dict[str, Any], output_dir: str) -> str:
    """
    保存排班历史记录

    Args:
        schedule_result: 排班结果
        config: 配置字典
        output_dir: 输出目录

    Returns:
        保存的文件路径
    """
    import json
    import time

    os.makedirs(output_dir, exist_ok=True)

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = f"schedule_history_{timestamp}.json"
    filepath = os.path.join(output_dir, filename)

    history_data = {
        "timestamp": timestamp,
        "config": config,
        "schedule_result": schedule_result.to_dict(),
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(history_data, f, ensure_ascii=False, indent=2)

    return filepath


def list_history(output_dir: str) -> List[Dict[str, str]]:
    """
    列出历史记录

    Args:
        output_dir: 历史记录目录

    Returns:
        历史记录列表（包含 timestamp 和 filepath）
    """
    import re

    if not os.path.exists(output_dir):
        return []

    history_files = []
    pattern = re.compile(r"schedule_history_(\d{8}_\d{6})\.json")

    for filename in os.listdir(output_dir):
        match = pattern.match(filename)
        if match:
            filepath = os.path.join(output_dir, filename)
            history_files.append({"timestamp": match.group(1), "filepath": filepath})

    # 按时间戳排序（最新的在前）
    history_files.sort(key=lambda x: x["timestamp"], reverse=True)

    return history_files


def replay_history(filepath: str) -> Dict[str, Any]:
    """
    读取历史记录文件，返回完整的历史数据

    Args:
        filepath: 历史记录文件路径

    Returns:
        历史记录数据（包含 config、schedule_result、timestamp）
    """
    import json

    with open(filepath, "r", encoding="utf-8") as f:
        history_data = json.load(f)

    return history_data
