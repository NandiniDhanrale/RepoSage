"""initial schema

Revision ID: 0001
Revises:
Create Date: 2025-01-01

Creates the full RepoSage schema: users/auth, repositories, indexed code,
issues + duplicates, agent runs/steps/artifacts, human approvals, pull
requests, webhook events and audit logs, with pgvector for embeddings.
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

EMBEDDING_DIM = 384  # sentence-transformers/all-MiniLM-L6-v2


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("github_user_id", sa.Integer, nullable=False, unique=True),
        sa.Column("username", sa.String(255), nullable=False, server_default=""),
        sa.Column("avatar_url", sa.Text, nullable=False, server_default=""),
        sa.Column("role", sa.String(32), nullable=False, server_default="member"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "github_installations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("installation_id", sa.BigInteger, nullable=False, unique=True),
        sa.Column("account_login", sa.String(255), nullable=False, server_default=""),
        sa.Column("account_type", sa.String(32), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "repositories",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "installation_id", sa.Integer,
            sa.ForeignKey("github_installations.id"), nullable=True,
        ),
        sa.Column("github_repository_id", sa.BigInteger, nullable=True),
        sa.Column("owner", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("default_branch", sa.String(128), nullable=False, server_default="main"),
        sa.Column("last_indexed_sha", sa.String(64), nullable=True),
        sa.Column("indexing_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("owner", "name", name="uq_repository_full_name"),
    )
    op.create_index("ix_repositories_owner_name", "repositories", ["owner", "name"])

    op.create_table(
        "repository_memberships",
        sa.Column(
            "user_id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True
        ),
        sa.Column(
            "repository_id", sa.Integer,
            sa.ForeignKey("repositories.id"), primary_key=True,
        ),
        sa.Column("role", sa.String(32), nullable=False, server_default="member"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "repository_files",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "repository_id", sa.Integer,
            sa.ForeignKey("repositories.id"), nullable=False,
        ),
        sa.Column("file_path", sa.Text, nullable=False),
        sa.Column("language", sa.String(64), nullable=False, server_default="python"),
        sa.Column("content_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("commit_sha", sa.String(64), nullable=False, server_default=""),
        sa.Column("indexed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "repository_id", "commit_sha", "file_path",
            name="uq_repository_file_revision",
        ),
    )
    op.create_index(
        "ix_repository_files_repo_path", "repository_files",
        ["repository_id", "file_path"],
    )

    op.create_table(
        "code_chunks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "repository_file_id", sa.Integer,
            sa.ForeignKey("repository_files.id"), nullable=False,
        ),
        sa.Column("symbol_name", sa.Text, nullable=False, server_default=""),
        sa.Column("symbol_type", sa.String(32), nullable=False),
        sa.Column("start_line", sa.Integer, nullable=False),
        sa.Column("end_line", sa.Integer, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("embedding_model", sa.String(128), nullable=False, server_default=""),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "issues",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "repository_id", sa.Integer,
            sa.ForeignKey("repositories.id"), nullable=False,
        ),
        sa.Column("github_issue_number", sa.Integer, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("description", sa.Text, nullable=False, server_default=""),
        sa.Column("author", sa.String(255), nullable=False, server_default=""),
        sa.Column("url", sa.Text, nullable=False, server_default=""),
        sa.Column("labels", sa.JSON, nullable=False, server_default="[]"),
        sa.Column("category", sa.String(32), nullable=False, server_default="unclassified"),
        sa.Column("priority", sa.String(32), nullable=False, server_default="unset"),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "repository_id", "github_issue_number", name="uq_issue_repo_number"
        ),
    )
    op.create_index("ix_issues_repo_category", "issues", ["repository_id", "category"])

    op.create_table(
        "duplicate_candidates",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "issue_id", sa.Integer, sa.ForeignKey("issues.id"), nullable=False
        ),
        sa.Column("candidate_issue_id", sa.Integer, sa.ForeignKey("issues.id"), nullable=False),
        sa.Column("similarity_score", sa.Float, nullable=False),
        sa.Column("detection_method", sa.String(64), nullable=False, server_default=""),
        sa.Column("review_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "repository_id", sa.Integer,
            sa.ForeignKey("repositories.id"), nullable=False,
        ),
        sa.Column(
            "issue_id", sa.Integer, sa.ForeignKey("issues.id"), nullable=False
        ),
        sa.Column("workflow_version", sa.String(32), nullable=False, server_default="v1"),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("current_step", sa.String(128), nullable=False, server_default=""),
        sa.Column("retry_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("token_usage", sa.Integer, nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_agent_runs_status", "agent_runs", ["status"])

    op.create_table(
        "agent_steps",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "agent_run_id", sa.Integer,
            sa.ForeignKey("agent_runs.id"), nullable=False,
        ),
        sa.Column("node_name", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="completed"),
        sa.Column("execution_duration_seconds", sa.Float, nullable=False, server_default="0"),
        sa.Column("sanitized_output", sa.Text, nullable=False, server_default=""),
        sa.Column("detail", sa.JSON, nullable=False, server_default="{}"),
        sa.Column("error_message", sa.Text, nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "generated_artifacts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "agent_run_id", sa.Integer,
            sa.ForeignKey("agent_runs.id"), nullable=False,
        ),
        sa.Column("artifact_type", sa.String(64), nullable=False),
        sa.Column("artifact_content", sa.Text, nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "approvals",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "agent_run_id", sa.Integer,
            sa.ForeignKey("agent_runs.id"), nullable=False,
        ),
        sa.Column("reviewer_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("comments", sa.Text, nullable=False, server_default=""),
        sa.Column("approved_artifact_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("decided_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "pull_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "agent_run_id", sa.Integer,
            sa.ForeignKey("agent_runs.id"), nullable=False,
        ),
        sa.Column("github_pr_number", sa.Integer, nullable=True),
        sa.Column("github_pr_url", sa.Text, nullable=False),
        sa.Column("branch_name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "webhook_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("delivery_id", sa.String(255), nullable=False, unique=True),
        sa.Column("event_type", sa.String(64), nullable=False, server_default=""),
        sa.Column("processing_status", sa.String(32), nullable=False, server_default="received"),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column(
            "repository_id", sa.Integer,
            sa.ForeignKey("repositories.id"), nullable=True,
        ),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("sanitized_metadata", sa.JSON, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_audit_logs_repo_action", "audit_logs", ["repository_id", "action"])


def downgrade() -> None:
    for table in [
        "audit_logs", "webhook_events", "pull_requests", "approvals",
        "generated_artifacts", "agent_steps", "agent_runs",
        "duplicate_candidates", "issues", "code_chunks", "repository_files",
        "repository_memberships", "repositories", "github_installations", "users",
    ]:
        op.drop_table(table)
