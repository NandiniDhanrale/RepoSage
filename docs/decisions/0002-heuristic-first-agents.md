# ADR 0002: Heuristic-first agents with schema-validated LLM outputs

## Status

Accepted.

## Context

Tests and local demos must run without paid API credentials, and LLM output can be malformed, unparseable, or influenced by untrusted repository content.

## Decision

Every agent node computes a transparent heuristic baseline first. When an LLM is configured, its response is parsed as JSON and validated against a pydantic schema; it is adopted only when it is valid *and* at least as confident as the baseline. `DEMO_MODE` replaces embeddings with deterministic hashing and agents with the heuristic path, clearly labeled in the UI.

## Consequences

- The full test suite and demo mode run offline; CI needs no secrets.
- Classification/retrieval quality numbers can be measured against the heuristic baseline before any LLM spend.
- LLM upgrades are incremental and guarded, not all-or-nothing.
