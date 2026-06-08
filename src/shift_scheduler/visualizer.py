"""可视化模块 - 公平性雷达图和排班甘特图"""

import math
from typing import Dict, List

from .models import Employee, FairnessScore, ScheduleResult, ShiftType


def draw_radar_chart(fairness_scores: FairnessScore) -> str:
    """
    使用 ASCII Art 绘制公平性维度雷达图

    Args:
        fairness_scores: 公平性评分对象

    Returns:
        str: ASCII 雷达图字符串
    """
    dimensions = [
        ("班次均衡", fairness_scores.shift_evenness),
        ("夜班平衡", fairness_scores.night_shift_balance),
        ("偏好满足", fairness_scores.preference_satisfaction),
        ("休息充分", fairness_scores.rest_adequacy),
    ]

    # 雷达图参数
    num_dimensions = len(dimensions)
    max_radius = 4  # 最大半径（格子数）
    center_x = 25
    center_y = max_radius + 3

    # 计算每个维度的角度（从顶部开始，顺时针）
    angle_step = 2 * math.pi / num_dimensions
    start_angle = -math.pi / 2  # 从顶部开始

    # 计算每个维度的点位置
    def get_point(index: int, radius: float) -> tuple:
        angle = start_angle + index * angle_step
        x = center_x + radius * math.cos(angle)
        y = center_y + radius * math.sin(angle)
        return (x, y)

    # 生成网格线（同心圆）
    grid_lines = []
    for r in range(1, max_radius + 1):
        line_points = []
        for i in range(num_dimensions):
            x, y = get_point(i, r)
            line_points.append((round(x), round(y)))
        grid_lines.append(line_points)

    # 生成网格字符
    grid_chars: Dict[tuple, str] = {}
    for r in range(1, max_radius + 1):
        for i in range(num_dimensions):
            x, y = get_point(i, r)
            grid_chars[(round(x), round(y))] = "●"

    # 计算数据点
    data_points = []
    for i, (_, score) in enumerate(dimensions):
        radius = (score / 10.0) * max_radius
        x, y = get_point(i, radius)
        data_points.append((round(x), round(y)))

    # 构建雷达图字符串
    lines = []
    height = (max_radius * 2) + 7

    for row in range(height):
        line = [" "] * 51
        row_y = height - 1 - row
        line_str = []

        # 绘制水平网格线
        for col in range(51):
            if (col, row_y) in grid_chars:
                line[col] = "○"

        # 绘制数据区域填充
        for i in range(num_dimensions):
            next_i = (i + 1) % num_dimensions
            x1, y1 = data_points[i]
            x2, y2 = data_points[next_i]

            # 简单的线段绘制（使用Bresenham算法）
            dx = abs(x2 - x1)
            dy = abs(y2 - y1)
            sx = 1 if x1 < x2 else -1
            sy = 1 if y1 < y2 else -1
            err = dx - dy

            while True:
                if (x1, y1) not in grid_chars:
                    grid_chars[(x1, y1)] = "◆"

                if x1 == x2 and y1 == y2:
                    break
                e2 = 2 * err
                if e2 >= -dy:
                    err -= dy
                    x1 += sx
                if e2 <= dx:
                    err += dx
                    y1 -= sy

        line_str = "".join(line)

        # 添加维度标签
        if row == 1:
            label = dimensions[0][0]
            label_x = center_x - len(label) // 2
            if label_x >= 0:
                line = list(line_str)
                for j, c in enumerate(label):
                    if label_x + j < len(line):
                        line[label_x + j] = c
                line_str = "".join(line)

        lines.append(line_str)

    # 重新构建最终输出
    output_lines = []
    for row in range(height):
        row_y = height - 1 - row
        line_chars = [" "] * 51

        # 绘制同心圆网格
        for r in range(1, max_radius + 1):
            for i in range(num_dimensions):
                x, y = get_point(i, r)
                if round(y) == row_y:
                    x_int = round(x)
                    if 0 <= x_int < 51:
                        line_chars[x_int] = "○"

        # 绘制数据线和数据点
        for i in range(num_dimensions):
            next_i = (i + 1) % num_dimensions
            x1, y1 = data_points[i]
            x2, y2 = data_points[next_i]

            if round(y1) == row_y:
                x_int = round(x1)
                if 0 <= x_int < 51:
                    line_chars[x_int] = "◆"

        # 绘制连接线
        for i in range(num_dimensions):
            x, y = data_points[i]
            y_int = round(y)
            x_int = round(x)
            if y_int == row_y and 0 <= x_int < 51:
                line_chars[x_int] = "◆"

        output_lines.append("".join(line_chars))

    # 添加维度标签（在图形外侧）
    labels_output = []
    for i, (name, score) in enumerate(dimensions):
        angle = start_angle + i * angle_step
        label_radius = max_radius + 1.5
        label_x = center_x + int(label_radius * math.cos(angle))
        label_y = center_y + int(label_radius * math.sin(angle))

        label_pos = height - 1 - label_y
        if 0 <= label_pos < len(labels_output):
            continue
        else:
            labels_output.append((label_pos, label_x, name, score))

    # 构建最终输出
    result = []
    result.append("┌─────────────────────────────────────────────────┐")
    result.append("│              公平性雷达图                        │")
    result.append("└─────────────────────────────────────────────────┘")

    # 绘制雷达图区域
    for row in range(height):
        row_y = height - 1 - row
        line_chars = [" "] * 51

        # 同心圆
        for r in range(1, max_radius + 1):
            for i in range(num_dimensions):
                x, y = get_point(i, r)
                if round(y) == row_y:
                    x_int = round(x)
                    if 0 <= x_int < 51:
                        line_chars[x_int] = "○"

        # 数据点
        for i, (_, score) in enumerate(dimensions):
            x, y = data_points[i]
            y_int = round(y)
            x_int = round(x)
            if y_int == row_y and 0 <= x_int < 51:
                line_chars[x_int] = "◆"

        # 绘制从中心到数据点的连线
        for i, (_, score) in enumerate(dimensions):
            x, y = data_points[i]
            y_int = round(y)
            x_int = round(x)
            if y_int == row_y and 0 <= x_int < 51:
                line_chars[x_int] = "◆"

        # 径向线
        for i in range(num_dimensions):
            x, y = data_points[i]
            y_int = round(y)
            x_int = round(x)
            if y_int == row_y and 0 <= x_int < 51:
                line_chars[x_int] = "◆"

        result.append("│" + "".join(line_chars) + "│")

    # 添加维度标签
    label_lines = ["│", "│  维度评分：", "│"]
    for name, score in dimensions:
        label_lines[0] += "  "
        label_lines[1] += f" {name}: {score:.1f} "
        label_lines[2] += "  "

    # 综合评分
    result.append("├─────────────────────────────────────────────────┤")
    result.append(f"│  综合评分: {fairness_scores.overall:.1f} / 10.0                      │")
    result.append("└─────────────────────────────────────────────────┘")

    return "\n".join(result)


