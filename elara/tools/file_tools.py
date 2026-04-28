"""File-system tools: read, write, list directory."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from elara.tools.base import Tool, ToolResult


class ReadFileTool(Tool):
    """Read the contents of a text file."""

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "Read and return the text content of a file at the given path."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "path": {
                "type": "string",
                "description": "Absolute or relative path to the file to read.",
            }
        }

    def run(self, *, path: str, **_: Any) -> ToolResult:
        try:
            content = Path(path).read_text(encoding="utf-8")
            return self._ok(content)
        except FileNotFoundError:
            return self._err(f"File not found: {path!r}")
        except PermissionError:
            return self._err(f"Permission denied: {path!r}")
        except OSError as exc:
            return self._err(str(exc))


class WriteFileTool(Tool):
    """Write text content to a file (creates or overwrites)."""

    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return (
            "Write text content to a file. Creates the file (and parent directories) "
            "if it does not exist, or overwrites it if it does."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "path": {
                "type": "string",
                "description": "Absolute or relative path to write to.",
            },
            "content": {
                "type": "string",
                "description": "Text content to write.",
            },
        }

    def run(self, *, path: str, content: str, **_: Any) -> ToolResult:
        try:
            target = Path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return self._ok(f"Wrote {len(content)} characters to {path!r}")
        except PermissionError:
            return self._err(f"Permission denied: {path!r}")
        except OSError as exc:
            return self._err(str(exc))


class ListDirectoryTool(Tool):
    """List the entries in a directory."""

    @property
    def name(self) -> str:
        return "list_directory"

    @property
    def description(self) -> str:
        return "Return a sorted list of file and directory names inside a directory."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "path": {
                "type": "string",
                "description": "Path to the directory to list. Defaults to the current working directory.",
            }
        }

    def run(self, *, path: str = ".", **_: Any) -> ToolResult:
        try:
            entries = sorted(os.listdir(path))
            return self._ok(entries)
        except FileNotFoundError:
            return self._err(f"Directory not found: {path!r}")
        except NotADirectoryError:
            return self._err(f"Not a directory: {path!r}")
        except PermissionError:
            return self._err(f"Permission denied: {path!r}")
        except OSError as exc:
            return self._err(str(exc))
