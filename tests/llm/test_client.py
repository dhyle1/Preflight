import sys
from types import SimpleNamespace
from unittest.mock import Mock

import anthropic
import httpx2
import pytest

from preflight.llm.client import MODEL, ExplainError, explain
from preflight.llm.prompt import SYSTEM_PROMPT


def _response(*texts, stop_reason="end_turn"):
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="thinking", thinking="")]
        + [SimpleNamespace(type="text", text=text) for text in texts],
    )


def _client(response=None, error=None):
    client = Mock()
    client.messages.create.return_value = response
    client.messages.create.side_effect = error
    return client


def _status_error(cls, status_code):
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls(
        "error message",
        response=httpx2.Response(status_code, request=request),
        body=None,
    )


def test_explain_sends_prompt_and_returns_text():
    client = _client(_response("First part. ", "Second part.\n"))

    result = explain("the results", client=client)

    assert result == "First part. Second part."
    kwargs = client.messages.create.call_args.kwargs
    assert kwargs["model"] == MODEL
    assert kwargs["system"] == SYSTEM_PROMPT
    assert kwargs["messages"] == [{"role": "user", "content": "the results"}]


def test_explain_refusal():
    client = _client(_response(stop_reason="refusal"))

    with pytest.raises(ExplainError, match="declined"):
        explain("the results", client=client)


def test_explain_empty_answer():
    client = _client(_response("  "))

    with pytest.raises(ExplainError, match="empty"):
        explain("the results", client=client)


def test_explain_rejected_key():
    client = _client(error=_status_error(anthropic.AuthenticationError, 401))

    with pytest.raises(ExplainError, match="rejected"):
        explain("the results", client=client)


def test_explain_rate_limited():
    client = _client(error=_status_error(anthropic.RateLimitError, 429))

    with pytest.raises(ExplainError, match="Rate limited"):
        explain("the results", client=client)


def test_explain_other_api_error():
    client = _client(error=_status_error(anthropic.InternalServerError, 500))

    with pytest.raises(ExplainError, match=r"\(500\)"):
        explain("the results", client=client)


def test_explain_connection_error():
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    client = _client(error=anthropic.APIConnectionError(request=request))

    with pytest.raises(ExplainError, match="Could not reach"):
        explain("the results", client=client)


def test_explain_without_credentials(monkeypatch):
    monkeypatch.setattr(
        anthropic,
        "Anthropic",
        Mock(return_value=Mock(api_key=None, auth_token=None, credentials=None)),
    )

    with pytest.raises(ExplainError, match="ANTHROPIC_API_KEY"):
        explain("the results")


def test_explain_without_anthropic_installed(monkeypatch):
    monkeypatch.setitem(sys.modules, "anthropic", None)

    with pytest.raises(ExplainError, match=r"\.\[llm\]"):
        explain("the results")