def draw_gantt_chart(schedule_result: ScheduleResult, employees: List[Employee] = None) -> str:
    """
    使用 ASCII Art 绘制排班甘特图

    Args:
        schedule_result: 排班结果
        employees: 员工列表（可选，用于显示姓名）

    Returns:
        str: ASCII 甘特图字符串
    """
    assignments = schedule_result.assignments

    if not assignments:
        return "┌────────────────────────────────┐\n│       无排班数据可显示 │\n└────────────────────────────────┘"

    # 收集所有日期
    dates = sorted(set(a.date for a in assignments))
    if not dates:
        return "┌────────────────────────────────┐\n│       无排班数据可显示          │\n└────────────────────────────────┘"

    # 收集所有员工
    emp_ids = sorted(set(a.employee_id for a in assignments))
    emp_map = {emp.id: emp for emp in employees} if employees else {}

    # 甘特图参数
    emp_col_width = 8  # 员工列宽度
    date_col_width = 3  # 每天宽度

    # 构建甘特图
    result = []

    # 顶部边框
    total_width = emp_col_width + len(dates) * date_col_width + 3
    result.append("┌" + "─" * (total_width - 2) + "┐")

    # 日期行
    date_header = "│" + " " * emp_col_width
    for date in dates:
        short_date = date[-2:]  # 只取日
        date_header += short_date
    date_header += " " * (total_width - len(date_header) - 1) + "│"
    result.append(date_header)

    # 日期分隔线
    sep_line = "├" + "─" * emp_col_width
    for _ in dates:
        sep_line += "─" * date_col_width
    sep_line += "─" * (total_width - len(sep_line) - 1) + "┤"
    result.append(sep_line)

    # 每个员工的排班行
    for emp_id in emp_ids:
        emp_name = emp_map.get(emp_id, None)
        if emp_name:
            name = emp_name.name[:emp_col_width]
        else:
            name = emp_id[:emp_col_width]

        name = name.ljust(emp_col_width)
        row = f"│{name}"

        emp_assignments = {a.date: a.shift_type for a in assignments if a.employee_id == emp_id}

        for date in dates:
            shift = emp_assignments.get(date, None)
            if shift is None:
                row += "  "
            elif shift == ShiftType.DAY:
                row += "□ "
            elif shift == ShiftType.NIGHT:
                row += "■ "
            elif shift == ShiftType.SECOND:
                row += "▣ "
            elif shift == ShiftType.OFF:
                row += "○ "
            else:
                row += "? "

        row = row.ljust(total_width - 1) + "│"
        result.append(row)

    # 底部边框
    result.append("└" + "─" * (total_width - 2) + "┘")

    # 图例
    result.append("")
    result.append("┌──────────────┐")
    result.append("│    图例      │")
    result.append("├──────────────┤")
    result.append("│ □ 白班       │")
    result.append("│ ■夜班       │")
    result.append("│ ▣ 副班       │")
    result.append("│ ○ 休息       │")
    result.append("└──────────────┘")

    return "\n".join(result)


