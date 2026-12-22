import secrets

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import (
    SESSION_COOKIE,
    create_session_token,
    get_current_user,
)
from backend.app.auth.github import build_authorize_url, exchange_code, fetch_github_user
from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.models.user import User

router = APIRouter(prefix="/auth", tags=["auth"])

# OAuth state tokens are process-local in this scaffold; move to Redis for
# multi-instance deployments.
_pending_states: set[str] = set()


@router.get("/github")
def github_login():
    """Redirect to GitHub OAuth."""
    state = secrets.token_urlsafe(16)
    _pending_states.add(state)
    return RedirectResponse(build_authorize_url(state))


@router.get("/github/callback")
def github_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
):
    if state not in _pending_states:
        raise HTTPException(status_code=401, detail="Invalid OAuth state")
    _pending_states.discard(state)

    token = exchange_code(code)
    gh_user = fetch_github_user(token)

    user = db.execute(
        select(User).where(User.github_user_id == gh_user["id"])
    ).scalar_one_or_none()
    if user is None:
        user = User(
            github_user_id=gh_user["id"],
            username=gh_user.get("login", ""),
            avatar_url=gh_user.get("avatar_url", ""),
        )
        db.add(user)
        db.flush()

    # Secure HTTP-only cookie; the GitHub token itself is never exposed
    # to the frontend.
    settings = get_settings()
    redirect = RedirectResponse(f"{settings.frontend_url}/")
    redirect.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id),
        httponly=True,
        secure=settings.environment == "production",
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return redirect


@router.get("/me")
def me(user: User | None = Depends(get_current_user)):
    if user is None:
        if get_settings().demo_mode:
            return {"username": "demo", "demo_mode": True}
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"id": user.id, "username": user.username, "avatar_url": user.avatar_url}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"status": "logged_out"}


@router.get("/demo")
def demo_login(response: Response):
    """Clearly labeled local demo mode — no GitHub credentials needed."""
    if not get_settings().demo_mode:
        raise HTTPException(status_code=404, detail="Demo mode is not enabled")
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(0),  # user id 0 = demo user, no GitHub identity
        httponly=True,
        samesite="lax",
    )
    return {"status": "demo_session_started", "demo_mode": True}
