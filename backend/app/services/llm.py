"""Provider-neutral JSON completion interface used by BriefThread's analysis layer.

OpenRouter is the currently configured adapter. The analysis service depends only
on this stable complete_json contract, not on a specific provider's HTTP API.
"""
from typing import Protocol

from .openrouter import OpenRouterAdapter


class JSONCompletionAdapter(Protocol):
    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Return a JSON object for the supplied prompts."""
        ...


_adapter: JSONCompletionAdapter = OpenRouterAdapter()


async def complete_json(system_prompt: str, user_prompt: str) -> dict:
    return await _adapter.complete_json(system_prompt, user_prompt)
