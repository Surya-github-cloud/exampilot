"""API key storage: OS credential store (Windows Credential Manager), never a plain file."""
import logging
import os

import keyring
from keyring.errors import KeyringError

log = logging.getLogger(__name__)

SERVICE, ACCOUNT = "ExamPilotAI", "gemini_api_key"
_session_key = ""  # used only when no credential store works


def backend_available() -> bool:
    try:
        return keyring.get_keyring().priority > 0
    except Exception:  # backends may raise anything while probing
        return False


def get_api_key() -> tuple[str, str]:
    """Return (key, source). Source is 'environment', 'credential store', 'session' or ''."""
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = os.environ.get(var, "").strip()
        if value:
            return value, "environment"
    if _session_key:
        return _session_key, "session"
    if backend_available():
        try:
            value = keyring.get_password(SERVICE, ACCOUNT)
            if value:
                return value, "credential store"
        except KeyringError as exc:
            log.warning("Could not read the credential store: %s", type(exc).__name__)
    return "", ""


def set_api_key(key: str) -> str:
    """Save a key and return where it went."""
    global _session_key
    key = key.strip()
    if not key:
        raise ValueError("API key is empty.")
    if backend_available():
        try:
            keyring.set_password(SERVICE, ACCOUNT, key)
            _session_key = ""
            return "credential store"
        except KeyringError as exc:
            log.warning("Could not write the credential store: %s", type(exc).__name__)
    _session_key = key
    return "session"


def delete_api_key() -> None:
    global _session_key
    _session_key = ""
    if backend_available():
        try:
            keyring.delete_password(SERVICE, ACCOUNT)
        except keyring.errors.PasswordDeleteError:
            pass  # nothing was stored
