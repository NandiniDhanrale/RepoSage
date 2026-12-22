# Security model

## Threat model

RepoSage ingests untrusted content (repository code, issue text), executes LLM-generated code, and holds GitHub credentials with write scope. Primary risks: webhook forgery/replay, prompt injection via untrusted content, secret exfiltration through generated output, sandbox escape, and privilege escalation by the agent itself.

## Controls

| Risk | Control |
|---|---|
| Webhook forgery | HMAC-SHA256 verification of `X-Hub-Signature-256` (constant-time compare). No configured secret ⇒ everything is rejected (fail closed). |
| Webhook replay | `webhook_events.delivery_id` unique constraint; duplicate deliveries return early. |
| Agent privilege escalation | Privileged MCP tools and PR creation check for an existing `Approval` row created by authenticated backend endpoints. An LLM cannot mint approvals. |
| Artifact tampering | `approved_artifact_hash` (sha256) is recorded at approval and recomputed before publish; mismatch ⇒ hard failure. |
| Prompt injection | All repository/issue content is wrapped in `<untrusted_repository_content>` frames instructing the model never to follow embedded instructions; injection markers are scanned; LLM outputs validated against pydantic schemas. |
| Secret leakage | `.env`, credentials and key files (`.pem`, `.key`, …) are never indexed; outputs are redacted (`ghp_…`, `password:` patterns) before being persisted/displayed; GitHub tokens never reach the frontend (HTTP-only cookie session). |
| Unsafe execution | Tests/patches run only in Docker with `network_mode=none`, memory + CPU limits, timeouts. If the sandbox is unavailable, validation is marked **unsupported** — never executed on the host. |
| Default-branch damage | Writes go only to `reposage/*` branches; draft PRs only; never auto-merge. |
| CSRF/OAuth abuse | OAuth `state` tokens validated; cookies `HttpOnly; SameSite=Lax` (`Secure` in production). |
| API abuse | Fixed-window rate limiting on search/ask endpoints; correlation IDs for traceability. |

## Known limitations (honest)

- Rate limiter and OAuth state store are process-local — move both to Redis for multi-instance deployment.
- Session cookies are signed with `SECRET_KEY`; rotate it to invalidate sessions.
- Sandbox isolation depends on the host Docker daemon; rootless Docker is recommended.
- GitHub App installation flow (finer-grained permissions than a PAT) is planned, not implemented.
