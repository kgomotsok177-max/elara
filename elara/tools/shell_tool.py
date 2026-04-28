"""Shell-execution tool – runs a command in a subprocess."""

from __future__ import annotations

import subprocess
from typing import Any

from elara.tools.base import Tool, ToolResult

# Safety: execution timeout in seconds
_DEFAULT_TIMEOUT = 30


class ShellTool(Tool):
    """Execute a shell command and capture its output.

    .. warning::
        This tool runs arbitrary commands.  Only use it in trusted
        environments.
    """

    def __init__(self, timeout: int = _DEFAULT_TIMEOUT) -> None:
        self._timeout = timeout

    @property
    def name(self) -> str:
        return "shell"

    @property
    def description(self) -> str:
        return (
            "Execute a shell command and return its stdout. "
            "stderr is included when the command fails."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "command": {
                "type": "string",
                "description": "The shell command to execute.",
            }
        }

    def run(self, *, command: str, **_: Any) -> ToolResult:
        try:
            proc = subprocess.run(
                command,
                shell=True,  # noqa: S602
                capture_output=True,
                text=True,
                timeout=self._timeout,
            )
            if proc.returncode == 0:
                return self._ok(proc.stdout)
            combined = proc.stdout + proc.stderr
            return self._err(
                f"Command exited with code {proc.returncode}:\n{combined}"
            )
        except subprocess.TimeoutExpired:
            return self._err(
                f"Command timed out after {self._timeout} seconds: {command!r}"
            )
        except OSError as exc:
            return self._err(str(exc))
