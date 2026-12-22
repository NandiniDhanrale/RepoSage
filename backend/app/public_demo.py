"""Render entrypoint for the isolated, read-only public portfolio demo."""
from pathlib import Path
import re

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from starlette.staticfiles import StaticFiles

from backend.app import models
from backend.app.api.system import metrics
from backend.app.core.config import get_settings
from backend.app.core.database import session_scope
from backend.app.main import create_app
from backend.app.agents.classifier import heuristic_classify
from backend.app.services.agent_service import run_workflow

settings = get_settings()
if (
    not settings.demo_mode
    or settings.sandbox_enabled
    or settings.github_token
    or settings.github_client_id
    or settings.github_client_secret
    or settings.github_app_id
    or settings.github_app_private_key
    or settings.github_webhook_secret
    or settings.openrouter_api_key
    or settings.llm_provider != "openrouter"
):
    raise RuntimeError("Public demo requires DEMO_MODE, no credentials and no sandbox.")

app = create_app()
app.add_api_route("/api/v1/metrics", metrics, methods=["GET"])
DIST = Path("/app/frontend/dist").resolve()

# Allow only repository reads, demo retrieval, and health. All other API
# methods are blocked before reaching the original application.
SAFE_READ = re.compile(
    r"/api/v1/(?:auth/me|metrics|repositories(?:/\d+(?:/overview|/index/status|/issues)?)?|"
    r"issues/\d+(?:/duplicates)?|agent-runs(?:/\d+(?:/steps|/events|/review)?)?|pull-requests)"
)
SAFE_SEARCH = re.compile(r"/api/v1/repositories/\d+/(?:search|ask)")


@app.middleware("http")
async def public_demo_guard(request: Request, call_next):
    path, method = request.url.path, request.method
    if path.startswith("/api") or path in {"/docs", "/redoc", "/openapi.json"}:
        if method in {"GET", "HEAD"} and SAFE_READ.fullmatch(path):
            pass
        elif method == "POST" and SAFE_SEARCH.fullmatch(path):
            raw_size = request.headers.get("content-length", "")
            if not raw_size.isdigit() or int(raw_size) > 16384:
                return JSONResponse({"detail": "Request body exceeds demo limit."}, status_code=413)
        else:
            return JSONResponse(
                {"detail": "Public demo is read-only. GitHub writes, approvals, and new agent runs are disabled."},
                status_code=403,
            )
    elif method not in {"GET", "HEAD"}:
        return JSONResponse({"detail": "Public demo is read-only."}, status_code=403)
    return await call_next(request)


@app.on_event("startup")
def seed_public_demo():
    from scripts.seed_demo import main as seed_sample

    with session_scope() as session:
        repo = session.scalar(select(models.Repository).where(
            models.Repository.owner == "demo", models.Repository.name == "demo-repo"
        ))
    if repo is None:
        seed_sample()

    # Run one real, deterministic, LLM-free workflow once. Preserve its
    # actual trace and review artifacts; do not create fabricated metrics.
    with session_scope() as session:
        repo = session.scalar(select(models.Repository).where(
            models.Repository.owner == "demo", models.Repository.name == "demo-repo"
        ))
        if repo is None:
            raise RuntimeError("Demo seed was not created.")
        issues = list(session.scalars(select(models.Issue).where(
            models.Issue.repository_id == repo.id
        ).order_by(models.Issue.github_issue_number)))
        for issue in issues:
            result = heuristic_classify(issue.title, issue.description, issue.labels)
            issue.category, issue.priority = result.category, result.priority
        if issues and session.scalar(select(models.AgentRun.id).where(
            models.AgentRun.repository_id == repo.id
        ).limit(1)) is None:
            run_workflow(session, issues[0], repo)


if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def serve_frontend(path: str):
    target = (DIST / path).resolve()
    if target.is_relative_to(DIST) and target.is_file():
        return FileResponse(target)
    return FileResponse(DIST / "index.html")
