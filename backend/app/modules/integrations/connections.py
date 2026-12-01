"""Token lifecycle for a stored connection: decrypt, refresh when (nearly) expired."""

from __future__ import annotations

from datetime import datetime, timedelta

from .crypto import decrypt, encrypt
from .models import OAuthConnection
from .providers.base import ProviderError, RecordingProvider, TokenSet
from .repository import ConnectionRepository

REFRESH_MARGIN = timedelta(seconds=60)


def store_tokens(repo: ConnectionRepository, user_id: str, provider: str, t: TokenSet,
                 existing: OAuthConnection | None = None) -> OAuthConnection:
    fields = dict(
        access_token_enc=encrypt(t.access_token),
        refresh_token_enc=encrypt(t.refresh_token) if t.refresh_token else
        (existing.refresh_token_enc if existing else None),
        expires_at=datetime.utcnow() + timedelta(seconds=t.expires_in) if t.expires_in else None,
    )
    if t.scopes:
        fields["scopes"] = t.scopes
    if t.account_email or not existing:
        fields["account_email"] = t.account_email
    if t.account_name or not existing:
        fields["account_name"] = t.account_name
    return repo.upsert(user_id, provider, **fields)


def valid_access_token(repo: ConnectionRepository, conn: OAuthConnection,
                       provider: RecordingProvider) -> str:
    """A usable access token, refreshing (and persisting the new tokens) if it is about to expire."""
    expired = conn.expires_at is not None and conn.expires_at - datetime.utcnow() < REFRESH_MARGIN
    if expired:
        refresh_token = decrypt(conn.refresh_token_enc) if conn.refresh_token_enc else ""
        if not refresh_token:
            raise ProviderError("reconnect", f"Your {provider.label} connection expired. Reconnect {provider.label}.")
        conn = store_tokens(repo, conn.user_id, conn.provider, provider.refresh(refresh_token), existing=conn)
    token = decrypt(conn.access_token_enc)
    if not token:
        raise ProviderError("reconnect", f"Your {provider.label} connection is no longer valid. Reconnect {provider.label}.")
    return token
