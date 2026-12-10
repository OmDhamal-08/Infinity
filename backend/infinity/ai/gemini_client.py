"""Google Gen AI SDK adapter isolating Gemini protocol types from core orchestration."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from infinity.ai.schemas import AIModelInfo
from infinity.core.tool_registry import Tool

logger = logging.getLogger("infinity.ai.gemini_client")


class AIProviderError(RuntimeError):
    """Normalized error raised when Gemini cannot fulfill a request."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable_with_next_key: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable_with_next_key = retryable_with_next_key


@dataclass(frozen=True)
class ProviderFunctionCall:
    """Single function call requested by the model."""

    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderTurn:
    """Normalized response from one Gemini generation turn."""

    text: str = ""
    function_calls: list[ProviderFunctionCall] = field(default_factory=list)
    raw_model_content: Any = None


@dataclass(frozen=True)
class ToolResultTurn:
    """Tool execution outcomes sent back to Gemini as function responses."""

    results: list[tuple[str, dict[str, Any]]]


class GeminiProvider(Protocol):
    """Protocol for calling Gemini so unit and API tests can inject a deterministic stub."""

    def generate_turn(
        self,
        *,
        api_key: str,
        model: str,
        system_instruction: str,
        turns: list[Any],
        tools: list[Tool],
        temperature: float,
        timeout_s: float,
    ) -> ProviderTurn: ...

    def health_ping(
        self,
        *,
        api_key: str,
        model: str,
        timeout_s: float,
    ) -> str: ...

    def list_models(
        self,
        *,
        api_key: str,
        timeout_s: float,
    ) -> list[AIModelInfo]: ...


def _to_genai_tools(tools: list[Tool]) -> list[types.Tool]:
    declarations = [
        types.FunctionDeclaration(
            name=tool.name,
            description=tool.description,
            parameters_json_schema=tool.params_model.model_json_schema(),
        )
        for tool in tools
    ]
    return [types.Tool(function_declarations=declarations)] if declarations else []


def _to_genai_contents(turns: list[Any]) -> list[Any]:
    contents: list[Any] = []
    for turn in turns:
        if isinstance(turn, str):
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text=turn)]))
        elif isinstance(turn, ToolResultTurn):
            parts = [
                types.Part.from_function_response(name=name, response=payload)
                for name, payload in turn.results
            ]
            contents.append(types.Content(role="user", parts=parts))
        elif turn is not None:
            contents.append(turn)
    return contents


def _format_api_error(
    exc: genai_errors.APIError,
    *,
    model: str | None = None,
) -> AIProviderError:
    code = getattr(exc, "code", None)
    status_code = int(code) if isinstance(code, int) else None
    if status_code in {401, 403}:
        return AIProviderError(
            "Gemini rejected the API key. Check your key in Settings -> AI Assistant.",
            status_code=status_code,
            retryable_with_next_key=True,
        )
    if status_code == 429:
        return AIProviderError(
            "Gemini rate limit or quota reached. Please try again shortly.",
            status_code=429,
            retryable_with_next_key=True,
        )
    if status_code == 404:
        label = f" '{model}'" if model else ""
        return AIProviderError(
            f"Gemini model{label} was not found. "
            "Refresh models in Settings -> AI Assistant to choose an available model.",
            status_code=404,
            retryable_with_next_key=False,
        )
    if status_code == 504:
        return AIProviderError(
            "Gemini timed out on the server (504). Try a faster Flash model or retry.",
            status_code=504,
            retryable_with_next_key=False,
        )
    message = getattr(exc, "message", None) or str(exc)
    return AIProviderError(
        f"Gemini request failed: {message}",
        status_code=status_code,
        retryable_with_next_key=False,
    )


class GoogleGenAIClient:
    """Production GeminiProvider backed by the official google-genai SDK."""

    def generate_turn(
        self,
        *,
        api_key: str,
        model: str,
        system_instruction: str,
        turns: list[Any],
        tools: list[Tool],
        temperature: float,
        timeout_s: float,
    ) -> ProviderTurn:
        timeout_ms = max(1000, int(timeout_s * 1000))
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        genai_tools = _to_genai_tools(tools)
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=genai_tools if genai_tools else None,
            temperature=temperature,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        try:
            response = client.models.generate_content(
                model=model,
                contents=_to_genai_contents(turns),
                config=config,
            )
        except genai_errors.APIError as exc:
            logger.warning("Gemini API error (code=%s).", getattr(exc, "code", None))
            raise _format_api_error(exc, model=model) from exc
        except Exception as exc:
            logger.warning("Gemini transport error: %s", type(exc).__name__)
            raise AIProviderError(
                "Unable to reach Gemini right now. Check your internet connection."
            ) from exc
        finally:
            client.close()

        calls: list[ProviderFunctionCall] = []
        for fc in response.function_calls or []:
            if fc.name:
                calls.append(ProviderFunctionCall(name=fc.name, args=dict(fc.args or {})))

        raw_content = None
        if response.candidates:
            raw_content = response.candidates[0].content

        text = (response.text or "").strip()
        return ProviderTurn(text=text, function_calls=calls, raw_model_content=raw_content)

    def health_ping(
        self,
        *,
        api_key: str,
        model: str,
        timeout_s: float,
    ) -> str:
        timeout_ms = max(1000, int(timeout_s * 1000))
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        try:
            response = client.models.generate_content(
                model=model,
                contents="Reply with OK.",
                config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=16),
            )
        except genai_errors.APIError as exc:
            raise _format_api_error(exc, model=model) from exc
        except Exception as exc:
            raise AIProviderError(
                "Unable to reach Gemini. Check your internet connection."
            ) from exc
        finally:
            client.close()

        reply = (response.text or "").strip()
        return reply or "OK"

    def list_models(
        self,
        *,
        api_key: str,
        timeout_s: float,
    ) -> list[AIModelInfo]:
        timeout_ms = max(1000, int(timeout_s * 1000))
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        try:
            raw_models = list(client.models.list())
        except genai_errors.APIError as exc:
            raise _format_api_error(exc) from exc
        except Exception as exc:
            raise AIProviderError(
                "Unable to list Gemini models. Check your internet connection."
            ) from exc
        finally:
            client.close()

        return filter_compatible_models(raw_models)


_INCOMPATIBLE_MODEL_TOKENS = (
    "embedding",
    "imagen",
    "veo",
    "aqa",
    "tts",
    "audio",
    "live",
    "image",
    "robotics",
    "computer-use",
    "deep-research",
    "omni",
    "customtools",
    "learnlm",
    "nano",
)


def filter_compatible_models(raw_models: list[Any]) -> list[AIModelInfo]:
    """Keep only Gemini text/tool-calling assistant models compatible with generateContent."""
    discovered: list[AIModelInfo] = []
    seen: set[str] = set()
    for item in raw_models:
        raw_name = getattr(item, "name", None) or ""
        model_id = str(raw_name).removeprefix("models/").strip()
        lowered = model_id.lower()
        if not model_id or lowered in seen or "gemini" not in lowered:
            continue
        if any(tok in lowered for tok in _INCOMPATIBLE_MODEL_TOKENS):
            continue
        actions = getattr(item, "supported_actions", None) or []
        if "generateContent" not in actions:
            continue
        seen.add(lowered)
        display = (getattr(item, "display_name", None) or model_id).strip()
        discovered.append(AIModelInfo(id=model_id, display_name=display))

    discovered.sort(key=lambda m: m.id, reverse=True)
    return discovered
