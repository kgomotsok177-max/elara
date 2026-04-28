# elara

**Elara** is a lightweight, model-agnostic Python framework for building agentic AI applications.  It ships a set of composable **tools** (file I/O, shell, HTTP, JSON) and a **ReAct-style Agent** that can orchestrate those tools to fulfil natural-language goals.

---

## Features

| Capability | Details |
|---|---|
| 🔧 **Built-in tools** | `read_file`, `write_file`, `list_directory`, `shell`, `web_fetch`, `web_post`, `json_query` |
| 🧩 **Extensible** | Subclass `Tool` to add any custom capability |
| 🤖 **Model-agnostic Agent** | Plug in any LLM via a `(messages) -> str` callable |
| 🗂️ **Tool Registry** | Named lookup, schema export (OpenAI function-calling compatible) |
| 💻 **CLI** | `elara tools list/show`, `elara run <tool>`, `elara chat` |

---

## Installation

```bash
pip install elara
```

For development:

```bash
git clone https://github.com/kgomotsok177-max/elara
cd elara
pip install -e ".[dev]"
```

---

## Quick start

### Use a tool directly

```python
from elara.tools.file_tools import ReadFileTool

tool = ReadFileTool()
result = tool.run(path="/etc/hostname")
if result.success:
    print(result.output)
else:
    print("Error:", result.error)
```

### Build a custom tool

```python
from elara.tools.base import Tool, ToolResult

class GreetTool(Tool):
    @property
    def name(self) -> str:
        return "greet"

    @property
    def description(self) -> str:
        return "Return a personalised greeting."

    def run(self, *, name: str = "world", **_) -> ToolResult:
        return self._ok(f"Hello, {name}!")
```

### Run an agent (with OpenAI)

```python
import openai
from elara import Agent
from elara.tools import default_registry

client = openai.OpenAI()

def model_fn(messages):
    resp = client.chat.completions.create(model="gpt-4o", messages=messages)
    return resp.choices[0].message.content

agent = Agent(registry=default_registry(), model_fn=model_fn)
result = agent.run("What files are in the current directory?")
print(result.answer)
```

---

## CLI

```bash
# List all available built-in tools
elara tools list

# Inspect a specific tool's schema
elara tools show read_file

# Call a tool directly
elara run shell --args '{"command": "echo hello"}'

# Query JSON
elara run json_query --args '{"json_str": "{\"x\": 42}", "path": "x"}'

# Interactive chat mode (requires a model backend)
elara chat
```

---

## Running tests

```bash
pytest
```

---

## Project layout

```
elara/
├── agent.py            # ReAct Agent
├── cli.py              # CLI entry point
└── tools/
    ├── base.py         # Tool / ToolResult base classes
    ├── registry.py     # ToolRegistry
    ├── file_tools.py   # ReadFileTool, WriteFileTool, ListDirectoryTool
    ├── shell_tool.py   # ShellTool
    ├── web_tools.py    # WebFetchTool, WebPostTool
    └── json_tools.py   # JsonQueryTool
tests/
    test_agent.py
    test_cli.py
    test_default_registry.py
    test_file_tools.py
    test_json_tools.py
    test_registry.py
    test_shell_tool.py
    test_tool_base.py
    test_web_tools.py
```

---

## License

MIT
