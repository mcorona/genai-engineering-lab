# Week 25: the regulatory map for AI systems

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

The rules that reach a GenAI system built in the U.S. and used in Europe, read for a company that uses AI: the EU AI Act, the
NIST AI Risk Management Framework and U.S. state laws. The result will be a one-page map for clients, applied first to
LegacyBridge. The plan, with its decisions and log, is [Fas6Sema25.md](Fas6Sema25.md).

> **Not legal advice.** This material orients a client and their counsel. The classification of any system is for review by the
> client's counsel.

**Status: in progress.** The official sources, the register's schema and its checks are done. The register has no entries yet.

## Sources and scope

[results/sources.md](results/sources.md) says who the map is for, what is out of scope, and what each official source confirmed
or corrected.

## The register

One entry per obligation, in [eu.json](register/eu.json), [nist.json](register/nist.json) and [us.json](register/us.json), with
the shape of [schema.json](register/schema.json). [check_register.py](register/check_register.py) refuses:

- an entry marked `verified` whose source is not an official site of the European Union or of a U.S. government;
- a status that disagrees with the effective date;
- a review more than 180 days after the source was read, or 90 for a law that is scheduled, proposed or challenged;
- evidence that is not a file of this repository, and a coverage claim without evidence;
- markup, links inside the text, characters outside plain English, and source links that are not plain `https`.

An official address does not prove that the entry says what the law says. That is the job of the review in activity 9.

## Run it

```bash
uv sync --only-group semana25
uv run --no-sync python semana-25/setup/check_environment.py
uv run --no-sync python semana-25/register/check_register.py --fresh
uv run --no-sync python -m pytest -q semana-25/tests
```

- [`eval-semana-25`](../.github/workflows/eval-semana-25.yml) runs on pull requests of any week, because the register will cite
  their files.
- [`freshness-semana-25`](../.github/workflows/freshness-semana-25.yml) runs every Monday and on this week's pull requests. It fails
  when an entry is past its review date, or is still marked as scheduled after it starts to apply.

`uv sync --only-group` replaces the packages of the active environment. Set `UV_PROJECT_ENVIRONMENT` to another folder to keep it.
