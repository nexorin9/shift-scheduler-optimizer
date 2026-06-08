"""CLI 入口 - 科室轮班公平感优化器命令行工具"""

import json
import sys
from datetime import datetime, timedelta
from typing import List, Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from .config import load_config
from .fairness import FairnessEvaluator, compare
from .hard_constraints import (
    ConsecutiveNightShiftConstraint,
    CrossDepartmentSupportConstraint,
    DailyMinStaffConstraint,
    HardConstraintSet,
    MaxShiftsConstraint,
    MutualExclusionConstraint,
    QualificationMatchConstraint,
)
from .logging_config import get_logger, setup_logger
from .models import (
    CrossDepartmentSupport,
    Department,
    Employee,
    FairnessScore,
    ScheduleResult,
    ShiftDefinition,
    ShiftType,
)
from .report import export_csv, generate_html_report, list_history, replay_history, save_history
from .sample_data import (
    generate_multi_period_config,
    generate_sample_config,
    generate_sample_employees,
    save_config_to_yaml,
)
from .soft_constraints import (
    NightShiftEvennessConstraint,
    PreferenceConstraint,
    RestAdequacyConstraint,
    ShiftEvennessConstraint,
    SoftConstraintSet,
)
from .solver import ScheduleSolver
from .validator import ValidationResult, validate_schedule

console = Console()


# ============================================================================
# 全局选项
# ============================================================================

verbose_option = click.option("--verbose", "-v", is_flag=True, help="输出详细调试信息")

output_format_option = click.option(
    "--output-format",
    "-f",
    type=click.Choice(["json", "yaml", "table"], case_sensitive=False),
    default="table",
    help="输出格式（默认：table）",
)


# ============================================================================
# 主命令组
# ============================================================================


@click.group(cls=click.Group, context_settings=dict(help_option_names=["-h", "--help"]))
def cli():
    """
    科室轮班公平感优化器 - 基于 Google OR-Tools CP-SAT 的医院科室值班排班优化工具

    支持功能：
    \b
    - solve: 求解最优排班方案
    - validate: 验证排班结果是否满足硬约束
    - fairness: 评估排班公平性
    - generate-sample: 生成示例配置文件
    - compare: 比较两个排班方案的公平性
    - import: 导入排班结果（JSON/CSV）并自动验证分析

    快速开始：
    \b
    1. 生成示例配置：shift-cli generate-sample -o config.yaml
    2. 求解排班方案：shift-cli solve -c config.yaml -o result.json
    3. 评估公平性：shift-cli fairness -i result.json

    使用 -h 或 --help 查看详细帮助信息
    """
    pass


# ============================================================================
# solve 子命令
# ============================================================================


