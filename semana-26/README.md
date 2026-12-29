# Week 26: the impact assessment of LegacyBridge

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

Who LegacyBridge affects, what could go wrong for them, and what is done about it, following ISO/IEC 42005, ISO/IEC 23894 and ISO/IEC 42001. The plan,
with its decisions and log, is [Fas6Sema26.md](Fas6Sema26.md).

> **Not legal advice, and not a certification.** Nothing here says that LegacyBridge or the lab conforms to an ISO standard.

**Status: in progress.** Activities 1 to 3 of 8 are done:

- [The impact assessment](results/impact_assessment.md): what the system is, who it affects, the benefits and the harms. The measures come next.
- [The model card](results/model_card.md): what it is for, how well it works, its known errors and what was never measured.
- [The sources](results/sources.md) and the [clause index](toolkit/references.json).

The assessment is data, in [legacybridge.json](assessments/legacybridge.json). [check_assessment.py](toolkit/check_assessment.py) refuses a clause left out, a
claim without a file that shows it, and a person affected with no benefit and no harm.
[build_assessment.py](toolkit/build_assessment.py) writes the page.

## Run it

```bash
uv sync --only-group semana25
uv run --no-sync python semana-26/toolkit/check_references.py
uv run --no-sync python semana-26/toolkit/check_assessment.py
uv run --no-sync python semana-26/toolkit/build_assessment.py
uv run --no-sync python -m pytest -q semana-26/tests
```

The packages are week 25's. `uv sync --only-group` replaces the packages of the active environment. Set `UV_PROJECT_ENVIRONMENT` to another folder to
keep it. [`eval-semana-26`](../.github/workflows/eval-semana-26.yml) runs the same on pull requests.
