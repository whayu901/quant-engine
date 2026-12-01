"""Encrypt OAuth tokens at rest (Fernet, key derived from settings.secret_key)."""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from ...config import settings


def _fernet() -> Fernet:
    digest = hashlib.sha256(f"qual-engine:oauth-tokens:{settings.secret_key}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        return ""  # secret_key changed -> treated as "needs reconnect" by the caller
