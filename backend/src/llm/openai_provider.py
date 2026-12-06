"""OpenAI-compatible chat completion provider.

Works against the OpenAI API and compatible gateways (Ollama, LM Studio,
OpenRouter, vLLM, Azure-compatible proxies) by changing ``LLM_BASE_URL``.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator
from typing import Any

import httpx

from src.core.config import Settings
from src.core.exceptions import LLMProviderError
from src.core.logging import get_logger
from src.llm.base import (
    BaseLLMProvider,
    ChatMessage,
    LLMResponse,
    LLMStreamChunk,
    LLMUsage,
    ToolCall,
)

logger = get_logger(__name__)

_RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class OpenAICompatibleProvider(BaseLLMProvider):
    provider_name = "openai"

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._api_key = settings.llm_api_key
        self._base_url = settings.llm_base_url.rstrip("/")
        self.default_model = settings.llm_model
        self._max_retries = settings.llm_max_retries
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(settings.llm_timeout_seconds)
        )
        self._owns_client = client is None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    @staticmethod
    def _serialize_messages(messages: list[ChatMessage]) -> list[dict[str, Any]]:
        serialized: list[dict[str, Any]] = []
        for message in messages:
            item: dict[str, Any] = {"role": message.role, "content": message.content}
            if message.name:
                item["name"] = message.name
            if message.tool_call_id:
                item["tool_call_id"] = message.tool_call_id
            if message.tool_calls:
                serialized_calls: list[dict[str, Any]] = []
                for call in message.tool_calls:
                    serialized_call: dict[str, Any] = {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": call.arguments_json(),
                        },
                    }
                    if call.extra_content:
                        serialized_call["extra_content"] = call.extra_content
                    serialized_calls.append(serialized_call)
                item["tool_calls"] = serialized_calls
            serialized.append(item)
        return serialized

    def _payload(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None,
        temperature: float | None,
        max_tokens: int | None,
        tools: list[dict[str, Any]] | None,
        stream: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model or self.default_model,
            "messages": self._serialize_messages(messages),
            "temperature": (
                temperature if temperature is not None else self._settings.llm_temperature
            ),
            "max_tokens": max_tokens or self._settings.llm_max_tokens,
            "stream": stream,
        }
        if stream:
            payload["stream_options"] = {"include_usage": True}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        if self._settings.llm_extra_body:
            payload.update(self._settings.llm_extra_body)
        return payload

    @staticmethod
    def _retry_delay(response: httpx.Response, attempt: int) -> float:
        """Honor provider rate-limit hints before falling back to backoff."""
        retry_after = response.headers.get("retry-after")
        if retry_after:
            try:
                return min(max(float(retry_after), 0.5), 60.0)
            except ValueError:
                pass
        match = re.search(r"retry in ([\d.]+)s", response.text, re.IGNORECASE)
        if match:
            return min(max(float(match.group(1)), 0.5), 60.0)
        return 0.5 * (2**attempt)

    @staticmethod
    def _parse_tool_calls(message: dict[str, Any]) -> list[ToolCall]:
        tool_calls: list[ToolCall] = []
        for call in message.get("tool_calls") or []:
            function = call.get("function", {})
            try:
                arguments = json.loads(function.get("arguments") or "{}")
            except json.JSONDecodeError:
                arguments = {}
            tool_calls.append(
                ToolCall(
                    id=str(call.get("id", "")),
                    name=str(function.get("name", "")),
                    arguments=arguments if isinstance(arguments, dict) else {},
                    extra_content=(
                        call.get("extra_content")
                        if isinstance(call.get("extra_content"), dict)
                        else None
                    ),
                )
            )
        return tool_calls

    @staticmethod
    def _parse_error_body(body: str) -> str:
        try:
            parsed = json.loads(body)
        except (json.JSONDecodeError, AttributeError):
            return "provider error"

        # Some OpenAI-compatible providers (e.g. Gemini) wrap the error in a
        # single-item list instead of returning an object.
        if isinstance(parsed, list) and parsed:
            parsed = parsed[0]
        if isinstance(parsed, dict):
            error = parsed.get("error")
            if isinstance(error, dict):
                return str(error.get("message", "provider error"))
            if error:
                return str(error)
            for key in ("message", "detail"):
                if parsed.get(key):
                    return str(parsed[key])
        return "provider error"

    async def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base_url}/chat/completions"
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.post(
                    url, json=payload, headers=self._headers()
                )
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                raise LLMProviderError("Unable to reach the language model provider") from exc

            if response.status_code in _RETRYABLE_STATUS and attempt < self._max_retries:
                delay = self._retry_delay(response, attempt)
                logger.warning(
                    "LLM provider returned %s; retrying in %.1fs",
                    response.status_code,
                    delay,
                )
                await asyncio.sleep(delay)
                continue
            if response.status_code >= 400:
                detail = self._parse_error_body(response.text)
                logger.warning(
                    "LLM provider returned %s: %s", response.status_code, detail
                )
                raise LLMProviderError(f"LLM provider error: {detail}")
            try:
                return response.json()
            except ValueError as exc:
                raise LLMProviderError("LLM provider returned invalid JSON") from exc
        raise LLMProviderError("LLM provider request failed") from last_error

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        payload = self._payload(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            tools=tools,
        )
        data = await self._request(payload)
        try:
            choice = data["choices"][0]
            message = choice.get("message", {})
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError("LLM provider returned an invalid response") from exc

        tool_calls = self._parse_tool_calls(message)

        usage_data = data.get("usage") or {}
        usage = LLMUsage(
            prompt_tokens=int(usage_data.get("prompt_tokens", 0) or 0),
            completion_tokens=int(usage_data.get("completion_tokens", 0) or 0),
        )
        return LLMResponse(
            content=message.get("content") or "",
            model=str(data.get("model", payload["model"])),
            usage=usage,
            tool_calls=tool_calls,
            finish_reason=str(choice.get("finish_reason", "stop")),
        )

    async def stream(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        payload = self._payload(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            tools=None,
            stream=True,
        )
        url = f"{self._base_url}/chat/completions"
        try:
            async with self._client.stream(
                "POST", url, json=payload, headers=self._headers()
            ) as response:
                if response.status_code >= 400:
                    body = (await response.aread()).decode("utf-8", errors="replace")
                    detail = self._parse_error_body(body)
                    raise LLMProviderError(f"LLM provider error: {detail}")
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line or line.startswith(":"):
                        continue
                    if not line.startswith("data:"):
                        continue
                    data = line.removeprefix("data:").strip()
                    if data == "[DONE]":
                        break
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    usage_data = event.get("usage")
                    usage = None
                    if usage_data:
                        usage = LLMUsage(
                            prompt_tokens=int(usage_data.get("prompt_tokens", 0) or 0),
                            completion_tokens=int(
                                usage_data.get("completion_tokens", 0) or 0
                            ),
                        )
                    choices = event.get("choices") or []
                    delta = ""
                    if choices:
                        delta = choices[0].get("delta", {}).get("content") or ""
                    if delta or usage:
                        yield LLMStreamChunk(delta=delta, usage=usage)
        except httpx.HTTPError as exc:
            raise LLMProviderError("Language model stream interrupted") from exc

    async def health(self) -> tuple[bool, str]:
        if self._settings.llm_provider == "openai" and not self._api_key:
            return False, "API key is not configured"
        return True, f"configured for {self._base_url}"

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()
