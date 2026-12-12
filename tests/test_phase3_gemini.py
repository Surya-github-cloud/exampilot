import asyncio

import pytest

from exampilot import secrets_store
from exampilot.ai import client
from exampilot.ai.runner import AsyncRunner


def call(server, **kwargs):
    options = dict(api_key="test-key-123", model="gemini-test", system="sys", prompt="hi",
                   base_url=server.url, timeout=15)
    options.update(kwargs)
    return asyncio.run(client.generate(**options))


def test_real_sdk_round_trip(fake_gemini):
    fake_gemini.text = '{"answer": "x"}'
    assert call(fake_gemini, schema={"type": "object"}) == '{"answer": "x"}'
    path, headers, body = fake_gemini.requests[0]
    assert path.endswith("models/gemini-test:generateContent")
    assert "test-key-123" not in path  # key travels in a header, not the URL
    assert body["generationConfig"]["responseMimeType"] == "application/json"


@pytest.mark.parametrize("status,words", [(403, "API key"), (404, "Model not found"),
                                          (429, "rate limit")])
def test_http_errors_become_readable(fake_gemini, status, words):
    fake_gemini.status = status
    with pytest.raises(client.AIError, match=words):
        call(fake_gemini)


def test_timeout_and_missing_key(fake_gemini):
    fake_gemini.delay = 2
    with pytest.raises(client.AIError, match="timed out"):
        call(fake_gemini, timeout=0.3)
    with pytest.raises(client.AIError, match="No Gemini API key"):
        call(fake_gemini, api_key="")


def test_runner_delivers_and_cancels(qtbot):
    runner = AsyncRunner()
    results = []
    runner.finished.connect(lambda i, value: results.append(value))

    async def answer(value, delay):
        await asyncio.sleep(delay)
        return value

    runner.submit(answer("stale", 5))
    runner.submit(answer("fresh", 0.01))  # replaces the slow one
    qtbot.waitUntil(lambda: results == ["fresh"])
    runner.submit(answer("never", 5))
    assert runner.cancel()
    runner.shutdown()
    assert results == ["fresh"]


def test_key_storage_priority(monkeypatch):
    assert secrets_store.get_api_key() == ("", "")
    assert secrets_store.set_api_key(" stored ") == "credential store"
    assert secrets_store.get_api_key() == ("stored", "credential store")
    monkeypatch.setenv("GEMINI_API_KEY", "from-env")
    assert secrets_store.get_api_key() == ("from-env", "environment")
    monkeypatch.delenv("GEMINI_API_KEY")
    secrets_store.delete_api_key()
    monkeypatch.setattr(secrets_store, "backend_available", lambda: False)
    assert secrets_store.set_api_key("temp") == "session"
    assert secrets_store.get_api_key() == ("temp", "session")
