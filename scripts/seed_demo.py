"""Seed a local demo: index the bundled sample repository and insert sample
issues — clearly labeled demo data, no GitHub or LLM credentials needed.

Usage: DEMO_MODE=true make seed-demo  (requires the compose db running)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.core.database import session_scope
from backend.app.ingestion.embeddings import get_embedding_provider
from backend.app.ingestion.github_loader import load_local_repo
from backend.app.models.issue import Issue
from backend.app.models.repository import Repository
from backend.app.services.ingestion_service import index_repository

DEMO_FILES = {
    "auth/login.py": '''"""Login helpers."""


def validate_password(password: str) -> bool:
    if not password:
        return False
    return len(password) >= 8


def login(username: str, password: str) -> str:
    if not validate_password(password):
        raise ValueError("invalid password")
    return username
''',
    "api/routes.py": '''"""API routes."""


def health() -> dict:
    return {"status": "ok"}
''',
    "tests/test_login.py": '''from auth.login import validate_password


def test_validate_password_rejects_empty():
    assert validate_password("") is False
''',
}

DEMO_ISSUES = [
    (
        "Login API returns a 500 error when the password field is empty",
        (
            "Reproduction steps: POST /login with empty password. Stack trace: "
            "ValueError: invalid password. Version 0.1."
        ),
        ["bug"],
    ),
    (
        "Add support for exporting reports as CSV",
        "It would be nice to implement CSV export on the reports page.",
        ["enhancement"],
    ),
    (
        "Fix typo in README documentation",
        "The quickstart section says 'intall' instead of 'install'.",
        ["documentation"],
    ),
]


def main() -> None:
    demo_dir = Path("/tmp/reposage-demo-repo")
    if not demo_dir.exists():
        for path, content in DEMO_FILES.items():
            target = demo_dir / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)

    with session_scope() as session:
        repo = Repository(owner="demo", name="demo-repo", default_branch="main")
        session.add(repo)
        session.flush()
        files = load_local_repo(str(demo_dir))
        chunks = index_repository(session, repo, files=files)
        provider = get_embedding_provider()
        for number, (title, body, labels) in enumerate(DEMO_ISSUES, start=1):
            issue = Issue(
                repository_id=repo.id,
                github_issue_number=number,
                title=f"[DEMO] {title}",
                description=body,
                labels=labels,
                url="https://example.invalid/demo",
                embedding=provider.embed([f"{title}\n\n{body}"])[0],
            )
            session.add(issue)
        print(f"Seeded demo repository demo/demo-repo with {chunks} chunks and "
              f"{len(DEMO_ISSUES)} clearly labeled demo issues.")


if __name__ == "__main__":
    main()
