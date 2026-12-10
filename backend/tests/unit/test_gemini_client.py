"""Unit tests for the GoogleGenAIClient adapter and schema conversions."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors as genai_errors

from infinity.ai import gemini_client
from infinity.ai.gemini_client import (
    AIProviderError,
    GoogleGenAIClient,
    ToolResultTurn,
    _format_api_error,
    _to_genai_contents,
    _to_genai_tools,
)
from infinity.core.tools.system_tools import GetTimeTool

pytestmark = pytest.mark.unit


def test_tool_and_content_conversion_helpers() -> None:
    genai_tools = _to_genai_tools([GetTimeTool()])
    assert len(genai_tools) == 1
    decls = genai_tools[0].function_declarations or []
    assert len(decls) == 1
    assert decls[0].name == "get_time"
    assert _to_genai_tools([]) == []

    contents = _to_genai_contents(
        [
            "Hello",
            ToolResultTurn(results=[("get_time", {"success": True, "message": "It's 10:00 AM."})]),
        ]
    )
    assert len(contents) == 2
    assert contents[0].parts[0].text == "Hello"
    assert contents[1].parts[0].function_response.name == "get_time"


def test_format_api_error_messages() -> None:
    err_401 = genai_errors.APIError(401, {"error": {"message": "bad key"}})
    err_429 = genai_errors.APIError(429, {"error": {"message": "quota"}})
    err_404 = genai_errors.APIError(404, {"error": {"message": "missing"}})
    err_504 = genai_errors.APIError(504, {"error": {"message": "Deadline expired"}})
    err_500 = genai_errors.APIError(500, {"error": {"message": "server oops"}})

    p401 = _format_api_error(err_401)
    p429 = _format_api_error(err_429)
    p404 = _format_api_error(err_404, model="gemini-old")
    p504 = _format_api_error(err_504)
    p500 = _format_api_error(err_500)

    assert "API key" in str(p401)
    assert p401.retryable_with_next_key is True
    assert "rate limit" in str(p429).lower()
    assert p429.retryable_with_next_key is True
    assert "gemini-old" in str(p404)
    assert p404.retryable_with_next_key is False
    assert "504" in str(p504)
    assert p504.retryable_with_next_key is False
    assert "server oops" in str(p500)
    assert p500.retryable_with_next_key is False


def test_google_genai_client_generate_turn_and_ping(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    class _FakeModels:
        def list(self) -> list[Any]:
            return [
                SimpleNamespace(
                    name="models/gemini-3.6-flash",
                    display_name="Gemini 3.6 Flash",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-omni",
                    display_name="Gemini Omni",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-flash-native-audio",
                    display_name="Audio",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-flash-image",
                    display_name="Image",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/text-embedding-004",
                    display_name="Embedding",
                    supported_actions=["embedContent"],
                ),
            ]

        def generate_content(self, **kwargs: Any) -> Any:
            calls.append(kwargs)
            if kwargs.get("contents") == "Reply with OK.":
                return SimpleNamespace(text="OK", function_calls=[], candidates=[])
            return SimpleNamespace(
                text="Checking time.",
                function_calls=[SimpleNamespace(name="get_time", args={})],
                candidates=[SimpleNamespace(content={"role": "model"})],
            )

    class _FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs
            self.models = _FakeModels()
            self.closed = False

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(gemini_client.genai, "Client", _FakeClient)

    client = GoogleGenAIClient()
    turn = client.generate_turn(
        api_key="AIzaFakeKey123456",
        model="gemini-2.5-flash",
        system_instruction="Be concise.",
        turns=["What time is it?"],
        tools=[GetTimeTool()],
        temperature=0.1,
        timeout_s=15.0,
    )
    assert turn.text == "Checking time."
    assert len(turn.function_calls) == 1
    assert turn.function_calls[0].name == "get_time"
    assert (
        client.health_ping(api_key="AIzaFakeKey123456", model="gemini-3.6-flash", timeout_s=10.0)
        == "OK"
    )
    models = client.list_models(api_key="AIzaFakeKey123456", timeout_s=10.0)
    assert [m.id for m in models] == ["gemini-3.6-flash"]
    assert len(calls) == 2


def test_google_genai_client_wraps_transport_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    class _BrokenModels:
        def list(self) -> list[Any]:
            return [
                SimpleNamespace(
                    name="models/gemini-3.6-flash",
                    display_name="Gemini 3.6 Flash",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-omni",
                    display_name="Gemini Omni",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-flash-native-audio",
                    display_name="Audio",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/gemini-2.5-flash-image",
                    display_name="Image",
                    supported_actions=["generateContent"],
                ),
                SimpleNamespace(
                    name="models/text-embedding-004",
                    display_name="Embedding",
                    supported_actions=["embedContent"],
                ),
            ]

        def generate_content(self, **kwargs: Any) -> Any:
            del kwargs
            raise ConnectionError("network down")

    class _BrokenClient:
        def __init__(self, **kwargs: Any) -> None:
            del kwargs
            self.models = _BrokenModels()

        def close(self) -> None:
            return None

    monkeypatch.setattr(gemini_client.genai, "Client", _BrokenClient)

    client = GoogleGenAIClient()
    with pytest.raises(AIProviderError, match="Unable to reach Gemini"):
        client.generate_turn(
            api_key="AIzaFakeKey123456",
            model="gemini-2.5-flash",
            system_instruction="sys",
            turns=["hi"],
            tools=[],
            temperature=0.1,
            timeout_s=5.0,
        )
    with pytest.raises(AIProviderError, match="Unable to reach Gemini"):
        client.health_ping(api_key="AIzaFakeKey123456", model="gemini-2.5-flash", timeout_s=5.0)
