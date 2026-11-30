"""Groq als Gehirn - GRATIS und extrem schnell (OpenAI-kompatibel).

Wie DeepSeek/OpenRouter (gleiche 'openai'-Bibliothek, gleiches Nachrichtenformat), nur:
  * Schluessel GROQ_API_KEY (von https://console.groq.com/keys), Adresse https://api.groq.com/openai/v1.
  * Sehr schnelle Modelle mit Werkzeug-Unterstuetzung, z.B. "llama-3.3-70b-versatile".
  * Gratis-Stufe ohne Kreditkarte; Grenzen pro Minute/Tag je Modell (siehe console.groq.com).
"""
from __future__ import annotations

from typing import Any

from ..logging_setup import get_logger
from .base import CONNECT_TIMEOUT, READ_TIMEOUT
from .deepseek_provider import DeepSeekProvider

logger = get_logger()

_INSTALL_HINT = (
    "Fuer Groq fehlt die Bibliothek 'openai'. Installiere sie mit:\n"
    "    pip install openai\n"
    "und trage deinen GROQ_API_KEY in die .env-Datei ein (Schluessel: https://console.groq.com/keys)."
)


class GroqProvider(DeepSeekProvider):
    name = "groq"
    label = "Groq"

    def _make_client(self) -> Any:
        try:
            from openai import OpenAI, Timeout
        except ImportError:
            return None
        key = self.config.groq_api_key
        if not key:
            return None
        return OpenAI(
            api_key=key,
            base_url=self.config.groq.base_url,
            timeout=Timeout(READ_TIMEOUT, connect=CONNECT_TIMEOUT),
            max_retries=3,
        )

    def _install_hint(self) -> str:
        return _INSTALL_HINT

    def _sees_images(self) -> bool:
        from ..modelle import sieht_bilder

        return sieht_bilder("groq", self.config.groq.model)

    def _think_level(self) -> str:
        return "aus"

    def _max_tokens(self, level: str) -> int:  # noqa: ARG002
        return max(int(self.config.groq.max_tokens or 0), 512)

    def _request_messages(self, thinking: bool) -> list[dict[str, Any]]:  # noqa: ARG002
        out = []
        for m in self.messages:
            if m.get("role") == "assistant" and "reasoning_content" in m:
                m = {k: v for k, v in m.items() if k != "reasoning_content"}
            out.append(m)
        return out

    def _turn_kwargs(self, level: str, tool_choice: str) -> dict[str, Any]:  # noqa: ARG002
        return {
            "model": self.config.groq.model,
            "messages": self._request_messages(False),
            "tools": self.registry.specs_openai(),
            "tool_choice": tool_choice,
            "max_tokens": self._max_tokens(level),
            "temperature": self.config.groq.temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
        }

    def _simple_kwargs(self, messages: list[dict[str, Any]], max_tokens: int) -> dict[str, Any]:
        return {"model": self.config.groq.model, "messages": messages,
                "max_tokens": max(max_tokens, 256), "stream": False,
                "temperature": self.config.groq.temperature}

    def _error_text(self, exc: Exception, stream: bool = False) -> str:
        from ..schluessel import friendly_error

        freundlich = friendly_error(exc, "groq")
        if freundlich:
            return f"\n[{freundlich}]"
        return super()._error_text(exc, stream)

    def _track_usage(self, usage, model=None):
        if not usage:
            return
        prompt = getattr(usage, 'prompt_tokens', 0) or 0
        details = getattr(usage, 'prompt_tokens_details', None)
        cached = (getattr(details, 'cached_tokens', 0) if details is not None else 0) or 0
        cached = min(int(cached), int(prompt))
        self._count(input_full=prompt - cached, cache_hit=cached,
                    output=getattr(usage, 'completion_tokens', 0) or 0, model=model)