@cli.command("solve", context_settings=dict(help_option_names=["-h", "--help"]))
@click.option(
    "--config",
    "-c",
    "config_path",
    required=True,
    type=click.Path(exists=True),
    help="配置文件路径（YAML格式），包含员工、班次、约束等配置",
)
@click.option(
    "--output-json",
    "-o",
    "output_json",
    type=click.Path(),
    help="输出排班结果到JSON文件，包含完整分配方案和统计信息",
)
@click.option(
    "--output-html", type=click.Path(), help="输出HTML格式排班报告，包含可视化表格和公平性评分"
)
@click.option("--output-csv", type=click.Path(), help="输出CSV格式排班表，便于Excel查看和二次编辑")
@click.option(
    "--period",
    "-p",
    "period_name",
    type=str,
    default=None,
    help="指定排班周期名称（用于多周期排班场景，从配置中选择周期）",
)
@click.option(
    "--cross-department/--no-cross-department",
    "cross_department_enabled",
    default=False,
    help="启用跨科室支援模式（允许员工支援其他科室，需配置 supporting_departments）",
)
@verbose_option
def solve_command(
    config_path: str,
    output_json: Optional[str],
    output_html: Optional[str],
    output_csv: Optional[str],
    period_name: Optional[str],
    cross_department_enabled: bool,
    verbose: bool,
):
    """
    求解最优排班方案

    读取配置文件，运行CP-SAT求解器，输出满足所有硬约束的最优排班方案，
    并计算公平性评分。支持多周期排班和跨科室支援。

    示例：
      shift-cli solve -c data/config.yaml
      shift-cli solve -c config.yaml -o result.json --output-html report.html
      shift-cli solve -c config.yaml --output-csv schedule.csv -v
      shift-cli solve -c config.yaml --cross-department
    """
    try:
        # 加载配置
        if verbose:
            console.print(f"[dim]加载配置文件: {config_path}[/dim]")

        config = load_config(config_path)

        if verbose:
            console.print(f"[dim]员工数量: {config.get_employee_count()}[/dim]")
            console.print(f"[dim]班次类型: {config.get_shift_type_count()}[/dim]")
            console.print(f"[dim]硬约束: {config.get_hard_constraint_count()}[/dim]")
            console.print(f"[dim]软约束: {config.get_soft_constraint_count()}[/dim]")
            if config.has_multi_period():
                console.print(f"[dim]多周期配置: {len(config.periods)} 个周期[/dim]")

        # 解析员工数据
        employees = _parse_employees(config.employees)

        # 解析班次定义
        shift_definitions = _parse_shift_definitions(config.shift_definitions)

        # 解析周期数据
        periods = _parse_periods(config.periods)

        # 构建硬约束集合
        hard_constraints = _build_hard_constraints(
            config.hard_constraints,
            shift_definitions,
            cross_dept_enabled=cross_department_enabled,
            cross_dept_rules=config.cross_department_support,
        )

        # 构建软约束集合
        soft_constraints = _build_soft_constraints(config.soft_constraints)

        # 生成日期列表
        dates = _generate_dates(config.period_start, config.period_end)

        if verbose:
            console.print(f"[dim]排班周期: {config.period_start} 至 {config.period_end}[/dim]")
            console.print(f"[dim]共 {len(dates)} 天[/dim]")

        # 显示周期信息（如果有多周期配置）
        if periods:
            if verbose:
                for period in periods:
                    console.print(
                        f"[dim]  周期「{period.name}」: {period.start_date} 至 {period.end_date}, 最少休息{period.min_rest_days}天[/dim]"
                    )
            else:
                console.print(f"[dim]多周期模式: {len(periods)} 个周期[/dim]")

        # 显示跨科室支援信息
        if cross_department_enabled:
            console.print(f"[dim]跨科室支援模式: 已启用[/dim]")
            if config.has_cross_department():
                console.print(f"[dim]跨科室支援规则数: {len(config.cross_department_support)}[/dim]")
            else:
                console.print(f"[dim]提示: 配置文件中未找到跨科室支援规则，将使用员工 supporting_departments 字段[/dim]")

        # 设置日志记录器
        logger = setup_logger(verbose=verbose)

        # 创建求解器（传入周期列表和日志记录器）
        solver = ScheduleSolver(
            employees=employees,
            shift_definitions=shift_definitions,
            hard_constraints=hard_constraints,
            soft_constraints=soft_constraints,
            dates=dates,
            periods=periods,
            logger=logger,
        )

        # 构建模型
        solver.build_model()

        # 求解（使用带回退的求解器）
        timeout = config.solver.timeout_seconds
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console
        ) as progress:
            task = progress.add_task(f"正在求解（超时 {timeout}s）...", total=None)
            schedule_result, is_degraded = solver.solve_with_fallback(timeout_seconds=timeout)
            assignments = schedule_result.assignments

        if assignments is None or not schedule_result.is_feasible:
            console.print(
                Panel(
                    "[red]求解失败：未找到可行解[/red]\n"
                    f"求解状态: {schedule_result.solver_stats.get('status', 'UNKNOWN')}",
                    title="求解结果",
                )
            )
            sys.exit(1)

        stats = schedule_result.solver_stats

        # 计算公平性评分
        fairness_evaluator = FairnessEvaluator()
        fairness_score = fairness_evaluator.evaluate(schedule_result, employees)
        schedule_result.fairness_score = fairness_score

        # 验证硬约束
        validation = validate_schedule(schedule_result, hard_constraints, employees)
        schedule_result.violations = validation.violations

        # 记录验证结果
        logger.log_validation_result(
            len(validation.violations) == 0,
            len(validation.violations)
        )

        # 输出结果
        if is_degraded:
            console.print(
                Panel(
                    f"[yellow]求解完成（降级模式）[/yellow]\n"
                    f"求解时间: {stats.get('runtime', 0):.2f}s\n"
                    f"求解状态: {stats.get('status', 'UNKNOWN')}\n"
                    f"[dim]提示：使用了次优解或贪心回退，可能不完全满足约束[/dim]",
                    title="求解结果",
                )
            )
        else:
            console.print(
                Panel(
                    f"[green]求解成功！[/green]\n"
                    f"求解时间: {stats.get('runtime', 0):.2f}s\n"
                    f"求解状态: {stats.get('status', 'UNKNOWN')}",
                    title="求解结果",
                )
            )

        # 输出公平性评分
        _display_fairness_score(fairness_score, fairness_evaluator)

        # 输出求解统计信息
        _display_solver_stats(schedule_result, validation)

        # 输出排班表
        _display_schedule_table(schedule_result, employees, dates)

        # 输出违规（如有）
        if validation.violations:
            console.print("\n[yellow]硬约束违规警告：[/yellow]")
            for v in validation.violations[:10]:  # 最多显示10条
                console.print(f" [red]✗[/red] {v}")
            if len(validation.violations) > 10:
                console.print(f"  ... 共 {len(validation.violations)} 条违规")

        # 保存JSON结果
        if output_json:
            with open(output_json, "w", encoding="utf-8") as f:
                json.dump(schedule_result.to_dict(), f, ensure_ascii=False, indent=2)
            console.print(f"\n[green]结果已保存到: {output_json}[/green]")

        # 保存CSV结果
        if output_csv:
            export_csv(schedule_result, employees, dates, output_csv)
            console.print(f"[green]CSV已导出到: {output_csv}[/green]")

        # 保存HTML结果
        if output_html:
            generate_html_report(schedule_result, fairness_score, employees, dates, output_html)
            console.print(f"[green]HTML报告已导出到: {output_html}[/green]")

        # 保存历史记录
        history_dir = "data/history"
        config_dict = {
            "employees": config.employees,
            "shift_definitions": [s.to_dict() for s in shift_definitions],
            "hard_constraints": config.hard_constraints,
            "soft_constraints": config.soft_constraints,
            "period_start": config.period_start,
            "period_end": config.period_end,
            "solver_timeout": config.solver.timeout_seconds,
        }
        history_path = save_history(schedule_result, config_dict, history_dir)
        if verbose:
            console.print(f"[dim]历史记录已保存: {history_path}[/dim]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


# ============================================================================
# validate 子命令
# ============================================================================


@cli.command("validate", context_settings=dict(help_option_names=["-h", "--help"]))
@click.option(
    "--input",
    "-i",
    "input_json",
    required=True,
    type=click.Path(exists=True),
    help="排班结果JSON文件路径（由solve命令生成）",
)
@click.option(
    "--config",
    "-c",
    "config_path",
    required=True,
    type=click.Path(exists=True),
    help="配置文件路径（用于获取约束定义和员工列表）",
)
@verbose_option
def validate_command(input_json: str, config_path: str, verbose: bool):
    """
    验证排班结果是否满足硬约束

    读取已有的排班结果和配置文件，验证是否满足所有硬约束。
    输出各约束的验证结果，高亮违规项。

    示例：
      shift-cli validate -i result.json -c config.yaml
      shift-cli validate -i result.json -c config.yaml -v
    """
    try:
        # 加载排班结果
        with open(input_json, encoding="utf-8") as f:
            result_data = json.load(f)

        schedule_result = ScheduleResult.from_dict(result_data)

        # 加载配置
        config = load_config(config_path)

        # 解析员工数据
        employees = _parse_employees(config.employees)

        # 解析班次定义
        shift_definitions = _parse_shift_definitions(config.shift_definitions)

        # 构建硬约束集合
        hard_constraints = _build_hard_constraints(config.hard_constraints, shift_definitions)

        if verbose:
            console.print(f"[dim]已加载 {len(schedule_result.assignments)} 条排班记录[/dim]")
            console.print(f"[dim]硬约束数量: {len(hard_constraints.constraints)}[/dim]")

        # 验证
        validation = validate_schedule(schedule_result, hard_constraints, employees)

        # 输出验证结果
        table = Table(title="约束验证结果")
        table.add_column("约束类型", style="cyan")
        table.add_column("验证结果", style="white")
        table.add_column("违规数量", style="yellow")

        if not hard_constraints.constraints:
            table.add_row("无硬约束", "[green]✓ 通过[/green]", "0")
        else:
            for constraint in hard_constraints.constraints:
                violations = validation.violations_by_type.get(constraint.name, [])
                if violations:
                    table.add_row(constraint.name, "[red]✗ 失败[/red]", f"{len(violations)}")
                else:
                    table.add_row(constraint.name, "[green]✓ 通过[/green]", "0")

        console.print(table)

        # 显示违规详情
        if validation.violations:
            console.print(f"\n[yellow]共 {validation.total_violations} 条违规：[/yellow]")
            for constraint_name, violations in validation.violations_by_type.items():
                console.print(f"\n[red]【{constraint_name}】[/red]")
                for v in violations[:5]:  # 每次显示最多5条
                    console.print(f"  • {v}")
                if len(violations) > 5:
                    console.print(f"  ... 还有 {len(violations) - 5} 条")
        else:
            console.print("\n[green]所有硬约束验证通过！[/green]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


# ============================================================================
# fairness 子命令
# ============================================================================


@cli.command("fairness", context_settings=dict(help_option_names=["-h", "--help"]))
@click.option(
    "--input",
    "-i",
    "input_json",
    required=True,
    type=click.Path(exists=True),
    help="排班结果JSON文件路径（由solve命令生成）",
)
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True),
    help="配置文件路径（用于获取员工列表，可选；如不提供则从结果中提取）",
)
@verbose_option
def fairness_command(input_json: str, config_path: Optional[str], verbose: bool):
    """
    评估排班公平性

    读取排班结果，计算并展示各维度公平性评分（班次均衡度、
    夜班平衡度、偏好满足率、休息充分度）和改进建议。

    示例：
      shift-cli fairness -i result.json
      shift-cli fairness -i result.json -c config.yaml
    """
    try:
        # 加载排班结果
        with open(input_json, encoding="utf-8") as f:
            result_data = json.load(f)

        schedule_result = ScheduleResult.from_dict(result_data)

        # 加载配置（如果提供）
        employees = None
        if config_path:
            config = load_config(config_path)
            employees = _parse_employees(config.employees)

        # 如果没有配置文件，从排班结果中提取员工信息
        if employees is None:
            from .validator import _extract_employees_from_assignments

            employees = _extract_employees_from_assignments(schedule_result.assignments)

        if verbose:
            console.print(f"[dim]已加载 {len(schedule_result.assignments)} 条排班记录[/dim]")
            console.print(f"[dim]员工数量: {len(employees)}[/dim]")

        # 计算公平性评分
        fairness_evaluator = FairnessEvaluator()
        fairness_score = fairness_evaluator.evaluate(schedule_result, employees)

        # 输出公平性评分
        _display_fairness_score(fairness_score, fairness_evaluator)

        # 生成改进建议
        suggestions = fairness_evaluator.get_improvement_suggestions(fairness_score)

        # 使用 Rich Panel 展示改进建议
        if suggestions:
            suggestions_text = "\n".join([f"  • {s}" for s in suggestions])
            suggestions_panel = Panel(
                suggestions_text,
                title="[bold yellow]改进建议[/bold yellow]",
                border_style="yellow",
                padding=(1, 1),
            )
            console.print(suggestions_panel)

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


