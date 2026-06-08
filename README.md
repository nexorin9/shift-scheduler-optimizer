# 科室轮班公平感优化器

基于 Google OR-Tools CP-SAT 的医院科室值班排班优化工具。输入员工信息、班次类型、资质要求和软硬约束，输出满足所有硬约束的最优排班方案+公平性评分报告+违规清单。

## 核心功能

- **智能排班优化**：基于约束规划（CP-SAT）求解最优排班方案
- **公平性评分**：多维度评估排班公平性（班次均衡度、连续夜班次数、偏好满足率等）
- **约束验证**：硬约束严格校验，软约束惩罚计入目标函数
- **多格式输出**：支持 CLI 彩色输出、HTML 报告、JSON 结果、CSV 导出
- **CLI 可视化调参**：通过命令行参数灵活配置约束和求解选项

## 技术栈

- **求解器**：Google OR-Tools CP-SAT
- **CLI 框架**：Click
- **UI 输出**：Rich（彩色终端输出）
- **配置格式**：YAML
- **报告生成**：Jinja2 + HTML
- **编程语言**：Python 3.10+

## 项目结构

```
shift-scheduler-optimizer/
├── data/                         # 示例配置文件和输出目录
│   ├── example_config.yaml       # 完整示例配置
│   └── result.json               # 排班结果输出
├── templates/                    # HTML 报告 Jinja2 模板
│   └── schedule_template.html    # 排班表 HTML 模板
├── src/shift_scheduler/           # 核心代码包
│   ├── __init__.py               # 包初始化
│   ├── __main__.py               # 入口点 (python -m shift_scheduler)
│   ├── models.py                 # 数据模型
│   ├── config.py                 # 配置加载
│   ├── sample_data.py            # 示例数据生成
│   ├── hard_constraints.py       # 硬约束规则库
│   ├── soft_constraints.py       # 软约束规则库
│   ├── solver.py                 # OR-Tools CP-SAT 求解器
│   ├── fairness.py               # 公平性评估器
│   ├── validator.py              # 结果验证器
│   ├── visualizer.py             # 可视化（雷达图、甘特图）
│   ├── report.py                 # HTML/CSV 报告生成
│   ├── stats.py                  # 求解统计
│   └── cli.py                    # Click CLI 入口
├── tests/                        # 单元测试
│   ├── test_models.py            # 数据模型测试
│   ├── test_config.py            # 配置加载测试
│   ├── test_hard_constraints.py  # 硬约束测试
│   ├── test_soft_constraints.py  # 软约束测试
│   ├── test_solver.py            # 求解器测试
│   ├── test_fairness.py          # 公平性测试
│   └── test_cli.py               # CLI 集成测试
├── .gitignore
├── .env.example                  # 环境变量示例
├── README.md
├── requirements.txt
└── pyproject.toml               # 项目元数据和入口点
```

### 模块依赖关系

```
cli.py (CLI 入口)
    │
    ├─> config.py (配置加载)
    │       └─> models.py (数据模型)
    │
    ├─> solver.py (求解器核心)
    │       ├─> models.py
    │       ├─> hard_constraints.py
    │       ├─> soft_constraints.py
    │       └─> stats.py (统计收集)
    │
    ├─> fairness.py (公平性评估)
    │       └─> models.py
    │
    ├─> validator.py (结果验证)
    │       ├─> models.py
    │       └─> hard_constraints.py
    │
    ├─> visualizer.py (可视化)
    │       └─> models.py
    │
    ├─> report.py (报告生成)
    │       ├─> models.py
    │       └─> templates/
    │
    └─> sample_data.py (示例数据)
            └─> models.py
```

### 核心模块说明

