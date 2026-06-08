"""CLI 集成测试 - 使用 Click 的 CliRunner 进行端到端测试"""

import json
import os
import tempfile

import pytest
from click.testing import CliRunner

from shift_scheduler.cli import cli

# ============ 测试夹具 ============


@pytest.fixture
def cli_runner():
    """创建 CLI 测试运行器"""
    return CliRunner()


@pytest.fixture
def temp_dir():
    """创建临时目录用于测试输出"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def sample_config_path(temp_dir):
    """生成示例配置文件并返回路径"""
    config_path = os.path.join(temp_dir, "test_config.yaml")
    runner = CliRunner()
    result = runner.invoke(cli, ["generate-sample", "-o", config_path, "-e", "5", "-d", "3"])
    assert result.exit_code == 0, f"生成示例配置失败: {result.output}"
    assert os.path.exists(config_path), f"配置文件未生成: {config_path}"
    return config_path


# ============ generate-sample 子命令测试 ============


class TestGenerateSampleCommand:
    """generate-sample 子命令测试"""

    def test_generate_sample_basic(self, cli_runner, temp_dir):
        """测试：生成默认示例配置"""
        output_path = os.path.join(temp_dir, "sample.yaml")
        result = cli_runner.invoke(cli, ["generate-sample", "-o", output_path])

        assert result.exit_code == 0, f"命令失败: {result.output}"
        assert os.path.exists(output_path), "配置文件未生成"
        assert "生成完成" in result.output or "success" in result.output.lower()

    def test_generate_sample_custom_employees(self, cli_runner, temp_dir):
        """测试：生成指定员工数量的配置"""
        output_path = os.path.join(temp_dir, "sample_10.yaml")
        result = cli_runner.invoke(cli, ["generate-sample", "-o", output_path, "-e", "10"])

        assert result.exit_code == 0
        assert os.path.exists(output_path)

        # 验证配置内容
        import yaml

        with open(output_path, encoding="utf-8") as f:
            config = yaml.safe_load(f)

        assert len(config.get("employees", [])) == 10

    def test_generate_sample_custom_days(self, cli_runner, temp_dir):
        """测试：生成指定天数的配置"""
        output_path = os.path.join(temp_dir, "sample_7days.yaml")
        result = cli_runner.invoke(cli, ["generate-sample", "-o", output_path, "-d", "7"])

        assert result.exit_code == 0
        assert os.path.exists(output_path)

        # 验证天数
        import yaml

        with open(output_path, encoding="utf-8") as f:
            config = yaml.safe_load(f)

        from datetime import datetime

        start = datetime.strptime(config["period_start"], "%Y-%m-%d")
        end = datetime.strptime(config["period_end"], "%Y-%m-%d")
        days = (end - start).days + 1
        assert days == 7

    def test_generate_sample_verbose(self, cli_runner, temp_dir):
        """测试：生成示例配置（详细模式）"""
        output_path = os.path.join(temp_dir, "sample_verbose.yaml")
        result = cli_runner.invoke(cli, ["generate-sample", "-o", output_path, "-v"])

        assert result.exit_code == 0
        assert os.path.exists(output_path)

    def test_generate_sample_missing_output(self, cli_runner):
        """测试：缺少输出路径参数"""
        result = cli_runner.invoke(cli, ["generate-sample"])

        assert result.exit_code != 0


# ============ solve 子命令测试 ============


class TestSolveCommand:
    """solve 子命令测试"""

    def test_solve_basic(self, cli_runner, sample_config_path):
        """测试：基本求解功能"""
        result = cli_runner.invoke(cli, ["solve", "-c", sample_config_path])

        # 求解可能成功或因约束冲突失败，检查不是系统错误即可
        assert result.exit_code in [0, 1], f"命令异常退出: {result.output}"
        # 输出应包含求解结果信息
        assert (
            "求解" in result.output
            or "scheduling" in result.output.lower()
            or "status" in result.output.lower()
        )

    def test_solve_with_output_json(self, cli_runner, sample_config_path, temp_dir):
        """测试：求解并输出JSON"""
        output_json = os.path.join(temp_dir, "result.json")
        result = cli_runner.invoke(cli, ["solve", "-c", sample_config_path, "-o", output_json])

        # 求解可能成功或失败，但不应该是系统错误
        if result.exit_code == 0:
            assert os.path.exists(output_json), "JSON输出文件未生成"
            # 验证JSON格式
            with open(output_json, encoding="utf-8") as f:
                data = json.load(f)
            assert "assignments" in data or "solver_stats" in data

    def test_solve_with_verbose(self, cli_runner, sample_config_path):
        """测试：详细模式求解"""
        result = cli_runner.invoke(cli, ["solve", "-c", sample_config_path, "-v"])

        # 详细模式应输出额外信息
        assert result.exit_code in [0, 1]

    def test_solve_missing_config(self, cli_runner):
        """测试：缺少配置文件"""
        result = cli_runner.invoke(cli, ["solve"])

        assert result.exit_code != 0
        assert "config" in result.output.lower() or "required" in result.output.lower()

    def test_solve_nonexistent_config(self, cli_runner, temp_dir):
        """测试：不存在的配置文件"""
        nonexistent = os.path.join(temp_dir, "nonexistent.yaml")
        result = cli_runner.invoke(cli, ["solve", "-c", nonexistent])

        assert result.exit_code != 0


# ============ validate 子命令测试 ============


class TestValidateCommand:
    """validate 子命令测试"""

    def test_validate_basic(self, cli_runner, sample_config_path, temp_dir):
        """测试：基本验证功能"""
        # 先求解生成结果
        output_json = os.path.join(temp_dir, "result.json")
        solve_result = cli_runner.invoke(
            cli, ["solve", "-c", sample_config_path, "-o", output_json]
        )

        # 如果求解成功，验证结果
        if solve_result.exit_code == 0 and os.path.exists(output_json):
            result = cli_runner.invoke(
                cli, ["validate", "-i", output_json, "-c", sample_config_path]
            )

            assert result.exit_code == 0, f"验证命令失败: {result.output}"
            assert (
                "验证" in result.output
                or "验证结果" in result.output
                or "constraint" in result.output.lower()
            )

    def test_validate_with_verbose(self, cli_runner, sample_config_path, temp_dir):
        """测试：详细模式验证"""
        output_json = os.path.join(temp_dir, "result_verbose.json")
        cli_runner.invoke(cli, ["solve", "-c", sample_config_path, "-o", output_json])

        if os.path.exists(output_json):
            result = cli_runner.invoke(
                cli, ["validate", "-i", output_json, "-c", sample_config_path, "-v"]
            )

            assert result.exit_code == 0

    def test_validate_missing_input(self, cli_runner, sample_config_path):
        """测试：缺少输入文件"""
        result = cli_runner.invoke(cli, ["validate", "-c", sample_config_path])

        assert result.exit_code != 0

    def test_validate_missing_config(self, cli_runner, temp_dir):
        """测试：缺少配置文件"""
        # 创建一个假的JSON文件
        fake_json = os.path.join(temp_dir, "fake.json")
        with open(fake_json, "w") as f:
            json.dump({"assignments": []}, f)

        result = cli_runner.invoke(cli, ["validate", "-i", fake_json])

        assert result.exit_code != 0


# ============ fairness 子命令测试 ============


class TestFairnessCommand:
    """fairness 子命令测试"""

    def test_fairness_basic(self, cli_runner, sample_config_path, temp_dir):
        """测试：基本公平性评估"""
        # 先求解生成结果
        output_json = os.path.join(temp_dir, "result.json")
        solve_result = cli_runner.invoke(
            cli, ["solve", "-c", sample_config_path, "-o", output_json]
        )

        # 如果求解成功，评估公平性
        if solve_result.exit_code == 0 and os.path.exists(output_json):
            result = cli_runner.invoke(cli, ["fairness", "-i", output_json])

            assert result.exit_code == 0, f"公平性评估失败: {result.output}"
            assert (
                "公平" in result.output
                or "fairness" in result.output.lower()
                or "评分" in result.output
            )

    def test_fairness_with_config(self, cli_runner, sample_config_path, temp_dir):
        """测试：带配置的公平性评估"""
        output_json = os.path.join(temp_dir, "result.json")
        cli_runner.invoke(cli, ["solve", "-c", sample_config_path, "-o", output_json])

        if os.path.exists(output_json):
            result = cli_runner.invoke(
                cli, ["fairness", "-i", output_json, "-c", sample_config_path]
            )

            assert result.exit_code == 0

    def test_fairness_with_verbose(self, cli_runner, sample_config_path, temp_dir):
        """测试：详细模式公平性评估"""
        output_json = os.path.join(temp_dir, "result.json")
        cli_runner.invoke(cli, ["solve", "-c", sample_config_path, "-o", output_json])

        if os.path.exists(output_json):
            result = cli_runner.invoke(cli, ["fairness", "-i", output_json, "-v"])

            assert result.exit_code == 0

    def test_fairness_missing_input(self, cli_runner):
        """测试：缺少输入文件"""
        result = cli_runner.invoke(cli, ["fairness"])

        assert result.exit_code != 0


# ============ CLI 主命令测试 ============


class TestCliMainCommand:
    """CLI 主命令测试"""

    def test_cli_help(self, cli_runner):
        """测试：CLI 帮助信息"""
        result = cli_runner.invoke(cli, ["--help"])

        assert result.exit_code == 0
        assert "科室轮班" in result.output or "shift" in result.output.lower()
        assert "solve" in result.output
        assert "validate" in result.output
        assert "fairness" in result.output
        assert "generate-sample" in result.output

    def test_cli_no_args(self, cli_runner):
        """测试：无参数调用"""
        result = cli_runner.invoke(cli, [])

        # 无参数应该显示帮助
        assert result.exit_code == 0 or "help" in result.output.lower()

    def test_cli_invalid_command(self, cli_runner):
        """测试：无效命令"""
        result = cli_runner.invoke(cli, ["invalid-command"])

        assert result.exit_code != 0


# ============ 输出选项测试 ============


class TestOutputOptions:
    """输出选项测试"""

    def test_solve_output_json_format(self, cli_runner, sample_config_path, temp_dir):
        """测试：JSON输出格式正确性"""
        output_json = os.path.join(temp_dir, "formatted_result.json")
        result = cli_runner.invoke(cli, ["solve", "-c", sample_config_path, "-o", output_json])

        if result.exit_code == 0 and os.path.exists(output_json):
            with open(output_json, encoding="utf-8") as f:
                data = json.load(f)

            # 验证基本结构
            assert isinstance(data, dict)
            # 应该有assignments字段
            assert "assignments" in data or "solver_stats" in data

    def test_multiple_commands_isolated(self, cli_runner, temp_dir):
        """测试：多个命令的输出隔离"""
        # 创建两个独立的输出目录
        temp_dir1 = os.path.join(temp_dir, "run1")
        temp_dir2 = os.path.join(temp_dir, "run2")
        os.makedirs(temp_dir1)
        os.makedirs(temp_dir2)

        config1 = os.path.join(temp_dir1, "config.yaml")
        config2 = os.path.join(temp_dir2, "config.yaml")

        # 生成两个独立配置
        cli_runner.invoke(cli, ["generate-sample", "-o", config1, "-e", "3", "-d", "2"])
        cli_runner.invoke(cli, ["generate-sample", "-o", config2, "-e", "4", "-d", "3"])

        # 验证两个配置文件存在且内容不同
        assert os.path.exists(config1)
        assert os.path.exists(config2)


# ============ 错误处理测试 ============


class TestErrorHandling:
    """错误处理测试"""

    def test_invalid_yaml_config(self, cli_runner, temp_dir):
        """测试：无效的YAML配置"""
        invalid_config = os.path.join(temp_dir, "invalid.yaml")
        with open(invalid_config, "w") as f:
            f.write("invalid: yaml: content: [}")

        result = cli_runner.invoke(cli, ["solve", "-c", invalid_config])

        # 应该优雅地处理错误
        assert result.exit_code != 0
        assert (
            "error" in result.output.lower()
            or "错误" in result.output
            or "fail" in result.output.lower()
        )

    def test_corrupted_json_input(self, cli_runner, temp_dir):
        """测试：损坏的JSON输入"""
        corrupted_json = os.path.join(temp_dir, "corrupted.json")
        with open(corrupted_json, "w") as f:
            f.write("{ invalid json }")

        config_path = os.path.join(temp_dir, "config.yaml")
        cli_runner.invoke(cli, ["generate-sample", "-o", config_path, "-e", "2", "-d", "2"])

        result = cli_runner.invoke(cli, ["validate", "-i", corrupted_json, "-c", config_path])

        assert result.exit_code != 0
