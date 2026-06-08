# Department Shift Fairness Optimizer

A hospital department shift scheduling optimization tool based on Google OR-Tools CP-SAT. Given employee information, shift types, qualification requirements, and soft/hard constraints, it outputs an optimal scheduling plan that satisfies all hard constraints, along with a fairness score report and violation list.

## Core Features

- **Intelligent Scheduling Optimization**: Optimal scheduling based on Constraint Programming (CP-SAT)
- **Fairness Scoring**: Multi-dimensional assessment of scheduling fairness (shift balance, consecutive night shift count, preference satisfaction rate, etc.)
- **Constraint Validation**: Hard constraints are strictly enforced; soft constraint penalties are incorporated into the objective function
- **Multi-format Output**: CLI color output, HTML report, JSON result, CSV export
- **CLI Visual Parameter Tuning**: Flexible configuration of constraints and solver options via command-line arguments

## Tech Stack

- **Solver**: Google OR-Tools CP-SAT
- **CLI Framework**: Click
- **UI Output**: Rich (colored terminal output)
- **Configuration Format**: YAML
- **Report Generation**: Jinja2 + HTML
- **Programming Language**: Python 3.10+

## Project Structure

```
shift-scheduler-optimizer/
├── data/                         # Example config files and output directory
│   ├── example_config.yaml       # Complete example configuration
│   └── result.json               # Scheduling result output
├── templates/                    # HTML report Jinja2 templates
│   └── schedule_template.html    # Schedule HTML template
├── src/shift_scheduler/           # Core code package
│   ├── __init__.py               # Package initialization
│   ├── __main__.py               # Entry point (python -m shift_scheduler)
│   ├── models.py                 # Data models
│   ├── config.py                 # Configuration loading
│   ├── sample_data.py            # Sample data generation
│   ├── hard_constraints.py       # Hard constraint rules
│   ├── soft_constraints.py       # Soft constraint rules
│   ├── solver.py                 # OR-Tools CP-SAT solver
│   ├── fairness.py               # Fairness evaluator
│   ├── validator.py              # Result validator
│   ├── visualizer.py             # Visualization (radar chart, Gantt chart)
│   ├── report.py                 # HTML/CSV report generation
│   ├── stats.py                  # Solver statistics
│   └── cli.py                    # Click CLI entry point
├── tests/                        # Unit tests
│   ├── test_models.py            # Data model tests
│   ├── test_config.py            # Configuration loading tests
│   ├── test_hard_constraints.py  # Hard constraint tests
│   ├── test_soft_constraints.py # Soft constraint tests
│   ├── test_solver.py            # Solver tests
│   ├── test_fairness.py          # Fairness tests
│   └── test_cli.py               # CLI integration tests
├── .gitignore
├── .env.example                  # Environment variable example
├── README.md
├── requirements.txt
└── pyproject.toml               # Project metadata and entry points
```

### Module Dependencies

```
cli.py (CLI Entry)
    │
    ├─> config.py (Configuration Loading)
    │       └─> models.py (Data Models)
    │
    ├─> solver.py (Solver Core)
    │       ├─> models.py
    │       ├─> hard_constraints.py
    │       ├─> soft_constraints.py
    │       └─> stats.py (Statistics Collection)
    │
    ├─> fairness.py (Fairness Evaluation)
    │       └─> models.py
    │
    ├─> validator.py (Result Validation)
    │       ├─> models.py
    │       └─> hard_constraints.py
    │
    ├─> visualizer.py (Visualization)
    │       └─> models.py
    │
    ├─> report.py (Report Generation)
    │       ├─> models.py
    │       └─> templates/
    │
    └─> sample_data.py (Sample Data)
            └─> models.py
```

### Core Module Reference

| Module | Responsibilities | Public API |
|------|------|----------|
| **models.py** | Define data classes such as Employee, ShiftType, ShiftAssignment, Constraint, ScheduleResult | `Employee`, `ShiftType`, `ShiftAssignment`, `HardConstraint`, `SoftConstraint`, `ScheduleResult`, `SchedulingPeriod` |
| **config.py** | Load and validate YAML configuration files | `load_config(path) -> Config`, `validate_config(config) -> bool` |
| **hard_constraints.py** | Hard constraint rules (qualification matching, mutual exclusion, consecutive shift limits, etc.) | `QualificationMatchConstraint`, `MutualExclusionConstraint`, `ConsecutiveNightLimitConstraint`, `MaxShiftsConstraint`, `DailyMinStaffConstraint`, `UnavailableDateConstraint`, `validate(assignments, employees) -> List[str]` |
| **soft_constraints.py** | Soft constraint rules (preferences, fairness, adequate rest, etc.) | `PreferenceConstraint`, `EvennessConstraint`, `RestAdequacyConstraint`, `NightEvennessConstraint`, `WeekendEvennessConstraint`, `penalize(assignments, employees) -> float` |
| **solver.py** | OR-Tools CP-SAT scheduling optimization solver | `ScheduleSolver(config)`, `solve(timeout=30) -> Tuple[Optional[ScheduleResult], SolverStats]`, `solve_with_fallback() -> Tuple[ScheduleResult, bool]` |
| **fairness.py** | Multi-dimensional fairness scoring | `FairnessEvaluator(schedule_result, config)`, `evaluate() -> FairnessScore`, `explain_score() -> str`, `get_improvement_suggestions() -> List[str]`, `compare(schedule_a, schedule_b) -> ComparisonResult` |
| **validator.py** | Secondary validation of scheduling results | `validate_schedule(schedule_result, config) -> ValidationResult` |
| **visualizer.py** | Terminal visualization (radar chart, Gantt chart) | `draw_radar_chart(fairness_scores) -> str`, `draw_gantt_chart(schedule_result) -> str`, `draw_shift_distribution(schedule_result) -> str` |
| **report.py** | HTML/CSV report generation | `generate_html_report(schedule_result, fairness_score, output_path)`, `export_csv(schedule_result, output_path)`, `save_history(schedule_result, config, output_dir)` |
| **stats.py** | Solver statistics collection | `SolverStats`, `collect_solver_stats(solver) -> SolverStats`, `format_stats_summary(stats) -> str` |
| **cli.py** | Click CLI entry point | `cli` (main group), `solve`, `validate`, `fairness`, `generate-sample`, `compare` subcommands |
| **sample_data.py** | Sample data generation | `generate_sample_employees(n) -> List[Employee]`, `generate_sample_shifts() -> List[ShiftType]`, `generate_sample_config() -> dict`, `generate_multi_period_config() -> dict` |