# ============================================================================
# generate-sample 子命令
# ============================================================================


@cli.command("generate-sample", context_settings=dict(help_option_names=["-h", "--help"]))
@click.option(
    "--output",
    "-o",
    "output_path",
    required=True,
    type=click.Path(),
    help="输出配置文件路径（YAML格式）",
)
@click.option(
    "--employees",
    "-e",
    "num_employees",
    default=20,
    type=int,
    help="生成的员工数量（默认：20，建议10-50）",
)
@click.option(
    "--days", "-d", "num_days", default=14, type=int, help="排班天数（默认：14，建议7-31）"
)
@click.option(
    "--multi-period",
    "-m",
    "num_periods",
    default=0,
    type=int,
    help="生成多周期配置（指定周期数量，如2表示双周期排班，默认0表示单周期）",
)
@verbose_option
def generate_sample_command(
    output_path: str, num_employees: int, num_days: int, num_periods: int, verbose: bool
):
    """
    生成示例配置文件

    生成包含模拟员工和约束的示例配置文件，方便快速上手。
    支持单周期和多周期排班配置。

    示例：
      shift-cli generate-sample -o data/my_config.yaml
      shift-cli generate-sample -o config.yaml -e 30 -d 28
      shift-cli generate-sample -o config.yaml -m 2 -d 14
    """
    try:
        if verbose:
            console.print(f"[dim]生成配置：员工={num_employees}, 天数={num_days}[/dim]")

        # 生成配置（根据是否多周期选择不同生成函数）
        if num_periods > 0:
            config = generate_multi_period_config(
                num_periods=num_periods, days_per_period=num_days // max(num_periods, 1)
            )
            if verbose:
                console.print(
                    f"[dim]多周期模式: {num_periods} 个周期，每周期 {num_days // max(num_periods, 1)} 天[/dim]"
                )
        else:
            config = generate_sample_config()
            # 修改天数
            if num_days != 14:
                from datetime import date

                start_date = date.today()
                dates = [
                    (start_date + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(num_days)
                ]
                config["period_start"] = dates[0]
                config["period_end"] = dates[-1]

        # 修改员工数量
        if num_employees != 20:
            employees = generate_sample_employees(num_employees)
            config["employees"] = [e.to_dict() for e in employees]

        # 保存
        save_config_to_yaml(config, output_path)

        console.print(
            Panel(
                f"[green]示例配置已生成！[/green]\n\n"
                f"文件路径: {output_path}\n"
                f"员工数量: {len(config['employees'])}\n"
                f"排班天数: {num_days}\n\n"
                f"使用示例：\n"
                f"  shift-cli solve -c {output_path}",
                title="生成完成",
            )
        )

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


# ============================================================================
# compare 子命令
# ============================================================================


@cli.command("compare", context_settings=dict(help_option_names=["-h", "--help"]))
@click.option(
    "--input-a",
    "-a",
    "input_json_a",
    required=True,
    type=click.Path(exists=True),
    help="排班结果A的JSON文件路径（由solve命令生成）",
)
@click.option(
    "--input-b",
    "-b",
    "input_json_b",
    required=True,
    type=click.Path(exists=True),
    help="排班结果B的JSON文件路径（由solve命令生成）",
)
@click.option("--name-a", default="方案A", help="方案A名称（用于显示对比标题）")
@click.option("--name-b", default="方案B", help="方案B名称（用于显示对比标题）")
@click.option("--output", "-o", "output_json", type=click.Path(), help="输出比较结果到JSON文件")
@verbose_option
def compare_command(
    input_json_a: str,
    input_json_b: str,
    name_a: str,
    name_b: str,
    output_json: Optional[str],
    verbose: bool,
):
    """
    比较两个排班方案的公平性

    读取两个排班结果JSON文件，比较各维度公平性评分变化，
    输出改进/退步对比。支持对比不同求解参数或约束配置的效果。

    示例：
      shift-cli compare -a result1.json -b result2.json
      shift-cli compare -a result1.json -b result2.json --name-a "保守配置" --name-b "激进配置"
      shift-cli compare -a a.json -b b.json -o comparison.json -v
    """
    try:
        # 加载排班结果A
        with open(input_json_a, encoding="utf-8") as f:
            result_data_a = json.load(f)
        schedule_a = ScheduleResult.from_dict(result_data_a)

        # 加载排班结果B
        with open(input_json_b, encoding="utf-8") as f:
            result_data_b = json.load(f)
        schedule_b = ScheduleResult.from_dict(result_data_b)

        if verbose:
            console.print(f"[dim]方案A: {name_a} - {len(schedule_a.assignments)} 条记录[/dim]")
            console.print(f"[dim]方案B: {name_b} - {len(schedule_b.assignments)} 条记录[/dim]")

        # 执行比较
        comparison_result = compare(schedule_a, schedule_b, name_a, name_b)

        # 显示比较结果
        _display_comparison_result(comparison_result)

        # 保存JSON结果
        if output_json:
            with open(output_json, "w", encoding="utf-8") as f:
                json.dump(comparison_result.to_dict(), f, ensure_ascii=False, indent=2)
            console.print(f"\n[green]比较结果已保存到: {output_json}[/green]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


# ============================================================================
# import 子命令
# ============================================================================


@cli.command("import", context_settings=dict(help_option_names=["-h", "--help"]))
@click.option(
    "--input",
    "-i",
    "input_path",
    required=True,
    type=click.Path(exists=True),
    help="排班结果文件路径（支持 JSON 或 CSV 格式）",
)
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True),
    help="配置文件路径（用于获取员工完整信息和约束，可选）",
)
@click.option(
    "--validate/--no-validate",
    default=True,
    help="导入后自动运行验证（默认：True）",
)
@click.option(
    "--fairness/--no-fairness",
    default=True,
    help="导入后自动评估公平性（默认：True）",
)
@click.option("--output-json", "-o", "output_json", type=click.Path(), help="导出为JSON文件")
@verbose_option
def import_command(
    input_path: str,
    config_path: Optional[str],
    validate: bool,
    fairness: bool,
    output_json: Optional[str],
    verbose: bool,
):
    """
    导入排班结果并进行验证和分析

    支持导入 JSON格式（由 solve 命令生成）或 CSV 格式（由 export CSV 生成），
    自动运行完整验证流程和公平性评估。

    示例：
      shift-cli import -i result.json
      shift-cli import -i schedule.csv -c config.yaml
      shift-cli import -i result.json --no-validate
      shift-cli import -i result.json -o imported_result.json
    """
    try:
        # 判断文件类型
        if input_path.lower().endswith(".csv"):
            from .report import import_schedule_from_csv

            if verbose:
                console.print(f"[dim]从 CSV 导入: {input_path}[/dim]")

            schedule_result, csv_employees, dates = import_schedule_from_csv(input_path)
            employees = csv_employees

            if verbose:
                console.print(f"[dim]已导入 {len(schedule_result.assignments)} 条排班记录[/dim]")
                console.print(f"[dim]员工数量: {len(employees)}[/dim]")
                console.print(f"[dim]排班天数: {len(dates)}[/dim]")
        else:
            # JSON 格式
            if verbose:
                console.print(f"[dim]从 JSON 导入: {input_path}[/dim]")

            with open(input_path, encoding="utf-8") as f:
                result_data = json.load(f)

            schedule_result = ScheduleResult.from_dict(result_data)

            # 如果提供了配置文件，加载员工信息
            if config_path:
                config = load_config(config_path)
                employees = _parse_employees(config.employees)
            else:
                # 从排班结果中提取员工信息
                from .validator import _extract_employees_from_assignments

                employees = _extract_employees_from_assignments(schedule_result.assignments)

            # 生成日期列表
            dates = sorted(set(a.date for a in schedule_result.assignments))

            if verbose:
                console.print(f"[dim]已导入 {len(schedule_result.assignments)} 条排班记录[/dim]")

        # 显示导入摘要
        console.print(
            Panel(
                f"[green]导入成功！[/green]\n\n"
                f"排班记录: {len(schedule_result.assignments)} 条\n"
                f"员工数量: {len(employees)} 人\n"
                f"排班天数: {len(dates)} 天\n"
                f"日期范围: {dates[0] if dates else 'N/A'} 至 {dates[-1] if dates else 'N/A'}",
                title="导入摘要",
            )
        )

        # 自动验证
        if validate:
            if config_path:
                config = load_config(config_path)
                shift_definitions = _parse_shift_definitions(config.shift_definitions)
                hard_constraints = _build_hard_constraints(config.hard_constraints, shift_definitions)

                if verbose:
                    console.print(f"[dim]运行硬约束验证...[/dim]")

                validation = validate_schedule(schedule_result, hard_constraints, employees)

                console.print("\n[bold cyan]约束验证结果：[/bold cyan]")
                table = Table(title="约束验证结果")
                table.add_column("约束类型", style="cyan")
                table.add_column("验证结果", style="white")
                table.add_column("违规数量", style="yellow")

                if not hard_constraints.constraints:
                    table.add_row("无硬约束", "[green]✓ 通过[/green]", "0")
                else:
                    for constraint in hard_constraints.constraints:
                        violations = validation.violations_by_type.get(constraint.name, [])
                        if violations:
                            table.add_row(constraint.name, "[red]✗ 失败[/red]", f"{len(violations)}")
                        else:
                            table.add_row(constraint.name, "[green]✓ 通过[/green]", "0")

                console.print(table)

                if validation.violations:
                    console.print(f"\n[yellow]共 {validation.total_violations} 条违规：[/yellow]")
                    for constraint_name, violations in validation.violations_by_type.items():
                        console.print(f"\n[red]【{constraint_name}】[/red]")
                        for v in violations[:5]:
                            console.print(f"  • {v}")
                        if len(violations) > 5:
                            console.print(f"  ... 还有 {len(violations) - 5} 条")
                else:
                    console.print("\n[green]所有硬约束验证通过！[/green]")
            else:
                console.print("\n[dim]提示：提供配置文件可进行完整硬约束验证[/dim]")
                console.print("[dim]示例：shift-cli import -i result.json -c config.yaml[/dim]")

        # 自动公平性评估
        if fairness:
            if verbose:
                console.print(f"[dim]计算公平性评分...[/dim]")

            fairness_evaluator = FairnessEvaluator()
            fairness_score = fairness_evaluator.evaluate(schedule_result, employees)
            schedule_result.fairness_score = fairness_score

            _display_fairness_score(fairness_score, fairness_evaluator)

            suggestions = fairness_evaluator.get_improvement_suggestions(fairness_score)
            if suggestions:
                suggestions_text = "\n".join([f"  • {s}" for s in suggestions])
                suggestions_panel = Panel(
                    suggestions_text,
                    title="[bold yellow]改进建议[/bold yellow]",
                    border_style="yellow",
                    padding=(1, 1),
                )
                console.print(suggestions_panel)

        # 导出为 JSON
        if output_json:
            with open(output_json, "w", encoding="utf-8") as f:
                json.dump(schedule_result.to_dict(), f, ensure_ascii=False, indent=2)
            console.print(f"\n[green]结果已导出到: {output_json}[/green]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


# ============================================================================
# list-history 子命令
# ============================================================================


@cli.command("list-history", context_settings=dict(help_option_names=["-h", "--help"]))
@click.option(
    "--output-dir",
    "-d",
    "output_dir",
    default="data/history",
    type=click.Path(),
    help="历史记录目录路径（默认：data/history）",
)
def list_history_command(output_dir: str):
    """
    列出所有历史求解记录

    显示历史记录的时间戳、文件路径，方便查看历史求解结果。

    示例：
      shift-cli list-history
      shift-cli list-history -d data/history
    """
    try:
        history_records = list_history(output_dir)

        if not history_records:
            console.print(
                Panel(
                    "[yellow]暂无历史记录[/yellow]\n\n"
                    "提示：运行 solve 命令后会自动保存历史记录",
                    title="历史记录",
                )
            )
            return

        # 创建历史记录表格
        table = Table(title=f"历史记录（共 {len(history_records)} 条）", show_header=True, header_style="bold cyan")
        table.add_column("序号", style="cyan", width=5, no_wrap=True)
        table.add_column("时间戳", style="white", width=20)
        table.add_column("文件路径", style="dim")

        for idx, record in enumerate(history_records, 1):
            # 格式化时间戳为可读格式
            timestamp = record["timestamp"]
            formatted_time = f"{timestamp[:4]}-{timestamp[4:6]}-{timestamp[6:8]} {timestamp[9:11]}:{timestamp[11:13]}:{timestamp[13:15]}"
            table.add_row(str(idx), formatted_time, record["filepath"])

        console.print(table)
        console.print("\n[dim]提示：使用 shift-cli replay-history <timestamp> 查看详情[/dim]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        import traceback

        traceback.print_exc()
        sys.exit(1)


# ============================================================================
# replay-history 子命令
# ============================================================================


@cli.command("replay-history", context_settings=dict(help_option_names=["-h", "--help"]))
@click.argument("timestamp", required=False)
@click.option(
    "--output-dir",
    "-d",
    "output_dir",
    default="data/history",
    type=click.Path(),
    help="历史记录目录路径（默认：data/history）",
)
@click.option(
    "--full",
    "-f",
    "show_full",
    is_flag=True,
    help="显示完整的排班表（默认只显示摘要）",
)
def replay_history_command(timestamp: Optional[str], output_dir: str, show_full: bool):
    """
    回放历史求解记录的详细信息

    根据时间戳查看历史求解的配置、结果和统计信息。
    如果不提供时间戳，则显示最近一条记录。

    示例：
      shift-cli replay-history
      shift-cli replay-history 20260608_143025
      shift-cli replay-history 20260608_143025 -d data/history --full
    """
    try:
        # 获取历史记录列表
        history_records = list_history(output_dir)

        if not history_records:
            console.print(
                Panel(
                    "[yellow]暂无历史记录[/yellow]\n\n"
                    "提示：运行 solve 命令后会自动保存历史记录",
                    title="历史回放",
                )
            )
            return

        # 确定要查看的记录
        if timestamp:
            # 根据时间戳查找记录
            target_record = None
            for record in history_records:
                if record["timestamp"] == timestamp:
                    target_record = record
                    break

            if target_record is None:
                console.print(f"[red]错误：找不到时间戳为 {timestamp} 的历史记录[/red]")
                console.print("[dim]提示：使用 shift-cli list-history 查看可用记录[/dim]")
                sys.exit(1)
        else:
            # 默认查看最新记录
            target_record = history_records[0]

        # 读取历史数据
        history_data = replay_history(target_record["filepath"])

        # 显示时间戳
        ts = history_data.get("timestamp", "")
        formatted_time = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]} {ts[9:11]}:{ts[11:13]}:{ts[13:15]}" if ts else "N/A"

        console.print(
            Panel(
                f"[bold cyan]求解时间: {formatted_time}[/bold cyan]\n"
                f"[dim]文件: {target_record['filepath']}[/dim]",
                title="历史回放",
                border_style="cyan",
            )
        )

        # 显示配置摘要
        config = history_data.get("config", {})
        employees = config.get("employees", [])
        period_start = config.get("period_start", "N/A")
        period_end = config.get("period_end", "N/A")

        config_summary = (
            f"[cyan]员工数量:[/cyan] {len(employees)}\n"
            f"[cyan]排班周期:[/cyan] {period_start} 至 {period_end}\n"
            f"[cyan]硬约束数:[/cyan] {len(config.get('hard_constraints', []))}\n"
            f"[cyan]软约束数:[/cyan] {len(config.get('soft_constraints', []))}\n"
            f"[cyan]求解超时:[/cyan] {config.get('solver_timeout', 'N/A')} 秒"
        )
        console.print(Panel(config_summary, title="[bold]配置摘要[/bold]", border_style="cyan", padding=(1, 1)))

        # 显示排班结果摘要
        schedule_result_data = history_data.get("schedule_result", {})
        assignments = schedule_result_data.get("assignments", [])
        fairness_score = schedule_result_data.get("fairness_score", {})

        result_summary = (
            f"[cyan]分配记录:[/cyan] {len(assignments)} 条\n"
            f"[cyan]可行解:[/cyan] {'是' if schedule_result_data.get('is_feasible', False) else '否'}\n"
            f"[cyan]降级模式:[/cyan] {'是' if schedule_result_data.get('degraded_mode', False) else '否'}"
        )
        console.print(Panel(result_summary, title="[bold]求解结果摘要[/bold]", border_style="cyan", padding=(1, 1)))

        # 显示公平性评分
        if fairness_score:
            fs = FairnessScore(
                shift_evenness=fairness_score.get("shift_evenness", 0.0),
                night_shift_balance=fairness_score.get("night_shift_balance", 0.0),
                preference_satisfaction=fairness_score.get("preference_satisfaction", 0.0),
                rest_adequacy=fairness_score.get("rest_adequacy", 0.0),
                overall=fairness_score.get("overall", 0.0),
            )
            _display_fairness_score(fs)

        # 显示完整排班表（如果指定了 --full）
        if show_full:
            schedule_result = ScheduleResult.from_dict(schedule_result_data)
            # 提取员工信息
            emp_map = {}
            for emp_data in employees:
                emp_map[emp_data["id"]] = Employee.from_dict(emp_data)
            emp_list = list(emp_map.values())

            # 生成日期列表
            if assignments:
                dates = sorted(set(a["date"] for a in assignments))
                _display_schedule_table(schedule_result, emp_list, dates)

        # 显示违规信息
        violations = schedule_result_data.get("violations", [])
        if violations:
            console.print(f"\n[yellow]硬约束违规 ({len(violations)} 条)：[/yellow]")
            for v in violations[:10]:
                console.print(f" [red]✗[/red] {v}")
            if len(violations) > 10:
                console.print(f"  ... 共 {len(violations)} 条违规")
        else:
            console.print("\n[green]所有硬约束验证通过！[/green]")

    except Exception as e:
        console.print(f"[red]错误: {e}[/red]")
        if verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


