# Contributing

Thanks for your interest in RepoSage.

## Development setup

```bash
make setup
make test     # offline unit tests
make lint     # ruff + tsc
```

## Ground rules

- **Honesty in artifacts**: never fabricate benchmarks, metrics or screenshots. Demo/synthetic data must be labeled as such.
- **Safety invariants**: never auto-merge, never write to a repository's default branch, never weaken the approval gate, never index secrets.
- **Tests**: new backend logic ships with offline unit tests; LLM-dependent paths must have deterministic fallbacks.
- **Style**: Ruff for Python (`make lint`), the existing Tailwind/component patterns for the frontend. Keep dependencies battle-tested.
- Small, focused PRs with a clear description of what was actually verified.

## Reporting security issues

See [SECURITY.md](SECURITY.md) — no public issues for vulnerabilities.