### Configuration File Format

The configuration file uses YAML format with the following main sections:

```yaml
# ========== Basic Information ==========
period_start: '2026-06-08'      # Scheduling period start date
period_end: '2026-06-21'        # Scheduling period end date

# ========== Employee List ==========
employees:
  - id: EMP001
    name: Zhang Wei
    department: Internal Medicine
    qualifications: [N1, N2, ICU资质]
    preferred_shifts: [day]      # Optional: shift preferences
    max_shifts_per_period: 10    # Optional: max shifts per period
    unavailable_dates: []        # Optional: unavailable dates

# ========== Shift Definitions ==========
shift_definitions:
  - type: day
    name: Day Shift
    required_qualifications: [N0, N1, N2, N3, N4]
    duration_hours: 8
    start_hour: 8
    end_hour: 17

# ========== Hard Constraints (Must be Satisfied) ==========
hard_constraints:
  - type: qualification_match
    name: Qualification Match Constraint
  - type: consecutive_night_limit
    name: Consecutive Shift Limit
    params:
      max_consecutive_nights: 1

# ========== Soft Constraints (Allowed to Violate but Penalized) ==========
soft_constraints:
  - type: preference
    name: Preference Satisfaction
    weight: 2.0                  # Higher weight = higher priority
    params:
      penalty_per_violation: 1.0

# ========== Solver Configuration ==========
solver:
  timeout_seconds: 30
  enable_degraded_mode: true     # Degraded solving after timeout
```

## Installation

```bash
pip install -e .
```

## Quick Start

### Generate Sample Configuration

```bash
shift-cli generate-sample -o data/my_config.yaml
```

### Solve Scheduling

```bash
shift-cli solve -c data/my_config.yaml --output-json result.json
```

### Fairness Evaluation

```bash
shift-cli fairness -i result.json
```

### Generate HTML Report

```bash
shift-cli solve -c data/my_config.yaml --output-html report.html
```

### Validate Scheduling Results

```bash
shift-cli validate -i result.json -c data/my_config.yaml
```

### Multi-period Scheduling

Supports multi-period scheduling (2 weeks / 4 weeks as one scheduling period), using the `--period` parameter:

```bash
# Generate multi-period sample configuration
shift-cli generate-sample --multi-period -o data/multi_period_config.yaml

# Solve multi-period scheduling
shift-cli solve -c data/multi_period_config.yaml --period 2 --output-json result.json

# Fairness evaluation for multi-period results
shift-cli fairness -i result.json
```

### Compare Scheduling Results

Supports comparing fairness between two scheduling results, outputting improvement comparison:

```bash
shift-cli compare -i data/result_a.json -j data/result_b.json \
    --name-a "Before" --name-b "After" --output comparison.html
```

## Constraint Reference

### Hard Constraints (Must be Satisfied)

- Qualification Match: Employee qualifications must cover shift requirements
- Mutual Exclusion: Certain employees cannot be scheduled consecutively or on the same shift
- Consecutive Shift Limit: The same employee cannot work consecutive night shifts
- Maximum Shifts: Individual employees can have at most N shifts per period

### Soft Constraints (Try to Satisfy)

- Preference Constraint: Try to satisfy employee shift preferences
- Fairness Constraint: Balanced number of shifts
- Adequate Rest Constraint: At least N hours between two shifts

## Fairness Scoring Dimensions

| Dimension | Description |
|------|------|
| Shift Balance | Standard deviation of shift count per person |
| Consecutive Night Penalty | Deduction for consecutive night shifts |
| Preference Satisfaction Rate | Proportion of employee preferences satisfied |

## Use Cases

- Nurse Head Scheduling: Generate fair, compliant nurse duty roster
- IT Operations: Optimize engineer on-call arrangements
- Department Collaboration: Multi-department joint scheduling optimization

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
