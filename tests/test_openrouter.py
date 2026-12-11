import asyncio
import json

from backend.app.services import openrouter


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": json.dumps({"ok": True})}}]}


class FakeAsyncClient:
    def __init__(self, timeout, captured):
        self.timeout = timeout
        self.captured = captured

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, *, headers, json):
        self.captured.update({"url": url, "headers": headers, "payload": json})
        return FakeResponse()


def test_openrouter_works_without_a_guessed_site_url(monkeypatch):
    captured = {}
    monkeypatch.setattr(openrouter, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(openrouter, "OPENROUTER_MODEL", "test/model")
    monkeypatch.setattr(openrouter, "OPENROUTER_SITE_URL", "")
    monkeypatch.setattr(openrouter, "OPENROUTER_APP_NAME", "BriefThread")
    monkeypatch.setattr(
        openrouter.httpx,
        "AsyncClient",
        lambda timeout: FakeAsyncClient(timeout, captured),
    )

    result = asyncio.run(openrouter._complete_json("system", "user"))

    assert result == {"ok": True}
    assert "HTTP-Referer" not in captured["headers"]
    assert captured["headers"]["X-Title"] == "BriefThread"
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"


def test_openrouter_uses_referer_only_when_explicitly_configured(monkeypatch):
    captured = {}
    monkeypatch.setattr(openrouter, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(openrouter, "OPENROUTER_MODEL", "test/model")
    monkeypatch.setattr(openrouter, "OPENROUTER_SITE_URL", "https://example.test")
    monkeypatch.setattr(openrouter, "OPENROUTER_APP_NAME", "BriefThread")
    monkeypatch.setattr(
        openrouter.httpx,
        "AsyncClient",
        lambda timeout: FakeAsyncClient(timeout, captured),
    )

    asyncio.run(openrouter._complete_json("system", "user"))

    assert captured["headers"]["HTTP-Referer"] == "https://example.test"
