import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Every test gets its own data folder and no real API key."""
    monkeypatch.setenv("EXAMPILOT_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    return tmp_path / "home"


class MemoryKeyring:
    priority = 1

    def __init__(self):
        self.data = {}


@pytest.fixture(autouse=True)
def memory_keyring(monkeypatch):
    """Never touch the real credential store from tests."""
    from exampilot import secrets_store

    store = MemoryKeyring()
    monkeypatch.setattr(secrets_store, "_session_key", "")
    monkeypatch.setattr(secrets_store, "backend_available", lambda: True)
    monkeypatch.setattr(secrets_store.keyring, "set_password",
                        lambda s, a, v: store.data.__setitem__((s, a), v))
    monkeypatch.setattr(secrets_store.keyring, "get_password", lambda s, a: store.data.get((s, a)))
    monkeypatch.setattr(secrets_store.keyring, "delete_password",
                        lambda s, a: store.data.pop((s, a), None))
    return store


@pytest.fixture
def fake_gemini(monkeypatch):
    from fake_gemini import FakeGemini

    for var in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
    server = FakeGemini()
    yield server
    server.close()
