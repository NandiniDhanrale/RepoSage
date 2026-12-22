"""Controlled-execution MCP tools: sandbox validation.

Timeouts are enforced by the sandbox runner; network access is disabled and
resource limits applied inside the container.
"""

from __future__ import annotations

from backend.app.core.config import get_settings
from sandbox.runner import SandboxRunner


def validate_patch(
    source_files: dict[str, str], patch: str, test_module: str = ""
) -> dict:
    """Check whether a unified diff applies and passes tests in the sandbox.

    Args:
        source_files: {repo-relative path: full file content}
        patch: unified diff to apply
        test_module: pytest module to run (optional)
    """
    if not get_settings().sandbox_enabled:
        return {
            "supported": False,
            "note": "Sandbox execution is disabled in this environment; "
            "validation marked unsupported rather than run on the host.",
        }
    result = SandboxRunner().run(source_files, patch, test_module)
    return {
        "supported": True,
        "passed": result.passed,
        "exit_code": result.exit_code,
        "duration_seconds": result.duration_seconds,
        "output": result.output,
        "error": result.error,
    }


def run_sandbox_tests(source_files: dict[str, str], test_module: str) -> dict:
    """Run a pytest module against provided source files in the sandbox.

    Args:
        source_files: {repo-relative path: full file content}
        test_module: pytest test module source
    """
    return validate_patch(source_files, patch="", test_module=test_module)
