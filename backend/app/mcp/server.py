"""RepoSage MCP server.

Exposes narrowly scoped tools over standardized MCP: read-only repository
and issue tools, controlled sandbox execution, and privileged GitHub
mutations gated server-side on explicit human approval.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from backend.app.mcp.tools.execution_tools import run_sandbox_tests, validate_patch
from backend.app.mcp.tools.issue_tools import (
    fetch_github_issue,
    search_github_issues,
    search_similar_issues,
)
from backend.app.mcp.tools.privileged_tools import (
    commit_approved_patch,
    create_branch,
    create_draft_pull_request,
)
from backend.app.mcp.tools.repo_tools import (
    get_commit_diff,
    get_existing_tests,
    get_repository_dependencies,
    get_repository_metadata,
    list_repository_files,
    read_repository_file,
    retrieve_code_context,
    search_repository_code,
)
from backend.app.mcp.tools.run_tools import get_run_trace, list_pending_approvals

mcp = FastMCP("reposage")

# Read-only
mcp.add_tool(get_repository_metadata)
mcp.add_tool(list_repository_files)
mcp.add_tool(read_repository_file)
mcp.add_tool(get_commit_diff)
mcp.add_tool(get_repository_dependencies)
mcp.add_tool(fetch_github_issue)
mcp.add_tool(search_github_issues)
mcp.add_tool(search_similar_issues)
mcp.add_tool(search_repository_code)
mcp.add_tool(get_existing_tests)
mcp.add_tool(retrieve_code_context)

# Observability
mcp.add_tool(get_run_trace)
mcp.add_tool(list_pending_approvals)

# Controlled execution
mcp.add_tool(validate_patch)
mcp.add_tool(run_sandbox_tests)

# Privileged (approval-gated server-side)
mcp.add_tool(create_branch)
mcp.add_tool(commit_approved_patch)
mcp.add_tool(create_draft_pull_request)


def main() -> None:
    mcp.run()  # stdio transport by default


if __name__ == "__main__":
    main()