# ============================================================================
# 辅助函数
# ============================================================================


def _parse_employees(employees_data: List[dict]) -> List[Employee]:
    """解析员工数据"""
    return [Employee.from_dict(e) for e in employees_data]


def _parse_shift_definitions(shifts_data: List[dict]) -> List[ShiftDefinition]:
    """解析班次定义数据"""
    return [ShiftDefinition.from_dict(s) for s in shifts_data]


def _parse_periods(periods_data: List[dict]) -> List:
    """解析周期数据"""
    if not periods_data:
        return []
    from .models import SchedulingPeriod

    return [SchedulingPeriod.from_dict(p) for p in periods_data]


def _build_hard_constraints(
    constraints_data: List[dict],
    shift_definitions: List[ShiftDefinition],
    cross_dept_enabled: bool = False,
    cross_dept_rules: List[dict] = None,
) -> HardConstraintSet:
    """构建硬约束集合

    Args:
        constraints_data: 约束配置数据列表
        shift_definitions: 班次定义列表
        cross_dept_enabled: 是否启用跨科室支援
        cross_dept_rules: 跨科室支援规则列表
    """
    constraints = []

    for constraint_data in constraints_data:
        constraint_type = constraint_data.get("type", "")

        if constraint_type == "qualification_match":
            constraints.append(QualificationMatchConstraint(shift_definitions))
        elif constraint_type == "mutual_exclusion":
            pairs = constraint_data.get("employee_pairs", [])
            constraints.append(MutualExclusionConstraint(pairs))
        elif constraint_type == "consecutive_night_limit":
            max_consecutive = constraint_data.get("max_consecutive_nights", 1)
            constraints.append(ConsecutiveNightShiftConstraint(max_consecutive))
        elif constraint_type == "max_shifts_per_period":
            max_shifts = constraint_data.get("max_shifts", None)
            constraints.append(MaxShiftsConstraint(max_shifts))
        elif constraint_type == "daily_min_staff":
            min_per_dept = constraint_data.get("min_per_department", 1)
            constraints.append(DailyMinStaffConstraint(min_per_dept, cross_dept_enabled))

    # 如果启用了跨科室支援，添加跨科室支援约束
    if cross_dept_enabled and cross_dept_rules:
        cross_dept_objs = [_parse_cross_dept_rule(r) for r in cross_dept_rules]
        constraints.append(CrossDepartmentSupportConstraint(cross_dept_objs))

    return HardConstraintSet(constraints)


