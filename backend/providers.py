"""Provider adapters: orchestration depends on this interface, not a vendor SDK."""
from __future__ import annotations

from typing import Protocol
from openai import OpenAI


class ProviderError(Exception):
    """Safe-to-report provider failure."""


class ChatProvider(Protocol):
    name: str

    def complete(self, messages: list[dict[str, str]]) -> tuple[str, dict | None]: ...


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key: str, model: str, timeout: float = 45.0):
        self.client = OpenAI(api_key=api_key, timeout=timeout, max_retries=0)
        self.model = model

    def transcribe(self, audio: bytes, filename: str, content_type: str) -> str:
        """Transcribe explicitly approved audio; never persist the recording."""
        try:
            response = self.client.audio.transcriptions.create(
                model="gpt-4o-mini-transcribe",
                file=(filename, audio, content_type),
            )
            text = (getattr(response, "text", "") or "").strip()
            if not text:
                raise ProviderError("No speech was detected in that recording.")
            return text
        except ProviderError:
            raise
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            if status == 401:
                message = "OpenAI rejected the server credentials. Check the server configuration."
            elif status == 429:
                message = "OpenAI rate limit or account quota reached. Check API billing."
            elif status in (408, 504):
                message = "Speech recognition timed out. Your recording was not stored."
            else:
                message = "Speech recognition is temporarily unavailable. Your recording was not stored."
            raise ProviderError(message) from None

    def complete(self, messages: list[dict[str, str]]) -> tuple[str, dict | None]:
        try:
            response = self.client.responses.create(model=self.model, input=messages)
            answer = (response.output_text or "").strip()
            if not answer:
                raise ProviderError("The AI provider returned an empty response.")
            usage = getattr(response, "usage", None)
            usage_data = None
            if usage:
                usage_data = {
                    "input_tokens": getattr(usage, "input_tokens", None),
                    "output_tokens": getattr(usage, "output_tokens", None),
                }
            return answer, usage_data
        except ProviderError:
            raise
        except Exception as exc:
            # Do not include provider exception text: it may contain request details.
            status = getattr(exc, "status_code", None)
            if status == 401:
                message = "OpenAI rejected the server credentials. Check the server configuration."
            elif status == 429:
                message = "OpenAI rate limit or account quota reached. Try again later or check billing."
            elif status in (408, 504):
                message = "OpenAI timed out. Your message was not automatically sent to another provider."
            else:
                message = "OpenAI is temporarily unavailable. No automatic cloud fallback was attempted."
            raise ProviderError(message) from None


class MockProvider:
    """Deterministic provider used by tests; it never performs network requests."""
    name = "mock"

    def __init__(self, reply: str = "Mock response"):
        self.reply = reply
        self.last_messages: list[dict[str, str]] | None = None

    def complete(self, messages: list[dict[str, str]]) -> tuple[str, dict | None]:
        self.last_messages = messages
        return self.reply, {"input_tokens": 0, "output_tokens": 0}
