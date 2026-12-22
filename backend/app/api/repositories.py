from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_authorized_repository
from backend.app.core.database import get_db
from backend.app.models.code_chunk import CodeChunk
from backend.app.models.repository import Repository
from backend.app.models.repository_file import RepositoryFile
from backend.app.schemas.common import Page
from backend.app.schemas.repository import (
    IndexingStatusOut,
    RepositoryCreate,
    RepositoryOut,
    RepositoryOverview,
)
from backend.app.services.repository_intelligence import build_overview

router = APIRouter(prefix="/repositories", tags=["repositories"])


@router.get("", response_model=Page[RepositoryOut])
def list_repositories(
    limit: int = 50, offset: int = 0, db: Session = Depends(get_db)
):
    total = db.execute(select(func.count(Repository.id))).scalar_one()
    items = list(
        db.execute(
            select(Repository).order_by(Repository.id).limit(limit).offset(offset)
        ).scalars()
    )
    return Page(
        items=[RepositoryOut.model_validate(r) for r in items],
        total=total, limit=limit, offset=offset,
    )


@router.post("", response_model=RepositoryOut, status_code=201)
def connect_repository(payload: RepositoryCreate, db: Session = Depends(get_db)):
    owner, _, name = payload.full_name.partition("/")
    existing = db.execute(
        select(Repository).where(Repository.owner == owner, Repository.name == name)
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Repository already connected")
    repo = Repository(
        owner=owner, name=name, default_branch=payload.default_branch
    )
    db.add(repo)
    db.flush()
    return repo


@router.get("/{repo_id}", response_model=RepositoryOut)
def get_repository(repo: Repository = Depends(get_authorized_repository)):
    return repo


@router.delete("/{repo_id}", status_code=204)
def disconnect_repository(
    repo: Repository = Depends(get_authorized_repository),
    db: Session = Depends(get_db),
):
    """Disconnect and delete all indexed data for the repository."""
    from sqlalchemy import delete

    file_ids = list(
        db.execute(
            select(RepositoryFile.id).where(RepositoryFile.repository_id == repo.id)
        ).scalars()
    )
    if file_ids:
        db.execute(delete(CodeChunk).where(CodeChunk.repository_file_id.in_(file_ids)))
        db.execute(delete(RepositoryFile).where(RepositoryFile.id.in_(file_ids)))
    db.delete(repo)
    db.flush()
    return None


@router.post("/{repo_id}/index", status_code=202)
def trigger_indexing(repo: Repository = Depends(get_authorized_repository)):
    """Enqueue (re-)indexing as a background job."""
    from backend.app.workers.tasks import ingest_repository_task

    ingest_repository_task.delay(repo.id)
    return {"status": "queued", "repository_id": repo.id}


@router.get("/{repo_id}/index/status", response_model=IndexingStatusOut)
def indexing_status(
    repo: Repository = Depends(get_authorized_repository),
    db: Session = Depends(get_db),
):
    files = db.execute(
        select(func.count(RepositoryFile.id)).where(
            RepositoryFile.repository_id == repo.id
        )
    ).scalar_one()
    chunks = db.execute(
        select(func.count(CodeChunk.id))
        .join(RepositoryFile, CodeChunk.repository_file_id == RepositoryFile.id)
        .where(RepositoryFile.repository_id == repo.id)
    ).scalar_one()
    return IndexingStatusOut(
        repository_id=repo.id,
        indexing_status=repo.indexing_status,
        last_indexed_sha=repo.last_indexed_sha,
        files_indexed=files,
        chunks_indexed=chunks,
    )


@router.get("/{repo_id}/overview", response_model=RepositoryOverview)
def repository_overview(
    repo: Repository = Depends(get_authorized_repository),
    db: Session = Depends(get_db),
):
    return build_overview(db, repo)