def _parse_cross_dept_rule(rule_data: dict) -> CrossDepartmentSupport:
    """解析跨科室支援规则"""
    shift_types = []
    if "shift_types" in rule_data:
        for s in rule_data["shift_types"]:
            try:
                shift_types.append(ShiftType(s))
            except ValueError:
                pass

    return CrossDepartmentSupport(
        from_department=rule_data.get("from_department", ""),
        to_department=rule_data.get("to_department", ""),
        max_supporting_staff=rule_data.get("max_supporting_staff", 2),
        shift_types=shift_types if shift_types else [ShiftType.DAY, ShiftType.NIGHT, ShiftType.SECOND],
        priority=rule_data.get("priority", 0),
    )


def _build_soft_constraints(constraints_data: List[dict]) -> SoftConstraintSet:
    """构建软约束集合"""
    constraints = []

    for constraint_data in constraints_data:
        constraint_type = constraint_data.get("type", "")
        weight = constraint_data.get("weight", 1.0)

        if constraint_type == "preference":
            constraints.append(PreferenceConstraint(penalty_per_violation=weight))
        elif constraint_type == "evenness" or constraint_type == "fairness":
            constraints.append(ShiftEvennessConstraint(penalty_per_unit=weight))
        elif constraint_type == "night_evenness":
            constraints.append(NightShiftEvennessConstraint(penalty_per_unit=weight))
        elif constraint_type == "rest_adequacy":
            min_hours = constraint_data.get("min_rest_hours", 12)
            constraints.append(
                RestAdequacyConstraint(min_rest_hours=min_hours, penalty_per_violation=weight)
            )

    return SoftConstraintSet(constraints)


