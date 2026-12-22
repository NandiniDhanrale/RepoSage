"""Shared API dependencies: auth session, repository access checks."""

from __future__ import annotations

import time
from collections import defaultdict

import itsdangerous
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.models.repository import Repository, RepositoryMembership
from backend.app.models.user import User

_signer = None


def get_signer() -> itsdangerous.URLSafeSerializer:
    global _signer
    if _signer is None:
        _signer = itsdangerous.URLSafeSerializer(get_settings().secret_key, salt="reposage-session")
    return _signer


SESSION_COOKIE = "reposage_session"


def create_session_token(user_id: int) -> str:
    return get_signer().dumps({"user_id": user_id})


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Resolve the session cookie to a user. None means unauthenticated;
    endpoints that require a user call require_user instead."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        data = get_signer().loads(token)
    except itsdangerous.BadSignature:
        return None
    return db.get(User, data.get("user_id", 0))


def require_user(user: User | None = Depends(get_current_user)) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def get_authorized_repository(
    repo_id: int,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_current_user),
) -> Repository:
    """Repository-level access check: members only, unless demo mode."""
    repo = db.get(Repository, repo_id)
    if repo is None:
        raise HTTPException(status_code=404, detail="Repository not found")
    if get_settings().demo_mode:
        return repo
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    membership = db.get(RepositoryMembership, (user.id, repo_id))
    if membership is None:
        raise HTTPException(status_code=403, detail="No access to this repository")
    return repo


class RateLimiter:
    """Simple in-memory fixed-window rate limiter for API abuse protection.
    Single-process only; replace with Redis for multi-instance deployments."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> bool:
        now = time.monotonic()
        hits = [t for t in self._hits[key] if now - t < self.window]
        self._hits[key] = hits
        if len(hits) >= self.max_requests:
            return False
        hits.append(now)
        return True


rate_limiter = RateLimiter()
