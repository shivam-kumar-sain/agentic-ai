"""OpenAI-compatible provider serialization tests."""

from __future__ import annotations

import httpx

from src.llm.base import ChatMessage, ToolCall
from src.llm.openai_provider import OpenAICompatibleProvider


def test_serializes_gemini_thought_signature() -> None:
    message = ChatMessage(
        role="assistant",
        content="",
        tool_calls=[
            ToolCall(
                id="call-1",
                name="calculator",
                arguments={"expression": "1 + 1"},
                extra_content={"google": {"thought_signature": "sig-123"}},
            )
        ],
    )

    payload = OpenAICompatibleProvider._serialize_messages([message])

    assert payload[0]["tool_calls"][0]["extra_content"] == {
        "google": {"thought_signature": "sig-123"}
    }


def test_parses_gemini_thought_signature() -> None:
    message = {
        "tool_calls": [
            {
                "id": "call-1",
                "type": "function",
                "extra_content": {"google": {"thought_signature": "sig-123"}},
                "function": {
                    "name": "calculator",
                    "arguments": '{"expression": "1 + 1"}',
                },
            }
        ]
    }

    calls = OpenAICompatibleProvider._parse_tool_calls(message)

    assert len(calls) == 1
    assert calls[0].name == "calculator"
    assert calls[0].arguments == {"expression": "1 + 1"}
    assert calls[0].extra_content == {"google": {"thought_signature": "sig-123"}}


def test_retry_delay_uses_retry_after_header() -> None:
    response = httpx.Response(429, headers={"retry-after": "12"}, text="")

    assert OpenAICompatibleProvider._retry_delay(response, 0) == 12.0


def test_retry_delay_parses_gemini_hint() -> None:
    response = httpx.Response(
        429, text="Please retry in 32.567918859s."
    )

    assert OpenAICompatibleProvider._retry_delay(response, 0) == 32.567918859


def test_retry_delay_is_capped() -> None:
    response = httpx.Response(429, headers={"retry-after": "3600"}, text="")

    assert OpenAICompatibleProvider._retry_delay(response, 0) == 60.0