def _generate_dates(start_date: str, end_date: str) -> List[str]:
    """生成日期列表"""
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")

    dates = []
    current = start
    while current <= end:
        dates.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)

    return dates


def _display_fairness_score(score: FairnessScore, evaluator: Optional[FairnessEvaluator] = None):
    """
    显示公平性评分（增强版：使用 Rich Panel 展示详细解释）

    Args:
        score: 公平性评分
        evaluator: FairnessEvaluator 实例（用于生成解释），如果为 None 则只显示表格
    """
    # 创建评分表格
    table = Table(title="公平性评分", show_header=True, header_style="bold cyan")
    table.add_column("维度", style="cyan", width=20)
    table.add_column("评分", style="white", width=10)
    table.add_column("进度条", style="dim", width=12)
    table.add_column("说明", style="dim", width=35)

    dimensions = [
        ("班次均衡度", score.shift_evenness, "班次数量差异"),
        ("夜班平衡度", score.night_shift_balance, "夜班数量差异"),
        ("偏好满足率", score.preference_satisfaction, "员工偏好满足情况"),
        ("休息充分度", score.rest_adequacy, "相邻班次间隔"),
        ("综合评分", score.overall, "加权平均"),
    ]

    for name, value, desc in dimensions:
        if value >= 9:
            bar = "[green]" + "█" * int(value) + "░" * (10 - int(value)) + "[/green]"
            color = "green"
        elif value >= 7:
            bar = "[yellow]" + "█" * int(value) + "░" * (10 - int(value)) + "[/yellow]"
            color = "yellow"
        else:
            bar = "[red]" + "█" * int(value) + "░" * (10 - int(value)) + "[/red]"
            color = "red"

        # 获取评级
        if value >= 9:
            rating = "A+"
        elif value >= 8:
            rating = "A"
        elif value >= 7:
            rating = "B+"
        elif value >= 6:
            rating = "B"
        elif value >= 5:
            rating = "C"
        else:
            rating = "D"

        table.add_row(name, f"{value:.1f}", bar, f"[{color}]{rating}[/{color}]")

    console.print(table)

    # 如果提供了 evaluator，则显示详细解释（使用 Rich Panel）
    if evaluator is not None:
        explanations = evaluator.explain_score(score)

        # 创建维度详情 Panel
        detail_lines = []
        for dim_key, explanation in explanations.items():
            if dim_key == "overall":
                continue
            # 获取对应分数
            if dim_key == "shift_evenness":
                val = score.shift_evenness
            elif dim_key == "night_shift_balance":
                val = score.night_shift_balance
            elif dim_key == "preference_satisfaction":
                val = score.preference_satisfaction
            elif dim_key == "rest_adequacy":
                val = score.rest_adequacy
            else:
                continue

            # 获取评级
            if val >= 9:
                rating = "A+"
            elif val >= 8:
                rating = "A"
            elif val >= 7:
                rating = "B+"
            elif val >= 6:
                rating = "B"
            elif val >= 5:
                rating = "C"
            else:
                rating = "D"

            dim_name = {
                "shift_evenness": "班次均衡度",
                "night_shift_balance": "夜班平衡度",
                "preference_satisfaction": "偏好满足率",
                "rest_adequacy": "休息充分度",
            }.get(dim_key, dim_key)

            detail_lines.append(f"[cyan]{dim_name}:[/cyan] {explanation} ([bold]{rating}[/bold])")

        if detail_lines:
            detail_panel = Panel(
                "\n".join(detail_lines),
                title="[bold]各维度详细解释[/bold]",
                border_style="cyan",
                padding=(1, 1),
            )
            console.print(detail_panel)

        # 显示综合评分解读
        overall_explanation = explanations.get("overall", "")
        if overall_explanation:
            if score.overall >= 9:
                overall_style = "green"
            elif score.overall >= 7:
                overall_style = "yellow"
            else:
                overall_style = "red"

            overall_panel = Panel(
                f"[{overall_style}]{overall_explanation}[/{overall_style}]\n\n"
                f"[dim]综合评分 = (班次均衡度×{evaluator.weights['shift_evenness']} + "
                f"夜班平衡度×{evaluator.weights['night_shift_balance']} + "
                f"偏好满足率×{evaluator.weights['preference_satisfaction']} + "
                f"休息充分度×{evaluator.weights['rest_adequacy']}) / "
                f"{sum(evaluator.weights.values())}[/dim]",
                title="[bold]综合评分解读[/bold]",
                border_style=overall_style,
                padding=(1, 1),
            )
            console.print(overall_panel)


