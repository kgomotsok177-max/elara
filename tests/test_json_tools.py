"""Tests for JsonQueryTool."""

import pytest
from elara.tools.json_tools import JsonQueryTool


@pytest.fixture()
def tool():
    return JsonQueryTool()


def test_simple_key(tool):
    result = tool.run(json_str='{"name": "elara"}', path="name")
    assert result.success
    assert result.output == "elara"


def test_nested_key(tool):
    result = tool.run(json_str='{"a": {"b": {"c": 42}}}', path="a.b.c")
    assert result.success
    assert result.output == 42


def test_array_index(tool):
    result = tool.run(json_str='{"items": [10, 20, 30]}', path="items.1")
    assert result.success
    assert result.output == 20


def test_first_element(tool):
    result = tool.run(json_str='[{"x": 1}, {"x": 2}]', path="0.x")
    assert result.success
    assert result.output == 1


def test_missing_key(tool):
    result = tool.run(json_str='{"a": 1}', path="b")
    assert not result.success
    assert "b" in result.error


def test_out_of_range_index(tool):
    result = tool.run(json_str='[1, 2]', path="5")
    assert not result.success


def test_invalid_json(tool):
    result = tool.run(json_str="{bad json}", path="a")
    assert not result.success
    assert "Invalid JSON" in result.error


def test_name_and_description(tool):
    assert tool.name == "json_query"
    assert "JSON" in tool.description
