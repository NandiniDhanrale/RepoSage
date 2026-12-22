"""Code localization agent.

Extracts technical entities (identifiers, error messages, stack traces)
from the issue, builds targeted retrieval queries, runs hybrid retrieval
(pgvector semantic + PostgreSQL FTS keyword, fused with RRF), and returns
ranked files with evidence. When evidence is weak it returns an uncertainty
status instead of hallucinating a root cause.
"""

from __future__ import annotations

import re
from datetime import UTC

from sqlalchemy.orm import Session

from backend.app.agents.state import AgentState
from backend.app.core.config import get_settings
from backend.app.ingestion.embeddings import EmbeddingProvider, get_embedding_provider
from backend.app.retrieval.hybrid import hybrid_search

IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
STACK_TRACE_RE = re.compile(r'File "([^"]+)", line (\d+)')
ERROR_RE = re.compile(r"([A-Za-z]+(?:Error|Exception|Warning))\b")

# Below this top-score the localization reports uncertainty instead of
# guessing. Calibrated once real evaluation data exists (evaluations/).
MIN_CONFIDENT_SCORE = 0.005  # RRF scale; a hit in either list crosses this


def extract_entities(text: str) -> dict[str, list[str]]:
    identifiers: dict[str, None] = {}
    for token in IDENTIFIER_RE.findall(text):
        key = token.lower()
        if key not in identifiers and not key.isupper():
            identifiers[key] = None
    return {
        "identifiers": list(identifiers)[:50],
        "error_types": sorted(set(ERROR_RE.findall(text))),
        "stack_files": [m[0] for m in STACK_TRACE_RE.findall(text)],
    }


def build_queries(state: AgentState) -> list[str]:
    text = f"{state['issue_title']}\n{state.get('issue_body', '')}"
    entities = extract_entities(text)
    queries = [state["issue_title"]]
    if entities["error_types"]:
        queries.append(" ".join(entities["error_types"]))
    if entities["identifiers"]:
        queries.append(" ".join(entities["identifiers"][:10]))
    return queries


def localize_code(
    state: AgentState,
    session: Session,
    provider: EmbeddingProvider | None = None,
) -> dict:
    """LangGraph node: retrieve relevant files and functions."""
    settings = get_settings()
    provider = provider or get_embedding_provider()

    merged: dict[str, dict] = {}
    for query in build_queries(state):
        for result in hybrid_search(
            session,
            state["repository_id"],
            query,
            method="hybrid",
            top_k=settings.retrieval_top_k,
            provider=provider,
            repo_full_name=state.get("repo_full_name", ""),
        ):
            key = f"{result.file_path}:{result.symbol_name}:{result.start_line}"
            if key not in merged or result.score > merged[key]["score"]:
                merged[key] = result.model_dump()

    context = sorted(merged.values(), key=lambda c: c["score"], reverse=True)[
        : settings.retrieval_top_k
    ]
    uncertain = not context or context[0]["score"] < MIN_CONFIDENT_SCORE

    files = sorted({c["file_path"] for c in context})
    summary = (
        f"Relevant files identified: {', '.join(files)}"
        if files
        else "No relevant code found"
    )
    if uncertain and files:
        summary += " (low confidence — insufficient evidence)"
    return {
        "retrieved_context": context,
        "localization_uncertain": uncertain,
        "trace": [
            *state.get("trace", []),
            {
                "step": "localize_code",
                "summary": summary,
                "detail": {
                    "files": files,
                    "chunks": len(context),
                    "uncertain": uncertain,
                    "queries": build_queries(state),
                },
                "at": _now(),
            },
        ],
    }


def _now() -> str:
    from datetime import datetime

    return datetime.now(UTC).isoformat()
