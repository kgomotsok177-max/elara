"""Tests for the elara CLI."""

import json
import pytest
from unittest.mock import patch

from elara.cli import main


def run_cli(*args: str) -> tuple[int, str]:
    """Run CLI with args, returning (exit_code, stdout_str)."""
    import io
    from contextlib import redirect_stdout

    buf = io.StringIO()
    exit_code = 0
    try:
        with redirect_stdout(buf):
            main(list(args))
    except SystemExit as exc:
        exit_code = exc.code or 0
    return exit_code, buf.getvalue()


def test_tools_list():
    code, out = run_cli("tools", "list")
    assert code == 0
    assert "read_file" in out


def test_tools_show_known():
    code, out = run_cli("tools", "show", "read_file")
    assert code == 0
    assert "read_file" in out


def test_tools_show_unknown(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main(["tools", "show", "nonexistent_tool_xyz"])
    assert exc_info.value.code != 0


def test_run_tool_list_directory(tmp_path):
    import os
    (tmp_path / "sample.txt").write_text("hi")
    code, out = run_cli(
        "run", "list_directory", "--args", json.dumps({"path": str(tmp_path)})
    )
    assert code == 0
    assert "sample.txt" in out


def test_run_tool_json_query():
    args = json.dumps({"json_str": '{"x": 99}', "path": "x"})
    code, out = run_cli("run", "json_query", "--args", args)
    assert code == 0
    assert "99" in out


def test_run_unknown_tool(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main(["run", "no_such_tool"])
    assert exc_info.value.code != 0


def test_no_args_shows_help(capsys):
    code, out = run_cli()
    # Should not crash


def test_chat_prints_instructions():
    code, out = run_cli("chat")
    assert code == 0
    assert "model" in out.lower() or "backend" in out.lower() or "openai" in out.lower()
