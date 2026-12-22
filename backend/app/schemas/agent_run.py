from datetime import datetime

from pydantic import BaseModel


class AgentStepOut(BaseModel):
    id: int
    node_name: str
    status: str
    execution_duration_seconds: float
    sanitized_output: str
    error_message: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ArtifactOut(BaseModel):
    id: int
    artifact_type: str
    artifact_content: str
    content_hash: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentRunOut(BaseModel):
    id: int
    repository_id: int
    issue_id: int
    workflow_version: str
    status: str
    current_step: str
    retry_count: int
    token_usage: int
    estimated_cost_usd: float
    error: str
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentRunDetail(AgentRunOut):
    steps: list[AgentStepOut] = []
    artifacts: list[ArtifactOut] = []


class AgentRunSummary(BaseModel):
    id: int
    issue_id: int
    issue_title: str = ""
    issue_number: int | None = None
    status: str
    current_step: str
    created_at: datetime


class ReviewPackage(BaseModel):
    """Everything a human needs to decide: evidence, artifacts, risks."""

    run: AgentRunOut
    issue_title: str
    issue_url: str
    category: str
    priority: str
    duplicates: list[dict]
    relevant_files: list[str]
    regression_test: str
    proposed_patch: str
    validation_passed: bool
    validation_output: str
    risks: list[str]
    tokens_used: int


class ApprovalDecision(BaseModel):
    comments: str = ""


class PullRequestOut(BaseModel):
    id: int
    agent_run_id: int
    github_pr_number: int | None
    github_pr_url: str
    branch_name: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