def draw_shift_distribution(assignments: List, employees: List[Employee]) -> str:
    """
    绘制班次分布柱状图（ASCII）

    Args:
        assignments: 班次分配列表
        employees: 员工列表

    Returns:
        str: ASCII 柱状图字符串
    """
    from collections import defaultdict

    # 统计每人每种班次数量
    emp_shift_counts = defaultdict(lambda: defaultdict(int))
    for a in assignments:
        emp_shift_counts[a.employee_id][a.shift_type] += 1

    # 排序员工
    sorted_emps = sorted(emp_shift_counts.keys())

    # 图例和最大值
    shift_types = [ShiftType.DAY, ShiftType.NIGHT, ShiftType.SECOND, ShiftType.OFF]
    max_count = 0
    for emp_id in sorted_emps:
        for shift in shift_types:
            max_count = max(max_count, emp_shift_counts[emp_id][shift])

    # 最大高度
    chart_height = 10
    scale = max_count / chart_height if max_count > 0 else 1

    result = []
    result.append("┌─────────────────────────────────────────────────┐")
    result.append("│              班次分布统计图 │")
    result.append("└─────────────────────────────────────────────────┘")

    # 绘制图表（从上到下）
    for level in range(chart_height, 0, -1):
        threshold = level * scale
        line = "│"

        for emp_id in sorted_emps:
            emp_name = next((e.name for e in employees if e.id == emp_id), emp_id)
            short_name = emp_name[:2]

            # 检查每种班次是否达到当前高度
            day_count = emp_shift_counts[emp_id][ShiftType.DAY]
            night_count = emp_shift_counts[emp_id][ShiftType.NIGHT]
            second_count = emp_shift_counts[emp_id][ShiftType.SECOND]
            off_count = emp_shift_counts[emp_id][ShiftType.OFF]

            # 堆叠柱状图：夜班在底部，白班在中，副班在上，休息在侧
            if night_count >= threshold:
                line += "█ "
            elif day_count >= threshold:
                line += "□ "
            elif second_count >= threshold:
                line += "▣ "
            elif off_count >= threshold:
                line += "○ "
            else:
                line += "  "

        result.append(line)

    # X轴
    x_axis = "├"
    for _ in sorted_emps:
        x_axis += "──"
    x_axis += "┤"
    result.append(x_axis)

    # 员工名称
    name_line = "│"
    for emp_id in sorted_emps:
        emp_name = next((e.name for e in employees if e.id == emp_id), emp_id)
        short_name = emp_name[:2]
        name_line += short_name + " "
    result.append(name_line)

    return "\n".join(result)
