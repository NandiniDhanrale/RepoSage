from datetime import datetime

from pydantic import BaseModel


class IssueOut(BaseModel):
    id: int
    repository_id: int
    github_issue_number: int
    title: str
    description: str
    author: str
    url: str
    labels: list
    category: str
    priority: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DuplicateCandidateOut(BaseModel):
    id: int
    issue_id: int
    candidate_issue_id: int
    similarity_score: float
    detection_method: str
    review_status: str

    model_config = {"from_attributes": True}


class ClassificationResult(BaseModel):
    """Structured output contract for the classification agent — LLM output
    is validated against this schema before use."""

    category: str
    priority: str
    suggested_labels: list[str] = []
    confidence: float
    summary: str = ""
    missing_information: list[str] = []
    suggested_next_action: str = ""
