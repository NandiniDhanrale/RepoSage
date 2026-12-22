"""GitHub OAuth + webhook signature verification."""

from __future__ import annotations

import hashlib
import hmac

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.core.config import get_settings

_bearer = HTTPBearer(auto_error=False)

AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
TOKEN_URL = "https://github.com/login/oauth/access_token"
USER_URL = "https://api.github.com/user"


def verify_webhook_signature(body: bytes, signature_header: str | None) -> bool:
    """Constant-time HMAC-SHA256 check of X-Hub-Signature-256."""
    settings = get_settings()
    if not settings.github_webhook_secret:
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(
        settings.github_webhook_secret.encode(), body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.removeprefix("sha256="))


def build_authorize_url(state: str) -> str:
    settings = get_settings()
    return (
        f"{AUTHORIZE_URL}?client_id={settings.github_client_id}"
        f"&scope=read:user%20repo&state={state}"
    )


def exchange_code(code: str) -> str:
    """Exchange an OAuth code for a user access token."""
    settings = get_settings()
    resp = httpx.post(
        TOKEN_URL,
        data={
            "client_id": settings.github_client_id,
            "client_secret": settings.github_client_secret,
            "code": code,
        },
        headers={"Accept": "application/json"},
        timeout=20.0,
    )
    resp.raise_for_status()
    token = resp.json().get("access_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="OAuth exchange failed"
        )
    return token


def fetch_github_user(token: str) -> dict:
    resp = httpx.get(
        USER_URL,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        timeout=20.0,
    )
    resp.raise_for_status()
    return resp.json()


def get_current_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    """Minimal bearer-token guard for mutating endpoints."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )
    return credentials.credentials
