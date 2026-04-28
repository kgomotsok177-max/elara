"""HTTP / web tools: fetch a URL, post JSON."""

from __future__ import annotations

from typing import Any

from elara.tools.base import Tool, ToolResult

_DEFAULT_TIMEOUT = 15
_DEFAULT_MAX_CHARS = 8000


class WebFetchTool(Tool):
    """Fetch the text content of a URL via HTTP GET."""

    def __init__(
        self,
        timeout: int = _DEFAULT_TIMEOUT,
        max_chars: int = _DEFAULT_MAX_CHARS,
    ) -> None:
        self._timeout = timeout
        self._max_chars = max_chars

    @property
    def name(self) -> str:
        return "web_fetch"

    @property
    def description(self) -> str:
        return "Fetch the content of a web page or HTTP endpoint via GET and return the response text."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "url": {
                "type": "string",
                "description": "The URL to fetch.",
            }
        }

    def run(self, *, url: str, **_: Any) -> ToolResult:
        try:
            import requests  # local import to keep the module importable without requests

            resp = requests.get(url, timeout=self._timeout)
            resp.raise_for_status()
            text = resp.text[: self._max_chars]
            return self._ok(text)
        except ImportError:
            return self._err(
                "The 'requests' package is required for WebFetchTool. "
                "Install it with: pip install requests"
            )
        except Exception as exc:  # requests errors
            return self._err(str(exc))


class WebPostTool(Tool):
    """Send a JSON POST request to a URL."""

    def __init__(self, timeout: int = _DEFAULT_TIMEOUT) -> None:
        self._timeout = timeout

    @property
    def name(self) -> str:
        return "web_post"

    @property
    def description(self) -> str:
        return "Send a JSON payload to a URL via HTTP POST and return the response text."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "url": {
                "type": "string",
                "description": "The URL to POST to.",
            },
            "payload": {
                "type": "object",
                "description": "A JSON-serialisable dict to send as the request body.",
            },
        }

    def run(self, *, url: str, payload: dict, **_: Any) -> ToolResult:
        try:
            import requests

            resp = requests.post(url, json=payload, timeout=self._timeout)
            resp.raise_for_status()
            return self._ok(resp.text)
        except ImportError:
            return self._err(
                "The 'requests' package is required for WebPostTool. "
                "Install it with: pip install requests"
            )
        except Exception as exc:
            return self._err(str(exc))
