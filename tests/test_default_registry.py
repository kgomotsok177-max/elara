"""Tests for the default_registry helper and tools __init__."""

from elara.tools import default_registry


EXPECTED_TOOLS = {
    "read_file",
    "write_file",
    "list_directory",
    "shell",
    "web_fetch",
    "web_post",
    "json_query",
}


def test_default_registry_contains_all_tools():
    r = default_registry()
    registered = {t.name for t in r}
    assert EXPECTED_TOOLS <= registered


def test_default_registry_returns_new_instance_each_call():
    r1 = default_registry()
    r2 = default_registry()
    assert r1 is not r2


def test_all_tools_have_schemas():
    r = default_registry()
    for tool in r:
        schema = tool.schema()
        assert "name" in schema
        assert "description" in schema
        assert schema["name"] == tool.name
