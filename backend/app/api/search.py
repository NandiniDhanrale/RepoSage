from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.app.api.deps import get_authorized_repository, rate_limiter
from backend.app.core.database import get_db
from backend.app.models.repository import Repository
from backend.app.schemas.search import (
    AskRequest,
    AskResponse,
    SearchRequest,
    SearchResponse,
)
from backend.app.services.search_service import ask_repository, search_repository

router = APIRouter(prefix="/repositories", tags=["search"])


@router.post("/{repo_id}/search", response_model=SearchResponse)
def search(
    repo_id: int,
    payload: SearchRequest,
    request: Request,
    repo: Repository = Depends(get_authorized_repository),
    db: Session = Depends(get_db),
):
    if not rate_limiter.check(f"search:{repo_id}"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    return search_repository(db, repo, payload.query, payload.method, payload.top_k)


@router.post("/{repo_id}/ask", response_model=AskResponse)
def ask(
    repo_id: int,
    payload: AskRequest,
    repo: Repository = Depends(get_authorized_repository),
    db: Session = Depends(get_db),
):
    if not rate_limiter.check(f"ask:{repo_id}"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    return ask_repository(db, repo, payload.question)
