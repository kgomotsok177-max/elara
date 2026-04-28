"""JSON query tool – extract values from a JSON document via dot-path."""

from __future__ import annotations

import json
from typing import Any

from elara.tools.base import Tool, ToolResult


class JsonQueryTool(Tool):
    """Query a JSON string with a simple dot-separated key path.

    Example::

        tool.run(json_str='{"a": {"b": 42}}', path="a.b")
        # → ToolResult(success=True, output=42)
    """

    @property
    def name(self) -> str:
        return "json_query"

    @property
    def description(self) -> str:
        return (
            "Parse a JSON string and extract a value at a dot-separated key path "
            '(e.g. "results.0.title").'
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "json_str": {
                "type": "string",
                "description": "A valid JSON string to query.",
            },
            "path": {
                "type": "string",
                "description": (
                    "Dot-separated path to the desired value, e.g. 'user.address.city'. "
                    "Use numeric strings to index into arrays, e.g. 'items.0.name'."
                ),
            },
        }

    def run(self, *, json_str: str, path: str, **_: Any) -> ToolResult:
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as exc:
            return self._err(f"Invalid JSON: {exc}")

        current: Any = data
        for key in path.split("."):
            try:
                if isinstance(current, list):
                    current = current[int(key)]
                elif isinstance(current, dict):
                    current = current[key]
                else:
                    return self._err(
                        f"Cannot index into {type(current).__name__!r} with key {key!r}"
                    )
            except (KeyError, IndexError, ValueError) as exc:
                return self._err(f"Path traversal failed at {key!r}: {exc}")

        return self._ok(current)
