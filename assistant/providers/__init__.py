"""Provider: austauschbare "Gehirne" (Claude, DeepSeek, Gemini, OpenAI oder Ollama).

build_provider() waehlt anhand der Konfiguration das aktive Gehirn.
"""
from __future__ import annotations

from ..config import Config
from ..tools import ToolContext, ToolRegistry
from .base import LLMProvider, Usage

__all__ = ["LLMProvider", "Usage", "build_provider"]


def build_provider(
    config: Config,
    system_prompt: str,
    registry: ToolRegistry,
    tool_ctx: ToolContext,
    client: object | None = None,
    provider_name: str | None = None,
) -> LLMProvider:
    """Baut das aktive Gehirn.

    provider_name (optional) erzwingt EIN bestimmtes Gehirn statt config.active_provider -
    gebraucht vom KI-Team-Modus (mehrere Gehirne gleichzeitig). Dafuer wird eine flache
    Kopie der Konfiguration mit gesetztem Gehirn gebaut, damit Modell, Schluessel und Preise
    des Mitglieds zusammenpassen; die Original-Konfiguration bleibt unveraendert.
    Ohne provider_name verhaelt sich die Funktion genau wie bisher (abwaertskompatibel).
    """
    if provider_name:
        gewuenscht = provider_name.strip().lower()
        if gewuenscht and gewuenscht != config.active_provider:
            import copy as _copy

            from ..config import ProviderSettings

            config = _copy.copy(config)
            config.provider = ProviderSettings(aktiv=gewuenscht)
    if config.active_provider == "ollama":
        from .ollama_provider import OllamaProvider

        return OllamaProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "gemini":
        from .gemini_provider import GeminiProvider

        return GeminiProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "openai":
        from .openai_provider import OpenAIProvider

        return OpenAIProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "abliteration":
        from .abliteration_provider import AbliterationProvider

        return AbliterationProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "venice":
        from .venice_provider import VeniceProvider

        return VeniceProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "openrouter":
        from .openrouter_provider import OpenrouterProvider

        return OpenrouterProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "groq":
        from .groq_provider import GroqProvider

        return GroqProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "mammouth":
        from .mammouth_provider import MammouthProvider

        return MammouthProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "grok":
        from .grok_provider import GrokProvider

        return GrokProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "nvidia":
        from .nvidia_provider import NvidiaProvider

        return NvidiaProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "ionos":
        from .ionos_provider import IonosProvider

        return IonosProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "strata":
        from .strata_provider import StrataProvider

        return StrataProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "nanogpt":
        from .nanogpt_provider import NanogptProvider

        return NanogptProvider(config, system_prompt, registry, tool_ctx, client=client)
    if config.active_provider == "deepseek":
        from .deepseek_provider import DeepSeekProvider

        return DeepSeekProvider(config, system_prompt, registry, tool_ctx, client=client)
    from .anthropic_provider import AnthropicProvider

    return AnthropicProvider(config, system_prompt, registry, tool_ctx, client=client)
