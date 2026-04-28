"""Central registry that maps tool names to :class:`Tool` instances."""

from __future__ import annotations

from typing import Iterable, Iterator

from elara.tools.base import Tool


class ToolRegistry:
    """A simple name → tool mapping.

    Usage::

        registry = ToolRegistry()
        registry.register(MyTool())

        tool = registry["my_tool"]
        result = tool.run(arg="value")
    """

    def __init__(self, tools: Iterable[Tool] | None = None) -> None:
        self._tools: dict[str, Tool] = {}
        for t in tools or []:
            self.register(t)

    # ------------------------------------------------------------------ #
    # Mutation                                                             #
    # ------------------------------------------------------------------ #

    def register(self, tool: Tool) -> None:
        """Add *tool* to the registry (replaces any existing entry)."""
        if not isinstance(tool, Tool):
            raise TypeError(f"Expected a Tool instance, got {type(tool)!r}")
        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        """Remove the tool with the given *name* (no-op if absent)."""
        self._tools.pop(name, None)

    # ------------------------------------------------------------------ #
    # Access                                                               #
    # ------------------------------------------------------------------ #

    def get(self, name: str) -> Tool | None:
        """Return the tool with *name*, or ``None`` if not found."""
        return self._tools.get(name)

    def __getitem__(self, name: str) -> Tool:
        try:
            return self._tools[name]
        except KeyError:
            available = ", ".join(sorted(self._tools))
            raise KeyError(
                f"Tool {name!r} not found. Available tools: {available}"
            ) from None

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __iter__(self) -> Iterator[Tool]:
        return iter(self._tools.values())

    def __len__(self) -> int:
        return len(self._tools)

    # ------------------------------------------------------------------ #
    # Repr                                                                 #
    # ------------------------------------------------------------------ #

    def __repr__(self) -> str:
        names = ", ".join(sorted(self._tools))
        return f"<ToolRegistry tools=[{names}]>"

    def schemas(self) -> list[dict]:
        """Return a list of schema dicts for all registered tools."""
        return [t.schema() for t in self._tools.values()]
