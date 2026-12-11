import json
import httpx
from ..config import OPENROUTER_API_KEY, OPENROUTER_MODEL, OPENROUTER_SITE_URL, OPENROUTER_APP_NAME

class AIProviderError(Exception):
    pass

async def _complete_json(system_prompt: str, user_prompt: str) -> dict:
    if not OPENROUTER_API_KEY:
        raise AIProviderError("OpenRouter is not configured. Add OPENROUTER_API_KEY to your server .env file.")
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    # OpenRouter accepts these discovery headers as optional metadata. Do not
    # send a guessed localhost or stale deployment URL when none is configured.
    if OPENROUTER_SITE_URL:
        headers["HTTP-Referer"] = OPENROUTER_SITE_URL
    if OPENROUTER_APP_NAME:
        headers["X-Title"] = OPENROUTER_APP_NAME
    payload = {
        "model": OPENROUTER_MODEL,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=75.0) as client:
            response = await client.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload)
            response.raise_for_status()
            body = response.json()
            content = body["choices"][0]["message"]["content"]
            return json.loads(content)
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500]
        raise AIProviderError(f"OpenRouter returned HTTP {exc.response.status_code}: {detail}") from exc
    except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError, TypeError) as exc:
        raise AIProviderError(f"Could not complete a valid OpenRouter response: {exc}") from exc


class OpenRouterAdapter:
    """Concrete provider adapter implementing BriefThread's JSON completion contract."""

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
        return await _complete_json(system_prompt, user_prompt)
