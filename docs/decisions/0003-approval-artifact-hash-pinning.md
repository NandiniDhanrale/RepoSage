# ADR 0003: Approval artifact-hash pinning for publication

## Status

Accepted.

## Context

The agent generates artifacts (regression test, patch) that a human reviews. Between approval and publication, artifact contents could change (retries, bugs, injection), and replayed approvals could double-publish.

## Decision

- The `approvals` row records `approved_artifact_hash` = sha256 of the exact approved patch.
- Publication recomputes the hash of the content about to be committed and fails closed on mismatch.
- Publication verifies the base branch SHA, writes to a dedicated `reposage/*` branch, commits only approved content, and opens a draft PR — never merges, never touches the default branch.
- Idempotency: if a run already has a PR row, publication returns the existing PR instead of creating a duplicate.

## Consequences

- "What you approved is exactly what is published" is enforceable, not aspirational.
- Audit logs capture every mutation with sanitized metadata.
- Re-review is required after any regeneration — intentionally.
