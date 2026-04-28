"""Tests for the Agent class."""

import json
import pytest

from elara.agent import Agent, AgentResult, Step
from elara.tools.base import Tool, ToolResult
from elara.tools.registry import ToolRegistry


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #

class AddTool(Tool):
    """Adds two integers."""

    @property
    def name(self):
        return "add"

    @property
    def description(self):
        return "Add two integers a and b."

    @property
    def parameters(self):
        return {
            "a": {"type": "integer"},
            "b": {"type": "integer"},
        }

    def run(self, *, a: int, b: int, **_):
        return self._ok(a + b)


def make_registry() -> ToolRegistry:
    return ToolRegistry([AddTool()])


def fixed_model(response: str):
    """Return a model_fn that always returns the same response."""
    def _fn(messages):
        return response
    return _fn


def script_model(responses: list[str]):
    """Return a model_fn that returns responses in order."""
    it = iter(responses)
    def _fn(messages):
        return next(it)
    return _fn


# --------------------------------------------------------------------------- #
# Agent.run_tool                                                               #
# --------------------------------------------------------------------------- #

def test_run_tool_success():
    agent = Agent(registry=make_registry())
    result = agent.run_tool("add", a=3, b=4)
    assert result.success
    assert result.output == 7


def test_run_tool_unknown():
    agent = Agent(registry=make_registry())
    result = agent.run_tool("nonexistent")
    assert not result.success
    assert "nonexistent" in result.error


# --------------------------------------------------------------------------- #
# Agent._parse_response                                                        #
# --------------------------------------------------------------------------- #

def test_parse_response_final():
    step = Agent._parse_response("This is my final answer.")
    assert step.is_final
    assert "final answer" in step.final_answer


def test_parse_response_tool_call():
    raw = '```tool\n{"name": "add", "args": {"a": 1, "b": 2}}\n```'
    step = Agent._parse_response(raw)
    assert not step.is_final
    assert step.tool_name == "add"
    assert step.tool_args == {"a": 1, "b": 2}


def test_parse_response_bad_json():
    raw = "```tool\n{not valid json}\n```"
    step = Agent._parse_response(raw)
    assert step.is_final
    assert "Parse error" in step.final_answer


# --------------------------------------------------------------------------- #
# Agent.run (with model_fn)                                                    #
# --------------------------------------------------------------------------- #

def test_run_final_answer_immediately():
    agent = Agent(
        registry=make_registry(),
        model_fn=fixed_model("The answer is 42."),
    )
    result = agent.run("What is 6*7?")
    assert result.success
    assert "42" in result.answer


def test_run_uses_tool_then_answers():
    tool_call = '```tool\n{"name": "add", "args": {"a": 10, "b": 5}}\n```'
    final_answer = "The sum is 15."

    agent = Agent(
        registry=make_registry(),
        model_fn=script_model([tool_call, final_answer]),
        max_steps=5,
    )
    result = agent.run("What is 10 + 5?")
    assert result.success
    assert len(result.steps) == 2
    assert result.answer == final_answer


def test_run_exceeds_max_steps():
    tool_call = '```tool\n{"name": "add", "args": {"a": 1, "b": 1}}\n```'
    agent = Agent(
        registry=make_registry(),
        model_fn=fixed_model(tool_call),
        max_steps=3,
    )
    result = agent.run("loop forever")
    assert not result.success
    assert "maximum steps" in result.error


def test_run_without_model_fn_raises():
    agent = Agent(registry=make_registry())
    with pytest.raises(RuntimeError, match="model_fn is required"):
        agent.run("hello")


# --------------------------------------------------------------------------- #
# Agent repr                                                                   #
# --------------------------------------------------------------------------- #

def test_repr():
    agent = Agent(registry=make_registry())
    r = repr(agent)
    assert "Agent" in r
