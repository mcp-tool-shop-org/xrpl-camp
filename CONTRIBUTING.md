# Contributing to xrpl-camp

Contributions to `xrpl-camp` are welcome. Keep changes focused, offline-testable without hitting the live XRPL Testnet, and free of private fixtures, seeds, or home paths.

## Development Setup

Requirements:
- Python 3.11, 3.12, or 3.13 (`requires-python = ">=3.11,<3.14"`)
- [`uv`](https://docs.astral.sh/uv/) for locked environment management
- Node.js 22+ (for the npm launcher checks, `site/`, and Atlas boundary checks)

```bash
git clone https://github.com/mcp-tool-shop-org/xrpl-camp.git
cd xrpl-camp
uv sync --frozen --dev --group ci
```

## Linting, Testing, and Verification

Run lint, tests, and the full verification gate before opening a pull request:

```bash
uv run ruff check .
uv run pytest tests/ -v
bash scripts/verify.sh
```

Run dependency vulnerability scans and npm checks:

```bash
uv run --no-sync pip-audit --strict .
npm ci && npm audit --audit-level=high
(cd site && npm ci && npm audit --audit-level=high)
```

Run the Atheris fuzz harness (or its deterministic CPU corpus tests in `tests/test_fuzz_corpus.py`):

```bash
uv run pytest -W error tests/test_fuzz_corpus.py
```

If you add or reorganize top-level directories, update `atlas/boundaries.yaml` and verify:

```bash
npx --yes @dogfood-lab/atlas@1.28.0 check
```

## Security and Privacy Rules

- **Never commit seeds, tokens, or local paths:** `.xrpl-camp/` holds Testnet seeds locally and must never be committed. Never commit home paths or personal identifiers.
- **Keep `uv.lock`, `package-lock.json`, and `site/package-lock.json` in sync** with dependency updates.
- **Keep version surfaces aligned:** `pyproject.toml`, `xrpl_camp/__init__.py`, and `package.json` must match (`bash scripts/check-versions.sh`).
- **Report vulnerabilities privately:** See [SECURITY.md](SECURITY.md) or open a [private security advisory](https://github.com/mcp-tool-shop-org/xrpl-camp/security/advisories/new).

## Pull Request Process

1. Branch from `main` and keep changes scoped to one concern.
2. Add or update unit tests in `tests/` for bug fixes and new behavior.
3. Ensure `ruff check .`, `pytest`, `pip-audit`, `atlas check`, and all GitHub Actions workflows pass cleanly.
