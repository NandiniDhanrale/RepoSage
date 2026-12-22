# Security Policy

## Reporting a vulnerability

Please **do not** open public issues for security vulnerabilities. Email the maintainers (see GitHub profile) with a description, reproduction steps and impact. We aim to acknowledge within 72 hours.

## Scope

RepoSage handles GitHub credentials, repository contents and LLM-generated code. The security model is documented in [docs/security.md](docs/security.md). Key guarantees:

- Webhook payloads are HMAC-SHA256 verified and deduplicated by delivery ID.
- Write operations to GitHub require an authenticated human approval and an artifact-hash check; an LLM/agent cannot grant itself permissions.
- LLM-generated code executes only inside a Docker sandbox with networking disabled and memory/CPU limits.
- Secret files (`.env`, private keys, credentials) are never indexed.
- Sessions use HTTP-only cookies; CSRF protection on the OAuth flow via state tokens.

## Supported versions

Only the latest commit on `main` is supported while the project is pre-1.0.
