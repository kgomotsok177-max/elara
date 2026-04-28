"""Tests for ShellTool."""

import sys
import pytest
from elara.tools.shell_tool import ShellTool


@pytest.fixture()
def tool():
    return ShellTool(timeout=5)


def test_successful_command(tool):
    result = tool.run(command="echo hello")
    assert result.success
    assert "hello" in result.output


def test_failing_command(tool):
    result = tool.run(command="exit 1")
    assert not result.success
    assert "exit" in result.error.lower() or "1" in result.error


def test_command_output_captured(tool):
    result = tool.run(command="echo elara_test_marker")
    assert result.success
    assert "elara_test_marker" in result.output


def test_timeout():
    tool = ShellTool(timeout=1)
    result = tool.run(command="sleep 10")
    assert not result.success
    assert "timed out" in result.error.lower()


def test_name():
    assert ShellTool().name == "shell"