| 模块 | 职责 | 公共 API |
|------|------|----------|
| **models.py** | 定义 Employee, ShiftType, ShiftAssignment, Constraint, ScheduleResult 等数据类 | `Employee`, `ShiftType`, `ShiftAssignment`, `HardConstraint`, `SoftConstraint`, `ScheduleResult`, `SchedulingPeriod` |
| **config.py** | 加载和验证 YAML 配置文件 | `load_config(path) -> Config`, `validate_config(config) -> bool` |
| **hard_constraints.py** | 硬约束规则实现（资质匹配、互斥、连班限制等） | `QualificationMatchConstraint`, `MutualExclusionConstraint`, `ConsecutiveNightLimitConstraint`, `MaxShiftsConstraint`, `DailyMinStaffConstraint`, `UnavailableDateConstraint`, `validate(assignments, employees) -> List[str]` |
| **soft_constraints.py** | 软约束规则实现（偏好、公平性、休息充分等） | `PreferenceConstraint`, `EvennessConstraint`, `RestAdequacyConstraint`, `NightEvennessConstraint`, `WeekendEvennessConstraint`, `penalize(assignments, employees) -> float` |
| **solver.py** | OR-Tools CP-SAT 排班优化求解器 | `ScheduleSolver(config)`, `solve(timeout=30) -> Tuple[Optional[ScheduleResult], SolverStats]`, `solve_with_fallback() -> Tuple[ScheduleResult, bool]` |
| **fairness.py** | 排班公平性多维度评分 | `FairnessEvaluator(schedule_result, config)`, `evaluate() -> FairnessScore`, `explain_score() -> str`, `get_improvement_suggestions() -> List[str]`, `compare(schedule_a, schedule_b) -> ComparisonResult` |
| **validator.py** | 排班结果二次验证 | `validate_schedule(schedule_result, config) -> ValidationResult` |
| **visualizer.py** | 终端可视化（雷达图、甘特图） | `draw_radar_chart(fairness_scores) -> str`, `draw_gantt_chart(schedule_result) -> str`, `draw_shift_distribution(schedule_result) -> str` |
| **report.py** | HTML/CSV 报告生成 | `generate_html_report(schedule_result, fairness_score, output_path)`, `export_csv(schedule_result, output_path)`, `save_history(schedule_result, config, output_dir)` |
| **stats.py** | 求解统计信息收集 | `SolverStats`, `collect_solver_stats(solver) -> SolverStats`, `format_stats_summary(stats) -> str` |
| **cli.py** | Click CLI 入口 | `cli` (主 group), `solve`, `validate`, `fairness`, `generate-sample`, `compare` 子命令 |
| **sample_data.py** | 示例数据生成 | `generate_sample_employees(n) -> List[Employee]`, `generate_sample_shifts() -> List[ShiftType]`, `generate_sample_config() -> dict`, `generate_multi_period_config() -> dict` |

### 配置文件格式

配置文件采用 YAML 格式，主要包含以下部分：

```yaml
# ========== 基础信息 ==========
period_start: '2026-06-08'      # 排班周期开始日期
period_end: '2026-06-21'        # 排班周期结束日期

# ========== 员工列表 ==========
employees:
  - id: EMP001
    name: 张伟
    department: 内科
    qualifications: [N1, N2, ICU资质]
    preferred_shifts: [day]      # 可选：偏好班次
    max_shifts_per_period: 10    # 可选：周期内最大班次
    unavailable_dates: []        # 可选：不可用日期

# ========== 班次定义 ==========
shift_definitions:
  - type: day
    name: 白班
    required_qualifications: [N0, N1, N2, N3, N4]
    duration_hours: 8
    start_hour: 8
    end_hour: 17

# ========== 硬约束（必须满足）==========
hard_constraints:
  - type: qualification_match
    name: 资质匹配约束
  - type: consecutive_night_limit
    name: 连班限制
    params:
      max_consecutive_nights: 1

# ========== 软约束（允许违反但惩罚）==========
soft_constraints:
  - type: preference
    name: 偏好满足
    weight: 2.0                  # 权重越大越优先满足
    params:
      penalty_per_violation: 1.0

# ========== 求解器配置 ==========
solver:
  timeout_seconds: 30
  enable_degraded_mode: true     # 超时后降级求解
```

## 安装

```bash
pip install -e .
```

## 快速开始

### 生成示例配置

```bash
shift-cli generate-sample -o data/my_config.yaml
```

### 求解排班

```bash
shift-cli solve -c data/my_config.yaml --output-json result.json
```

### 公平性评估

```bash
shift-cli fairness -i result.json
```

### 生成 HTML 报告

```bash
shift-cli solve -c data/my_config.yaml --output-html report.html
```

### 验证排班结果

```bash
shift-cli validate -i result.json -c data/my_config.yaml
```

### 多周期排班

支持多周期排班（2周/4周为一个排班周期），使用 `--period` 参数指定：

```bash
# 生成多周期示例配置
shift-cli generate-sample --multi-period -o data/multi_period_config.yaml

# 求解多周期排班
shift-cli solve -c data/multi_period_config.yaml --period 2 --output-json result.json

# 对多周期结果进行公平性评估
shift-cli fairness -i result.json
```

### 排班结果比较

支持比较两次排班结果的公平性，输出改进对比：

```bash
shift-cli compare -i data/result_a.json -j data/result_b.json \
    --name-a "优化前" --name-b "优化后" --output comparison.html
```

## 约束说明

### 硬约束（必须满足）

- 资质匹配：员工资质必须覆盖班次要求
- 互斥约束：某些员工不能连续或同一班次
- 连班限制：同一员工不能连续两天值夜班
- 最大班次：单人最多 N 个班次/周期

### 软约束（尽量满足）

- 偏好约束：尽量满足员工班次偏好
- 公平性约束：班次数量均衡
- 休息充分约束：两个班次之间至少 N 小时

## 公平性评分维度

| 维度 | 说明 |
|------|------|
| 班次均衡度 | 每人班次数量标准差 |
| 连续夜班惩罚 | 连续夜班次数扣分 |
| 偏好满足率 | 员工偏好满足比例 |

## 使用场景

- 护士长排班：生成公平、合规的护士值班表
- 信息科运维：优化工程师值班安排
- 科室协作：多科室联合排班优化

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |