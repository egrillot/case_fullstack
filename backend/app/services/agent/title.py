"""Generate a short conversation title from the first user message.

A lightweight, tool-free LLM call (separate from the data-analysis agent) so a
brand-new conversation gets a meaningful sidebar label instead of the default
"New conversation". Lives in the agent package as it's a prompt/model concern.
"""

import os

from pydantic_ai import Agent

_TITLE_SYSTEM_PROMPT = (
    "You write very short, descriptive titles for a data-analysis chat. "
    "Given the user's first message, reply with a title of at most 6 words. "
    "No quotes, no trailing punctuation, no preamble — just the title."
)

# Default fallback if the model call fails or returns nothing usable.
DEFAULT_TITLE = "New conversation"
MAX_TITLE_LEN = 80


async def generate_title(first_message: str) -> str:
    """Return a concise title for a conversation, or a sensible fallback."""
    model = os.getenv("MODEL", "anthropic:claude-haiku-4-5-20251001")
    agent: Agent[None] = Agent(model=model, system_prompt=_TITLE_SYSTEM_PROMPT)
    try:
        result = await agent.run(first_message)
        title = (result.output or "").strip().strip('"').strip()
    except Exception as exc:  # noqa: BLE001 - titling is best effort
        print(f"[title] generation failed: {exc}")
        return DEFAULT_TITLE
    if not title:
        return DEFAULT_TITLE
    return title[:MAX_TITLE_LEN]
