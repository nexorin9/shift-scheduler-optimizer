"""日志配置模块 - 科室轮班公平感优化器"""

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


# 默认日志级别
DEFAULT_LOG_LEVEL = logging.INFO
# 日志目录
DEFAULT_LOG_DIR = "logs"
# 日志文件名
DEFAULT_LOG_FILE = "solver.log"


class SolverLogger:
    """求解器专用日志记录器"""

    def __init__(self, name: str = "shift_scheduler", log_level: int = DEFAULT_LOG_LEVEL, log_file: Optional[str] = None):
        """
        初始化日志记录器

        Args:
            name: 日志记录器名称
            log_level: 日志级别（默认 INFO）
            log_file: 日志文件路径（如果为 None，则使用 logs/solver.log）
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(log_level)
        self.logger.handlers.clear()

        # 设置格式
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

        # 控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

        # 文件处理器
        if log_file is None:
            log_dir = Path(DEFAULT_LOG_DIR)
        else:
            log_dir = Path(log_file).parent

        # 确保日志目录存在
        log_dir.mkdir(parents=True, exist_ok=True)

        if log_file is None:
            log_path = log_dir / DEFAULT_LOG_FILE
        else:
            log_path = Path(log_file)

        file_handler = logging.FileHandler(log_path, encoding="utf-8", mode="a")
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

        self.log_file = str(log_path)

    def set_level(self, level: int):
        """设置日志级别"""
        self.logger.setLevel(level)
        for handler in self.logger.handlers:
            handler.setLevel(level)

    def debug(self, message: str):
        """记录调试信息"""
        self.logger.debug(message)

    def info(self, message: str):
        """记录普通信息"""
        self.logger.info(message)

    def warning(self, message: str):
        """记录警告信息"""
        self.logger.warning(message)

    def error(self, message: str):
        """记录错误信息"""
        self.logger.error(message)

    def critical(self, message: str):
        """记录严重错误信息"""
        self.logger.critical(message)

    # ========== 求解器专用日志方法 ==========

    def log_solver_start(self, n_employees: int, n_dates: int, n_shift_types: int):
        """记录求解开始"""
        self.info(f"求解开始：{n_employees} 名员工 × {n_dates} 天 × {n_shift_types} 种班次类型")

    def log_model_built(self, n_variables: int, n_constraints: int):
        """记录模型构建完成"""
        self.info(f"模型构建完成：{n_variables} 个变量，约 {n_constraints} 个约束")

    def log_constraint_added(self, constraint_name: str, details: str = ""):
        """记录添加的约束"""
        msg = f"添加约束：{constraint_name}"
        if details:
            msg += f" ({details})"
        self.debug(msg)

    def log_qualification_constraint(self, emp_id: str, shift_type: str, reason: str):
        """记录资质匹配约束"""
        self.debug(f"资质约束：员工 {emp_id} 无法分配班次 {shift_type} - {reason}")

    def log_unavailable_date_constraint(self, emp_id: str, date: str):
        """记录不可用日期约束"""
        self.debug(f"不可用日期：员工 {emp_id} 在 {date} 不可排班")

    def log_mutual_exclusion(self, emp1_id: str, emp2_id: str, date: str):
        """记录互斥约束"""
        self.debug(f"互斥约束：员工 {emp1_id} 与 {emp2_id} 在 {date} 不可同班")

    def log_consecutive_night_constraint(self, emp_id: str, date: str):
        """记录连续夜班约束"""
        self.debug(f"连续夜班约束：员工 {emp_id} 在 {date} 无法连值夜班")

    def log_max_shifts_constraint(self, emp_id: str, max_shifts: int):
        """记录最大班次约束"""
        self.debug(f"最大班次约束：员工 {emp_id} 最多 {max_shifts} 个班次")

    def log_solve_status(self, status: str, runtime: float, degraded_mode: bool = False):
        """记录求解状态"""
        if degraded_mode:
            self.warning(f"求解状态：{status}（降级模式），耗时 {runtime:.2f}s")
        else:
            self.info(f"求解状态：{status}，耗时 {runtime:.2f}s")

    def log_feasible_solution(self, n_assignments: int, degraded: bool = False):
        """记录找到可行解"""
        mode_str = "（降级模式）" if degraded else ""
        self.info(f"找到可行解{mode_str}：{n_assignments} 个班次分配")

    def log_no_solution(self):
        """记录无解"""
        self.error("求解失败：未找到可行解")

    def log_fallback_triggered(self, fallback_type: str):
        """记录触发回退机制"""
        self.warning(f"触发 {fallback_type} 回退")

    def log_objective_value(self, objective: float):
        """记录目标函数值"""
        self.debug(f"目标函数值：{objective}")

    def log_stats(self, num_booleans: int, num_branches: int, num_conflicts: int):
        """记录求解统计"""
        self.debug(
            f"求解统计 |布尔变量：{num_booleans:,} | 分支：{num_branches:,} | 冲突：{num_conflicts:,}"
        )

    def log_validation_result(self, passed: bool, n_violations: int):
        """记录验证结果"""
        if passed:
            self.info("验证通过：所有硬约束满足")
        else:
            self.warning(f"验证失败：{n_violations} 条硬约束违规")


# 全局日志记录器实例（延迟初始化）
_global_logger: Optional[SolverLogger] = None


def get_logger(
    verbose: bool = False,
    log_file: Optional[str] = None,
    log_level: Optional[int] = None
) -> SolverLogger:
    """
    获取全局日志记录器实例

    Args:
        verbose: 是否为 verbose 模式（启用 DEBUG 级别）
        log_file: 日志文件路径
        log_level: 日志级别（如果指定，优先于 verbose）

    Returns:
        SolverLogger: 日志记录器实例
    """
    global _global_logger

    if _global_logger is None:
        if log_level is None:
            log_level = logging.DEBUG if verbose else DEFAULT_LOG_LEVEL
        _global_logger = SolverLogger(log_level=log_level, log_file=log_file)

    return _global_logger


def reset_logger():
    """重置全局日志记录器（用于测试或配置更改）"""
    global _global_logger
    _global_logger = None


def setup_logger(
    verbose: bool = False,
    log_file: Optional[str] = None,
    log_level: Optional[int] = None
) -> SolverLogger:
    """
    设置并返回全局日志记录器

    Args:
        verbose: 是否为 verbose 模式
        log_file: 日志文件路径
        log_level: 日志级别

    Returns:
        SolverLogger: 日志记录器实例
    """
    global _global_logger

    if log_level is None:
        log_level = logging.DEBUG if verbose else DEFAULT_LOG_LEVEL

    _global_logger = SolverLogger(log_level=log_level, log_file=log_file)
    return _global_logger


def cleanup_old_logs(log_dir: str = DEFAULT_LOG_DIR, keep_days: int = 7):
    """
    清理旧的日志文件

    Args:
        log_dir: 日志目录
        keep_days: 保留最近几天的日志
    """
    log_path = Path(log_dir)
    if not log_path.exists():
        return

    now = datetime.now()
    for log_file in log_path.glob("*.log"):
        try:
            mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
            age_days = (now - mtime).days
            if age_days > keep_days:
                log_file.unlink()
        except OSError:
            pass