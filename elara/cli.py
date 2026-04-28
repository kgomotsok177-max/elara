"""Elara command-line interface.

Usage examples::

    # List all available built-in tools
    elara tools list

    # Show the schema for a specific tool
    elara tools show read_file

    # Run a tool directly
    elara run read_file --args '{"path": "/etc/hostname"}'

    # Interactive REPL (requires ELARA_MODEL_FN env var or --model flag)
    elara chat
"""

from __future__ import annotations

import json
import sys
from typing import NoReturn


def _try_import_rich() -> bool:
    try:
        import rich  # noqa: F401
        return True
    except ImportError:
        return False


def _print_error(msg: str) -> None:
    if _try_import_rich():
        from rich.console import Console
        Console(stderr=True).print(f"[bold red]Error:[/bold red] {msg}")
    else:
        print(f"Error: {msg}", file=sys.stderr)


def _print(msg: str, markup: bool = True) -> None:
    if markup and _try_import_rich():
        from rich.console import Console
        Console().print(msg)
    else:
        # Strip basic rich markup
        import re
        clean = re.sub(r"\[/?[^\]]*\]", "", msg)
        print(clean)


def cmd_tools_list() -> None:
    """Print all registered built-in tools."""
    from elara.tools import default_registry

    registry = default_registry()
    _print("[bold cyan]Elara – Available Tools[/bold cyan]\n")
    for tool in sorted(registry, key=lambda t: t.name):
        _print(f"  [green]{tool.name:<20}[/green]  {tool.description}")


def cmd_tools_show(tool_name: str) -> None:
    """Print the full schema for *tool_name*."""
    from elara.tools import default_registry

    registry = default_registry()
    if tool_name not in registry:
        _print_error(f"Unknown tool: {tool_name!r}")
        sys.exit(1)
    tool = registry[tool_name]
    schema = json.dumps(tool.schema(), indent=2)
    _print(f"[bold]{tool.name}[/bold]\n{tool.description}\n")
    _print(schema, markup=False)


def cmd_run(tool_name: str, args_json: str) -> None:
    """Invoke *tool_name* with JSON *args_json* and print the result."""
    from elara.tools import default_registry

    registry = default_registry()
    if tool_name not in registry:
        _print_error(f"Unknown tool: {tool_name!r}")
        sys.exit(1)

    try:
        kwargs = json.loads(args_json)
    except json.JSONDecodeError as exc:
        _print_error(f"Invalid JSON args: {exc}")
        sys.exit(1)

    result = registry[tool_name].run(**kwargs)
    if result.success:
        output = result.output
        if isinstance(output, (dict, list)):
            print(json.dumps(output, indent=2))
        else:
            print(output)
    else:
        _print_error(result.error)
        sys.exit(1)


def cmd_chat() -> None:  # pragma: no cover
    """Start an interactive chat session (requires a model backend)."""
    _print(
        "[yellow]chat mode requires a model backend.[/yellow]\n"
        "Set the OPENAI_API_KEY environment variable and install the "
        "[italic]openai[/italic] package, then try again.\n\n"
        "Example integration:\n"
        "  from elara import Agent\n"
        "  from elara.tools import default_registry\n"
        "  import openai\n\n"
        "  client = openai.OpenAI()\n\n"
        "  def model_fn(messages):\n"
        '      resp = client.chat.completions.create(model="gpt-4o", messages=messages)\n'
        "      return resp.choices[0].message.content\n\n"
        "  agent = Agent(registry=default_registry(), model_fn=model_fn)\n"
        '  result = agent.run("What files are in the current directory?")\n'
        "  print(result.answer)\n"
    )


def _usage() -> NoReturn:
    print(
        "Usage:\n"
        "  elara tools list\n"
        "  elara tools show <tool_name>\n"
        "  elara run <tool_name> --args '<json>'\n"
        "  elara chat\n",
        file=sys.stderr,
    )
    sys.exit(1)


def main(argv: list[str] | None = None) -> None:
    """Entry point for the ``elara`` CLI."""
    import argparse

    parser = argparse.ArgumentParser(
        prog="elara",
        description="Elara – Agentic Tools CLI",
    )
    subparsers = parser.add_subparsers(dest="command")

    # tools sub-command
    tools_parser = subparsers.add_parser("tools", help="Manage / inspect tools")
    tools_sub = tools_parser.add_subparsers(dest="tools_command")
    tools_sub.add_parser("list", help="List all available tools")
    show_p = tools_sub.add_parser("show", help="Show schema for a tool")
    show_p.add_argument("tool_name", help="Name of the tool")

    # run sub-command
    run_p = subparsers.add_parser("run", help="Invoke a tool directly")
    run_p.add_argument("tool_name", help="Name of the tool to run")
    run_p.add_argument(
        "--args",
        default="{}",
        metavar="JSON",
        help="JSON object of keyword arguments (default: {})",
    )

    # chat sub-command
    subparsers.add_parser("chat", help="Start an interactive chat session")

    args = parser.parse_args(argv)

    if args.command == "tools":
        if args.tools_command == "list":
            cmd_tools_list()
        elif args.tools_command == "show":
            cmd_tools_show(args.tool_name)
        else:
            tools_parser.print_help()
    elif args.command == "run":
        cmd_run(args.tool_name, args.args)
    elif args.command == "chat":
        cmd_chat()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