def _display_schedule_table(
    schedule_result: ScheduleResult, employees: List[Employee], dates: List[str]
):
    """显示排班表"""
    # 按科室分组
    from collections import defaultdict

    dept_employees = defaultdict(list)
    for emp in employees:
        dept_employees[emp.department].append(emp)

    for dept, dept_emps in sorted(dept_employees.items()):
        console.print(f"\n[bold cyan]科室：{dept}[/bold cyan]（{len(dept_emps)}人）")

        # 创建表格：行=员工，列=日期
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("员工", style="cyan", width=8, no_wrap=True)

        # 添加日期列
        for date in dates[:7]:  # 最多显示7天
            short_date = date[5:]  # MM-DD
            table.add_column(short_date, justify="center")

        if len(dates) > 7:
            table.add_column("...", justify="center")

        # 添加数据行
        for emp in dept_emps:
            row = [f"{emp.name}\n({emp.id})"]

            for date in dates[:7]:
                # 查找该员工在该日期的班次
                shift = _get_shift(schedule_result, emp.id, date)
                if shift == ShiftType.DAY:
                    cell = "[yellow]白[/yellow]"
                elif shift == ShiftType.NIGHT:
                    cell = "[red]夜[/red]"  # 夜班红色高亮
                elif shift == ShiftType.SECOND:
                    cell = "[green]副[/green]"
                elif shift == ShiftType.OFF:
                    cell = "[dim]休[/dim]"  # 休息日灰色
                else:
                    cell = "-"
                row.append(cell)

            if len(dates) > 7:
                row.append("...")

            table.add_row(*row)

        console.print(table)


