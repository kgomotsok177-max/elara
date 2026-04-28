"""Base classes for all Elara tools."""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    """Encapsulates the outcome of a single tool invocation."""

    tool_name: str
    success: bool
    output: Any = None
    error: str = ""

    def __str__(self) -> str:
        if self.success:
            return str(self.output)
        return f"[ERROR] {self.error}"


class Tool(abc.ABC):
    """Abstract base class for every Elara tool.

    Sub-classes must implement :meth:`name`, :meth:`description`, and
    :meth:`run`.  They may optionally override :meth:`parameters` to
    declare the JSON-schema of accepted keyword arguments.
    """

    # ------------------------------------------------------------------ #
    # Identity                                                             #
    # ------------------------------------------------------------------ #

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Unique, snake_case identifier for this tool."""

    @property
    @abc.abstractmethod
    def description(self) -> str:
        """Human-readable description shown to the agent / user."""

    @property
    def parameters(self) -> dict[str, Any]:
        """JSON-schema-style description of keyword arguments.

        Returns a mapping ``{param_name: {"type": ..., "description": ...}}``.
        Override in subclasses to expose typed parameters.
        """
        return {}

    # ------------------------------------------------------------------ #
    # Execution                                                            #
    # ------------------------------------------------------------------ #

    @abc.abstractmethod
    def run(self, **kwargs: Any) -> ToolResult:
        """Execute the tool and return a :class:`ToolResult`."""

    def __call__(self, **kwargs: Any) -> ToolResult:
        return self.run(**kwargs)

    # ------------------------------------------------------------------ #
    # Helpers                                                              #
    # ------------------------------------------------------------------ #

    def _ok(self, output: Any) -> ToolResult:
        return ToolResult(tool_name=self.name, success=True, output=output)

    def _err(self, message: str) -> ToolResult:
        return ToolResult(tool_name=self.name, success=False, error=message)

    # ------------------------------------------------------------------ #
    # Repr                                                                 #
    # ------------------------------------------------------------------ #

    def __repr__(self) -> str:
        return f"<Tool name={self.name!r}>"

    def schema(self) -> dict[str, Any]:
        """Return a compact schema dict (compatible with OpenAI function-calling)."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": self.parameters,
            },
        }
