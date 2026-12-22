"""RepoSage backend entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api import api_router, ops_router
from backend.app.core.config import get_settings
from backend.app.core.logging import CorrelationIdMiddleware, configure_logging

configure_logging()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="RepoSage",
        version="0.1.0",
        description="Agentic AI-powered GitHub repository maintenance platform",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(CorrelationIdMiddleware)
    app.include_router(api_router)
    app.include_router(ops_router)
    return app


app = create_app()
