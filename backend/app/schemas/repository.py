from datetime import datetime

from pydantic import BaseModel, field_validator


class RepositoryOut(BaseModel):
    id: int
    owner: str
    name: str
    default_branch: str
    indexing_status: str
    last_indexed_sha: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"


class RepositoryCreate(BaseModel):
    full_name: str  # "owner/repo"
    default_branch: str = "main"

    @field_validator("full_name")
    @classmethod
    def must_be_owner_slash_name(cls, value: str) -> str:
        owner, sep, name = value.partition("/")
        if not sep or not owner or not name or "/" in name:
            raise ValueError("full_name must be exactly 'owner/repo'")
        return value


class IndexingStatusOut(BaseModel):
    repository_id: int
    indexing_status: str
    last_indexed_sha: str | None
    files_indexed: int
    chunks_indexed: int


class RepositoryOverview(BaseModel):
    """Structured repository intelligence; every claim references real files."""

    full_name: str
    languages: dict[str, int]
    file_count: int
    top_level_directories: list[str]
    important_modules: list[str]
    test_files: list[str]
    entry_points: list[str]
    evidence: dict[str, list[str]]  # claim -> supporting file paths
