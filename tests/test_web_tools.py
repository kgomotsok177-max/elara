"""Tests for WebFetchTool and WebPostTool using the 'responses' mock library."""

import json
import pytest

try:
    import responses as responses_lib
    HAS_RESPONSES = True
except ImportError:
    HAS_RESPONSES = False

pytestmark = pytest.mark.skipif(
    not HAS_RESPONSES, reason="'responses' package not installed"
)


@pytest.fixture(autouse=True)
def _activate_responses():
    with responses_lib.RequestsMock() as rsps:
        yield rsps


# --------------------------------------------------------------------------- #
# WebFetchTool                                                                 #
# --------------------------------------------------------------------------- #

class TestWebFetchTool:
    def test_successful_get(self, _activate_responses):
        from elara.tools.web_tools import WebFetchTool

        _activate_responses.add(
            responses_lib.GET,
            "https://example.com/data",
            body="Hello from server",
            status=200,
        )
        tool = WebFetchTool()
        result = tool.run(url="https://example.com/data")
        assert result.success
        assert "Hello from server" in result.output

    def test_http_error(self, _activate_responses):
        from elara.tools.web_tools import WebFetchTool

        _activate_responses.add(
            responses_lib.GET,
            "https://example.com/missing",
            status=404,
        )
        tool = WebFetchTool()
        result = tool.run(url="https://example.com/missing")
        assert not result.success

    def test_truncates_long_response(self, _activate_responses):
        from elara.tools.web_tools import WebFetchTool

        _activate_responses.add(
            responses_lib.GET,
            "https://example.com/big",
            body="x" * 20_000,
            status=200,
        )
        tool = WebFetchTool(max_chars=100)
        result = tool.run(url="https://example.com/big")
        assert result.success
        assert len(result.output) == 100

    def test_name(self):
        from elara.tools.web_tools import WebFetchTool
        assert WebFetchTool().name == "web_fetch"


# --------------------------------------------------------------------------- #
# WebPostTool                                                                  #
# --------------------------------------------------------------------------- #

class TestWebPostTool:
    def test_successful_post(self, _activate_responses):
        from elara.tools.web_tools import WebPostTool

        _activate_responses.add(
            responses_lib.POST,
            "https://api.example.com/endpoint",
            body='{"status": "ok"}',
            status=200,
        )
        tool = WebPostTool()
        result = tool.run(
            url="https://api.example.com/endpoint",
            payload={"key": "value"},
        )
        assert result.success
        assert "ok" in result.output

    def test_name(self):
        from elara.tools.web_tools import WebPostTool
        assert WebPostTool().name == "web_post"
