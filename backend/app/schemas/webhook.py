from pydantic import BaseModel


class WebhookIssue(BaseModel):
    number: int
    title: str
    body: str | None = None
    state: str = "open"
    html_url: str = ""
    user: dict = {}
    labels: list[dict] = []


class WebhookRepository(BaseModel):
    full_name: str
    default_branch: str = "main"


class IssueEventPayload(BaseModel):
    """Subset of the GitHub `issues` webhook event RepoSage reacts to."""

    action: str
    issue: WebhookIssue
    repository: WebhookRepository
