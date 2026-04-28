"""Elara Agent – orchestrates a set of tools to fulfil a goal.

The agent implements a simple *ReAct* (Reason + Act) loop:

1. **Think** – decide which tool (if any) to invoke next.
2. **Act**   – call the selected tool.
3. **Observe** – record the result.
4. Repeat until the agent produces a final answer or the step limit is reached.

By default Elara is *model-agnostic*: the ``think`` method accepts any callable
that maps a list of message dicts to a string response.  This makes it easy to
plug in OpenAI, Anthropic, a local LLM, or a simple rule-based function.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from elara.tools.base import Tool, ToolResult
from elara.tools.registry import ToolRegistry


# --------------------------------------------------------------------------- #
# Data types                                                                   #
# --------------------------------------------------------------------------- #

@dataclass
class Step:
    """One reasoning step performed by the agent."""

    thought: str = ""
    tool_name: str = ""
    tool_args: dict[str, Any] = field(default_factory=dict)
    observation: str = ""
    is_final: bool = False
    final_answer: str = ""


@dataclass
class AgentResult:
    """The final outcome of an :class:`Agent` run."""

    answer: str
    steps: list[Step] = field(default_factory=list)
    success: bool = True
    error: str = ""


# --------------------------------------------------------------------------- #
# Agent                                                                        #
# --------------------------------------------------------------------------- #

class Agent:
    """A ReAct-style agent that uses a registry of :class:`Tool` objects.

    Parameters
    ----------
    registry:
        The :class:`ToolRegistry` containing available tools.
    model_fn:
        A callable ``(messages: list[dict]) -> str`` that returns the
        model's response.  If *None*, the agent operates in *direct-tool*
        mode where the caller invokes tools manually via
        :meth:`run_tool`.
    max_steps:
        Maximum number of think/act/observe iterations before giving up.
    system_prompt:
        Optional system-level instructions prepended to every conversation.
    """

    _DEFAULT_SYSTEM = (
        "You are Elara, a helpful AI assistant with access to a set of tools.\n"
        "To use a tool, respond with a JSON block enclosed in ```tool ... ``` fences:\n\n"
        "```tool\n"
        '{{"name": "<tool_name>", "args": {{<key>: <value>, ...}}}}\n'
        "```\n\n"
        "When you have enough information to answer the user, respond with a plain "
        "text final answer (no tool fence).\n"
        "Available tools:\n{tool_schemas}"
    )

    def __init__(
        self,
        registry: ToolRegistry,
        model_fn: Callable[[list[dict]], str] | None = None,
        max_steps: int = 10,
        system_prompt: str | None = None,
    ) -> None:
        self.registry = registry
        self.model_fn = model_fn
        self.max_steps = max_steps
        self._system_prompt_template = system_prompt or self._DEFAULT_SYSTEM

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def run(self, goal: str) -> AgentResult:
        """Run the agent loop for the given *goal* and return an :class:`AgentResult`.

        Requires *model_fn* to be set.
        """
        if self.model_fn is None:
            raise RuntimeError(
                "model_fn is required to call Agent.run(). "
                "Provide a callable (messages: list[dict]) -> str."
            )

        tool_schemas_text = json.dumps(
            [t.schema() for t in self.registry], indent=2
        )
        system_message = self._system_prompt_template.format(
            tool_schemas=tool_schemas_text
        )

        messages: list[dict] = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": goal},
        ]

        steps: list[Step] = []

        for _ in range(self.max_steps):
            raw_response = self.model_fn(messages)
            step = self._parse_response(raw_response)
            steps.append(step)

            if step.is_final:
                return AgentResult(answer=step.final_answer, steps=steps)

            # Execute the tool
            result = self.run_tool(step.tool_name, **step.tool_args)
            step.observation = str(result)

            # Feed observation back into the conversation
            messages.append({"role": "assistant", "content": raw_response})
            messages.append(
                {
                    "role": "user",
                    "content": f"Observation: {step.observation}",
                }
            )

        return AgentResult(
            answer="",
            steps=steps,
            success=False,
            error=f"Reached maximum steps ({self.max_steps}) without a final answer.",
        )

    def run_tool(self, tool_name: str, **kwargs: Any) -> ToolResult:
        """Directly invoke a tool by name and return its :class:`ToolResult`."""
        try:
            tool = self.registry[tool_name]
        except KeyError as exc:
            return ToolResult(
                tool_name=tool_name,
                success=False,
                error=str(exc),
            )
        return tool.run(**kwargs)

    # ------------------------------------------------------------------ #
    # Internal helpers                                                     #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _parse_response(text: str) -> Step:
        """Parse a model response into a :class:`Step`.

        Looks for a ``````tool ... `````` fenced block containing JSON.
        If none is found the whole response is treated as a final answer.
        """
        pattern = re.compile(r"```tool\s*\n(.*?)\n```", re.DOTALL | re.IGNORECASE)
        match = pattern.search(text)

        if match is None:
            return Step(thought=text, is_final=True, final_answer=text)

        raw_json = match.group(1).strip()
        try:
            data = json.loads(raw_json)
            name = data.get("name", "")
            args = data.get("args", {})
            return Step(thought=text, tool_name=name, tool_args=args)
        except json.JSONDecodeError as exc:
            # Treat malformed JSON as a final answer with an error note
            return Step(
                thought=text,
                is_final=True,
                final_answer=f"[Parse error: {exc}] {text}",
            )

    def __repr__(self) -> str:
        return (
            f"<Agent registry={self.registry!r} "
            f"max_steps={self.max_steps} "
            f"has_model={'yes' if self.model_fn else 'no'}>"
        )
