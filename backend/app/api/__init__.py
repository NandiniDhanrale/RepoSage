from fastapi import APIRouter

from backend.app.api import (
    agent_runs,
    approvals,
    auth,
    issues,
    pull_requests,
    repositories,
    search,
    system,
    webhooks,
)

# All API routes are versioned under /api/v1.
api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(repositories.router)
api_router.include_router(search.router)
api_router.include_router(issues.router)
api_router.include_router(agent_runs.router)
api_router.include_router(approvals.router)
api_router.include_router(pull_requests.router)
api_router.include_router(webhooks.router)

# Unversioned operational endpoints.
ops_router = APIRouter()
ops_router.include_router(system.router)

__all__ = ["api_router", "ops_router"]
