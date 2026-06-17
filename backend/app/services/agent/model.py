"""Resolve the configured LLM model with credentials injected explicitly.

The API key comes from Settings (read from .env by pydantic-settings), not from
a global os.environ. For Anthropic models we build an AnthropicModel whose
provider carries the key; any other provider string is passed through unchanged
so pydantic-ai resolves it the usual way.
"""

from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.providers.anthropic import AnthropicProvider

from app.core.config import get_settings


def get_model() -> Model | str:
    """Return a configured Model (Anthropic, key injected) or a model string."""
    settings = get_settings()
    model = settings.model

    if model.startswith("anthropic:"):
        name = model.split(":", 1)[1]
        provider = (
            AnthropicProvider(api_key=settings.anthropic_api_key)
            if settings.anthropic_api_key
            else AnthropicProvider()  # falls back to ANTHROPIC_API_KEY in env
        )
        return AnthropicModel(name, provider=provider)

    # Non-Anthropic providers: let pydantic-ai resolve the string itself.
    return model
