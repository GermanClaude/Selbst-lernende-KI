"""Strata als Gehirn - eine LOKALE Inferenz-Engine (OpenAI-kompatibel), GRATIS und ohne Konto/Schluessel.

Wie Groq/DeepSeek (gleiche 'openai'-Bibliothek, gleiches Nachrichtenformat), nur:
  * KEIN API-Schluessel noetig - Strata laeuft auf deinem PC (api_key = Platzhalter "strata", wie Ollama).
  * Adresse standardmaessig http://127.0.0.1:8080/v1; Modell-IDs = Namen der geladenen Modelle.
  * Grosse MoE-Modelle laufen mit wenig VRAM (nur die aktiven Experten werden in die GPU gestreamt).
  * Strata selbst kann keine Werkzeuge/kein Gedaechtnis/keine PC-Steuerung - das macht alles Nova drumherum.
Gestartet wird Strata mit 'strata launch' (siehe https://github.com/Niko1221/Strata).
"""
from __future__ import annotations

from typing import Any

from ..logging_setup import get_logger
from .base import CONNECT_TIMEOUT, READ_TIMEOUT
from .deepseek_provider import DeepSeekProvider

logger = get_logger()

_INSTALL_HINT = (
    "Fuer Strata fehlt die Bibliothek 'openai'. Installiere sie mit:\n"
    "    pip install openai\n"
    "Strata selbst (die lokale Engine) brauchst du ohne Schluessel: installieren von "
    "https://github.com/Niko1221/Strata , dann im Terminal 'strata launch'. Nova verbindet sich dann mit "
    "http://127.0.0.1:8080/v1."
)


class StrataProvider(DeepSeekProvider):
    name = "strata"
    label = "Strata (lokal)"

    def _make_client(self) -> Any:
        try:
            from openai import OpenAI, Timeout
        except ImportError:
            return None
        # Kein Schluessel noetig: rein lokal reicht ein Platzhalter. Nur wenn Strata von aussen erreichbar
        # gemacht wurde, traegt der Nutzer ein Token ein.
        key = (self.config.strata.token or "").strip() or "strata"
        return OpenAI(
            api_key=key,
            base_url=self.config.strata.base_url,
            timeout=Timeout(READ_TIMEOUT, connect=CONNECT_TIMEOUT),
            max_retries=1,  # laeuft Strata nicht, schnell mit freundlicher Meldung abbrechen
        )

    def _install_hint(self) -> str:
        return _INSTALL_HINT

    def _sees_images(self) -> bool:
        from ..modelle import sieht_bilder

        return sieht_bilder("strata", self.config.strata.model)

    def _think_level(self) -> str:
        return "aus"

    def _max_tokens(self, level: str) -> int:  # noqa: ARG002
        return max(int(self.config.strata.max_tokens or 0), 512)

    def _request_messages(self, thinking: bool) -> list[dict[str, Any]]:  # noqa: ARG002
        out = []
        for m in self.messages:
            if m.get("role") == "assistant" and "reasoning_content" in m:
                m = {k: v for k, v in m.items() if k != "reasoning_content"}
            out.append(m)
        return out

    def _turn_kwargs(self, level: str, tool_choice: str) -> dict[str, Any]:  # noqa: ARG002
        return {
            "model": self.config.strata.model,
            "messages": self._request_messages(False),
            "tools": self.registry.specs_openai(),
            "tool_choice": tool_choice,
            "max_tokens": self._max_tokens(level),
            "temperature": self.config.strata.temperature,
            "top_p": 0.95,   # kleine/lokale Modelle liefern mit top_p sauberer (Auftrag 2: Sampling)
            "stream": True,
            "stream_options": {"include_usage": True},
        }

    def _simple_kwargs(self, messages: list[dict[str, Any]], max_tokens: int) -> dict[str, Any]:
        return {"model": self.config.strata.model, "messages": messages,
                "max_tokens": max(max_tokens, 256), "stream": False,
                "temperature": self.config.strata.temperature, "top_p": 0.95}

    def _error_text(self, exc: Exception, stream: bool = False) -> str:
        # Haeufigster Fall: Strata laeuft nicht -> Verbindung abgelehnt. Freundlich erklaeren.
        s = str(exc).lower()
        if any(w in s for w in ("connection", "connect", "refused", "max retries", "10061", "timed out",
                                "timeout", "newconnectionerror")):
            return ("\n[Strata scheint gerade nicht zu laufen. Starte es im Terminal mit 'strata launch' "
                    f"(Adresse {self.config.strata.base_url}). Installieren: "
                    "https://github.com/Niko1221/Strata - kostenlos, kein Schluessel.]")
        from ..schluessel import friendly_error

        freundlich = friendly_error(exc, "strata")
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
