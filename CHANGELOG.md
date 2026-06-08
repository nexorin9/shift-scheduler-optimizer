# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-06-08

### Added

- **约束求解引擎**
  - 基于 Google OR-Tools CP-SAT 的排班优化器
  - 支持硬约束：资质匹配、互斥员工、连班限制、最大班次、不可用日期、必需覆盖
  - 支持软约束：偏好满足、班次均衡、夜班均衡、休息充分、连续班次、周末均衡
  - 超时降级机制：超时后自动回退到贪心启发式求解

- **公平性评估**
  - 多维度公平性评分：班次均衡度、夜班平衡度、偏好满足率、休息充分度
  - 综合公平性评分（加权平均）
  - 评分解释与改进建议生成
  - 雷达图可视化

- **CLI 工具**
  - `solve` 子命令：求解排班问题
  - `validate` 子命令：验证排班结果
  - `fairness` 子命令：评估排班公平性
  - `generate-sample` 子命令：生成示例配置
  - `compare` 子命令：比较两次排班结果
  - `import` 子命令：导入已有排班结果
  - `list-history` 子命令：查看求解历史
  - `replay-history` 子命令：回放历史求解详情

- **报告与可视化**
  - HTML 排班表报告生成（Jinja2 模板）
  - CSV 格式导出
  - Rich 彩色终端输出
  - ASCII 甘特图

- **高级功能**
  - 多周期排班支持
  - 多科室联合排班（跨科室支援）
  - 排班结果导入导出
  - 求解历史记录

- **测试与质量**
  - 完整单元测试覆盖（188 个测试）
  - CLI 集成测试
  - 代码格式化（black）与 lint 检查（ruff）

### Features

- 约束验证器：对求解结果进行二次验证
- 求解统计报告：记录求解时间、变量数、约束数等
- 日志记录模块：详细记录求解过程
- .env.example 环境变量配置示例