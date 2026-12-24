"""ClaudeWriter against the real SDK with a fake network: no request leaves the machine."""

import json
from collections.abc import Callable
from typing import Any

import anthropic
import httpx2
import pytest

from guest_rag.corpus.writer import ClaudeWriter, Completion, WriterError

KEY = "test-key-that-must-not-leak"


def make_writer(handler: Callable[[httpx2.Request], httpx2.Response]) -> ClaudeWriter:
    client = anthropic.Anthropic(
        api_key=KEY,
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)),
    )
    return ClaudeWriter(client, "claude-haiku-5-5")


def message(stop_reason: str = "end_turn", *content: dict[str, Any]) -> httpx2.Response:
    body = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": list(content) or [{"type": "text", "text": "Teksti"}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 12, "output_tokens": 34},
    }
    return httpx2.Response(200, json=body)


def test_returns_text_blocks_and_usage() -> None:
    requests: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        return message(
            "end_turn",
            {"type": "thinking", "thinking": "Mietin.", "signature": "x"},
            {"type": "text", "text": "Hei "},
            {"type": "text", "text": "vieras!"},
        )

    assert make_writer(handler).write("Ohjeet", "Tiedot") == Completion("Hei vieras!", 12, 34)
    assert len(requests) == 1
    assert requests[0]["model"] == "claude-haiku-5-5"
    assert requests[0]["system"] == "Ohjeet"
    assert requests[0]["messages"] == [{"role": "user", "content": "Tiedot"}]


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_unfinished_answer_raises(stop_reason: str) -> None:
    writer = make_writer(lambda _: message(stop_reason))
    with pytest.raises(WriterError, match=stop_reason):
        writer.write("Ohjeet", "Tiedot")


def test_connection_error_becomes_writer_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("no network", request=request)

    with pytest.raises(WriterError, match="APIConnectionError"):
        make_writer(handler).write("Ohjeet", "Tiedot")


def test_api_error_tells_the_reason_but_not_the_key() -> None:
    error = {"type": "error", "error": {"type": "authentication_error", "message": "invalid key"}}
    writer = make_writer(lambda _: httpx2.Response(401, json=error))
    with pytest.raises(WriterError, match=r"AuthenticationError.*invalid key") as caught:
        writer.write("Ohjeet", "Tiedot")
    assert KEY not in str(caught.value)
