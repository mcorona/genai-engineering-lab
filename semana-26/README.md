# Week 26: the impact assessment of LegacyBridge

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

Who LegacyBridge affects, what could go wrong for them, and what is done about it, following ISO/IEC 42005, ISO/IEC 23894 and ISO/IEC 42001. The plan,
with its decisions and log, is [Fas6Sema26.md](Fas6Sema26.md).

> **Not legal advice, and not a certification.** Nothing here says that LegacyBridge or the lab conforms to an ISO standard.

**Status: in progress.** Activity 1 is done: the [sources](results/sources.md) and the [clause index](toolkit/references.json).

## Run it

```bash
uv sync --only-group semana25
uv run --no-sync python semana-26/toolkit/check_references.py
uv run --no-sync python -m pytest -q semana-26/tests
```

The packages are week 25's. `uv sync --only-group` replaces the packages of the active environment. Set `UV_PROJECT_ENVIRONMENT` to another folder to
keep it. [`eval-semana-26`](../.github/workflows/eval-semana-26.yml) runs the same on pull requests.
