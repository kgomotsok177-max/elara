"""Elara tools package – public re-exports."""

from elara.tools.base import Tool, ToolResult
from elara.tools.file_tools import ListDirectoryTool, ReadFileTool, WriteFileTool
from elara.tools.json_tools import JsonQueryTool
from elara.tools.registry import ToolRegistry
from elara.tools.shell_tool import ShellTool
from elara.tools.web_tools import WebFetchTool, WebPostTool

__all__ = [
    "Tool",
    "ToolResult",
    "ToolRegistry",
    "ReadFileTool",
    "WriteFileTool",
    "ListDirectoryTool",
    "ShellTool",
    "WebFetchTool",
    "WebPostTool",
    "JsonQueryTool",
    "default_registry",
]


def default_registry() -> ToolRegistry:
    """Return a :class:`ToolRegistry` pre-loaded with all built-in tools."""
    return ToolRegistry(
        [
            ReadFileTool(),
            WriteFileTool(),
            ListDirectoryTool(),
            ShellTool(),
            WebFetchTool(),
            WebPostTool(),
            JsonQueryTool(),
        ]
    )