def _get_shift(schedule_result: ScheduleResult, employee_id: str, date: str) -> ShiftType:
    """获取指定员工在指定日期的班次"""
    for assignment in schedule_result.assignments:
        if assignment.employee_id == employee_id and assignment.date == date:
            return assignment.shift_type
    return ShiftType.OFF


def _display_solver_stats(schedule_result: ScheduleResult, validation: ValidationResult):
    """显示求解统计信息"""
    stats = schedule_result.solver_stats
    runtime = stats.get("runtime", 0)
    status = stats.get("status", "UNKNOWN")
    objective_value = stats.get("objective_value", None)
    conflicts = stats.get("num_conflicts", None)
    branches = stats.get("num_branches", None)

    # 构建统计信息表格
    stats_table = Table(title="求解统计", show_header=False, box=None, pad_edge=False)
    stats_table.add_column("指标", style="cyan", width=20)
    stats_table.add_column("值", style="white", width=30)

    stats_table.add_row("求解时间", f"{runtime:.3f} 秒")
    stats_table.add_row("求解状态", _format_solver_status(status))

    if objective_value is not None:
        stats_table.add_row("目标函数值", f"{objective_value:.2f}")

    if conflicts is not None:
        stats_table.add_row("冲突数量", str(conflicts))

    if branches is not None:
        stats_table.add_row("分支数量", str(branches))

    # 解的质量评估
    if schedule_result.degraded_mode:
        stats_table.add_row("解的质量", "[yellow]降级模式（次优解）[/yellow]")
    else:
        stats_table.add_row("解的质量", "[green]最优解[/green]")

    # 约束满足情况
    if validation.violations:
        stats_table.add_row("硬约束验证", f"[red]✗ {len(validation.violations)} 条违规[/red]")
    else:
        stats_table.add_row("硬约束验证", "[green]✓ 全部通过[/green]")

    console.print(stats_table)


def _format_solver_status(status: str) -> str:
    """格式化求解状态"""
    status_map = {
        "OPTIMAL": "[green]最优解[/green]",
        "FEASIBLE": "[yellow]可行解（次优）[/yellow]",
        "INFEASIBLE": "[red]无解（不可行）[/red]",
        "UNKNOWN": "[dim]未知[/dim]",
        "Model_Already_Fixed": "[dim]模型已固定[/dim]",
    }
    return status_map.get(status, f"[dim]{status}[/dim]")


def _display_comparison_result(comparison_result):
    """显示排班比较结果"""

    # 标题
    console.print(
        Panel(
            f"[bold]排班方案对比[/bold]\n"
            f"[cyan]{comparison_result.schedule_a_name}[/cyan] vs [yellow]{comparison_result.schedule_b_name}[/yellow]",
            title="比较结果",
            border_style="cyan",
        )
    )

    # 创建比较表格
    table = Table(title="各维度公平性评分对比", show_header=True, header_style="bold cyan")
    table.add_column("维度", style="cyan", width=15)
    table.add_column(comparison_result.schedule_a_name, style="white", width=10)
    table.add_column(comparison_result.schedule_b_name, style="white", width=10)
    table.add_column("变化", style="white", width=10)
    table.add_column("变化率", style="white", width=12)
    table.add_column("状态", style="white", width=12)

    # 获取比较维度（排除综合评分，最后单独显示）
    for comp in comparison_result.comparisons:
        if comp.dimension == "综合评分":
            continue

        change_str = f"{comp.change:+.2f}"
        change_pct_str = f"{comp.change_percent:+.1f}%"

        if comp.improved:
            status = "[green]↑ 改进[/green]"
            change_color = "green"
        elif comp.change < 0:
            status = "[red]↓ 退步[/red]"
            change_color = "red"
        else:
            status = "[dim]= 不变[/dim]"
            change_color = "dim"

        # 根据变化值设置颜色
        if comp.change > 0:
            change_str = f"[green]{change_str}[/green]"
            change_pct_str = f"[green]{change_pct_str}[/green]"
        elif comp.change < 0:
            change_str = f"[red]{change_str}[/red]"
            change_pct_str = f"[red]{change_pct_str}[/red]"

        table.add_row(
            comp.dimension,
            f"{comp.score_a:.2f}",
            f"{comp.score_b:.2f}",
            change_str,
            change_pct_str,
            status,
        )

    console.print(table)

    # 显示综合评分对比
    overall_a = comparison_result.score_a.overall
    overall_b = comparison_result.score_b.overall
    overall_change = overall_b - overall_a

    if overall_change > 0:
        overall_status = "[green]↑ 改进[/green]"
        overall_color = "green"
    elif overall_change < 0:
        overall_status = "[red]↓ 退步[/red]"
        overall_color = "red"
    else:
        overall_status = "[dim]= 不变[/dim]"
        overall_color = "dim"

    overall_change_str = f"{overall_change:+.2f}"

    console.print(
        Panel(
            f"[bold]综合评分对比[/bold]\n\n"
            f"{comparison_result.schedule_a_name}: [cyan]{overall_a:.2f}[/cyan]\n"
            f"{comparison_result.schedule_b_name}: [yellow]{overall_b:.2f}[/yellow]\n\n"
            f"变化: [{overall_color}]{overall_change_str}[/{overall_color}] {overall_status}\n\n"
            f"[dim]结论: 方案B的公平性{'优于' if overall_change > 0 else '劣于' if overall_change < 0 else '等于'}方案A[/dim]",
            title="综合评分",
            border_style="cyan",
        )
    )


# ============================================================================
# 入口点
# ============================================================================


def main():
    """CLI 入口函数"""
    cli()


if __name__ == "__main__":
    main()
