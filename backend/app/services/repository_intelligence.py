"""Repository intelligence: structured overviews built only from indexed
files — every claim carries evidence paths, nothing invented."""

from __future__ import annotations

from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.repository import Repository
from backend.app.models.repository_file import RepositoryFile
from backend.app.schemas.repository import RepositoryOverview


def build_overview(session: Session, repository: Repository) -> RepositoryOverview:
    files = list(
        session.execute(
            select(RepositoryFile).where(RepositoryFile.repository_id == repository.id)
        ).scalars()
    )
    paths = [f.file_path for f in files]
    languages = dict(Counter(f.language for f in files))

    top_level = sorted({p.split("/")[0] for p in paths if "/" in p})
    test_files = sorted(p for p in paths if "test" in p.rsplit("/", 1)[-1].lower())

    # Entry points: conventional Python entry files that actually exist.
    entry_candidates = {"main.py", "app.py", "__main__.py", "manage.py", "wsgi.py"}
    entry_points = sorted(
        p for p in paths if p.rsplit("/", 1)[-1] in entry_candidates
    )

    # Important modules: files whose chunks are most referenced by others
    # (import overlap). Computed from real file contents, not invented.
    import_counts: Counter[str] = Counter()
    basenames = {p.rsplit("/", 1)[-1][:-3]: p for p in paths if p.endswith(".py")}
    for f in files:
        for chunk in f.chunks:
            if chunk.symbol_type != "module":
                continue
            for name, path in basenames.items():
                if path != f.file_path and f"import {name}" in chunk.content:
                    import_counts[path] += 1
    important_modules = [p for p, _ in import_counts.most_common(10)]

    evidence = {
        "languages": paths[:20],
        "entry_points": entry_points,
        "important_modules": important_modules,
        "test_files": test_files[:20],
    }
    return RepositoryOverview(
        full_name=repository.full_name,
        languages=languages,
        file_count=len(files),
        top_level_directories=top_level,
        important_modules=important_modules,
        test_files=test_files[:20],
        entry_points=entry_points,
        evidence=evidence,
    )
