"""Isolated Docker sandbox for executing generated tests against a patch.

Runs pytest inside a throwaway container with resource limits and no
network access. Docker is imported lazily so local development and tests
don't require a Docker daemon; set SANDBOX_ENABLED=true to activate.
"""

from __future__ import annotations

import logging
import tempfile
from dataclasses import dataclass, field

from backend.app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class SandboxResult:
    passed: bool
    output: str
    exit_code: int
    duration_seconds: float
    error: str = ""
    metadata: dict = field(default_factory=dict)


class SandboxRunner:
    """Apply a unified diff + test module to source files, then run pytest
    inside Docker with memory/CPU limits and networking disabled."""

    def __init__(self) -> None:
        settings = get_settings()
        self.image = settings.sandbox_image
        self.timeout = settings.sandbox_timeout_seconds
        self.memory_limit = settings.sandbox_memory_limit
        self.cpu_limit = settings.sandbox_cpu_limit

    def _docker(self):
        import docker  # lazy: not needed unless sandbox execution runs

        return docker.from_env()

    def run(
        self,
        source_files: dict[str, str],
        patch: str,
        test_module: str,
        test_filename: str = "test_regression.py",
    ) -> SandboxResult:
        import time

        start = time.monotonic()
        with tempfile.TemporaryDirectory() as workdir:
            self._stage(workdir, source_files, patch, test_module, test_filename)
            client = self._docker()
            try:
                container = client.containers.run(
                    self.image,
                    command=[
                        "sh", "-c",
                        "pip install -q pytest && python -m pytest -x -q --tb=short",
                    ],
                    volumes={workdir: {"bind": "/workspace", "mode": "rw"}},
                    working_dir="/workspace",
                    network_mode="none",  # restricted network access
                    mem_limit=self.memory_limit,
                    nano_cpus=int(self.cpu_limit * 1e9),
                    detach=True,
                )
                result = container.wait(timeout=self.timeout)
                logs = container.logs().decode("utf-8", errors="replace")
                container.remove(force=True)
                exit_code = result.get("StatusCode", 1)
                return SandboxResult(
                    passed=exit_code == 0,
                    output=logs[-8000:],
                    exit_code=exit_code,
                    duration_seconds=time.monotonic() - start,
                )
            except Exception as exc:  # daemon errors, timeouts, OOM kills
                logger.warning("Sandbox execution failed: %s", exc)
                return SandboxResult(
                    passed=False,
                    output="",
                    exit_code=-1,
                    duration_seconds=time.monotonic() - start,
                    error=str(exc),
                )

    def _stage(
        self,
        workdir: str,
        source_files: dict[str, str],
        patch: str,
        test_module: str,
        test_filename: str,
    ) -> None:
        import os
        import subprocess

        for rel_path, content in source_files.items():
            full = os.path.join(workdir, rel_path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as fh:
                fh.write(content)
        with open(os.path.join(workdir, test_filename), "w", encoding="utf-8") as fh:
            fh.write(test_module)
        if patch.strip():
            patch_file = os.path.join(workdir, "fix.patch")
            with open(patch_file, "w", encoding="utf-8") as fh:
                fh.write(patch)
            applied = subprocess.run(
                ["git", "apply", "fix.patch"],
                cwd=workdir,
                capture_output=True,
                text=True,
                check=False,
            )
            if applied.returncode != 0:
                raise RuntimeError(f"Patch does not apply cleanly: {applied.stderr}")
