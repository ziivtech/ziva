"""The one place that knows which model provider ZIVA uses.

Everything else asks for a `Model` and request settings here, so switching provider means
changing this file and the price table, nothing more.
"""

from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.providers.anthropic import AnthropicProvider

from app.config import Settings


class ModelNotConfiguredError(RuntimeError):
    """The model provider's key is missing, so no real model can be called."""


def build_model(settings: Settings) -> Model:
    key = settings.anthropic_api_key
    if key is None or not key.get_secret_value().strip():
        raise ModelNotConfiguredError("ANTHROPIC_API_KEY is not set in .env.")
    provider = AnthropicProvider(api_key=key.get_secret_value().strip())
    return AnthropicModel(settings.agent_model, provider=provider)


def request_settings(settings: Settings, *, max_tokens: int) -> AnthropicModelSettings:
    # Thinking is always on for current Claude models; effort controls its depth and the
    # model's default is "medium", so it is set explicitly rather than left implicit.
    return AnthropicModelSettings(max_tokens=max_tokens, anthropic_effort=settings.agent_effort)
