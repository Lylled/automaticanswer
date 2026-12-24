"""The language model behind a small interface, so that tests can replace it."""

from dataclasses import dataclass
from typing import Protocol

import anthropic

MAX_TOKENS = 16000  # thinking and text together; a finished text uses far less


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int


class WriterError(Exception):
    """No usable text was produced. The message is safe to print."""


class TextWriter(Protocol):
    @property
    def model(self) -> str: ...

    def write(self, system: str, prompt: str) -> Completion: ...


class ClaudeWriter:
    """Writes with the Claude API. The SDK itself retries network errors and rate limits."""

    def __init__(self, client: anthropic.Anthropic, model: str) -> None:
        self._client = client
        self.model = model

    def write(self, system: str, prompt: str) -> Completion:
        """Return the model's answer. Raises WriterError if there is none or it was cut short."""
        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                output_config={"effort": "medium"},
                system=system,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.APIStatusError as e:
            # The server's message tells the reason (for example no credit) but never the key.
            raise WriterError(f"{type(e).__name__} ({e.status_code}): {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise WriterError(f"{type(e).__name__}: cannot reach the API") from e

        usage = response.usage
        if response.stop_reason != "end_turn":
            raise WriterError(
                f"unfinished answer: {response.stop_reason} ({usage.output_tokens} output tokens)"
            )
        # The answer may also have thinking blocks, which are not part of the text.
        text = "".join(block.text for block in response.content if block.type == "text")
        return Completion(text, usage.input_tokens, usage.output_tokens)
