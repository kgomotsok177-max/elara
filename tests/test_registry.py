"""Tests for ToolRegistry."""

import pytest
from elara.tools.base import Tool, ToolResult
from elara.tools.registry import ToolRegistry


class DummyTool(Tool):
    def __init__(self, name: str):
        self._name = name

    @property
    def name(self):
        return self._name

    @property
    def description(self):
        return f"Dummy tool {self._name}"

    def run(self, **_):
        return self._ok(f"ran {self._name}")


def make_registry(*names: str) -> ToolRegistry:
    return ToolRegistry([DummyTool(n) for n in names])


def test_register_and_get():
    r = make_registry("alpha")
    assert "alpha" in r
    assert r["alpha"].name == "alpha"


def test_get_returns_none_for_missing():
    r = make_registry()
    assert r.get("missing") is None


def test_getitem_raises_for_missing():
    r = make_registry("a")
    with pytest.raises(KeyError, match="missing"):
        _ = r["missing"]


def test_register_replaces_existing():
    r = make_registry("x")
    new_tool = DummyTool("x")
    r.register(new_tool)
    assert r["x"] is new_tool


def test_unregister():
    r = make_registry("a", "b")
    r.unregister("a")
    assert "a" not in r
    assert "b" in r


def test_unregister_missing_is_noop():
    r = make_registry("a")
    r.unregister("nonexistent")  # should not raise
    assert "a" in r


def test_len():
    r = make_registry("a", "b", "c")
    assert len(r) == 3


def test_iter():
    r = make_registry("a", "b")
    names = {t.name for t in r}
    assert names == {"a", "b"}


def test_register_non_tool_raises():
    r = ToolRegistry()
    with pytest.raises(TypeError):
        r.register("not a tool")  # type: ignore[arg-type]


def test_schemas():
    r = make_registry("alpha", "beta")
    schemas = r.schemas()
    assert len(schemas) == 2
    names = {s["name"] for s in schemas}
    assert names == {"alpha", "beta"}


def test_repr():
    r = make_registry("alpha")
    assert "alpha" in repr(r)
