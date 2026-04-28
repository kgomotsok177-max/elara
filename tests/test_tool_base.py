"""Tests for elara.tools.base – Tool and ToolResult."""

import pytest
from elara.tools.base import Tool, ToolResult


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #

class EchoTool(Tool):
    """A trivial tool that echoes its input."""

    @property
    def name(self) -> str:
        return "echo"

    @property
    def description(self) -> str:
        return "Echo the message back."

    @property
    def parameters(self):
        return {"message": {"type": "string", "description": "Text to echo."}}

    def run(self, *, message: str = "", **_):
        return self._ok(message)


class FailingTool(Tool):
    @property
    def name(self):
        return "fail"

    @property
    def description(self):
        return "Always fails."

    def run(self, **_):
        return self._err("intentional failure")


# --------------------------------------------------------------------------- #
# ToolResult                                                                   #
# --------------------------------------------------------------------------- #

def test_tool_result_success_str():
    r = ToolResult(tool_name="t", success=True, output="hello")
    assert str(r) == "hello"


def test_tool_result_failure_str():
    r = ToolResult(tool_name="t", success=False, error="boom")
    assert "boom" in str(r)
    assert "ERROR" in str(r)


# --------------------------------------------------------------------------- #
# Tool                                                                         #
# --------------------------------------------------------------------------- #

def test_echo_tool_run():
    tool = EchoTool()
    result = tool.run(message="hi")
    assert result.success
    assert result.output == "hi"


def test_echo_tool_call_syntax():
    tool = EchoTool()
    result = tool(message="world")
    assert result.success
    assert result.output == "world"


def test_failing_tool():
    tool = FailingTool()
    result = tool.run()
    assert not result.success
    assert "intentional" in result.error


def test_tool_repr():
    tool = EchoTool()
    assert "echo" in repr(tool)


def test_tool_schema():
    tool = EchoTool()
    schema = tool.schema()
    assert schema["name"] == "echo"
    assert "description" in schema
    assert "parameters" in schema
    assert "message" in schema["parameters"]["properties"]
