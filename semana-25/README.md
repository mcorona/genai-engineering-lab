# Week 25: the regulatory map for AI systems

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

The rules that reach a GenAI system built in the U.S. and used in Europe, read for a company that uses AI: the EU AI Act, the
NIST AI Risk Management Framework and U.S. state laws. The result will be a one-page map for clients, applied first to
LegacyBridge. The plan, with its decisions and log, is [Fas6Sema25.md](Fas6Sema25.md).

> **Not legal advice.** This material orients a client and their counsel. The classification of any system is for review by the
> client's counsel.

**Status: in progress.** The register has 73 entries: 27 for the EU, 16 for NIST and 30 for U.S. laws. LegacyBridge is
classified against each one. The one-page map and the client questionnaire are done. The independent review comes next.

## The map and the questionnaire

- **[The one-page map](map/regulatory_map.md)**, also as a [printed Letter page](map/regulatory_map.pdf): what each role owes and since when, what
  starts next, and three things to do now. [build_map.py](register/build_map.py) takes every start date from the register, and refuses a map that leaves
  out a verified entry or cites an unverified one.
- **[The questionnaire](questionnaire/questionnaire.md)**: eight questions that sort the register for one company and one AI system.
  [filter_register.py](register/filter_register.py) prints the result, and marks what depends on an answer that the company does not have yet.
  LegacyBridge's answers give exactly the 22 entries of its classification, and a test checks it.

The PDF is printed with Chrome on a Mac. CI has no Chrome: it checks that the PDF is one Letter page and that it was printed from the current version.
After a date changes, run `build_map.py --print` and commit the new page.

## Sources and scope

[results/sources.md](results/sources.md) says who the map is for, what is out of scope, and what each official source confirmed
or corrected.

## The rules, by regime

| Page | What it answers |
|---|---|
| [EU AI Act](results/eu_ai_act.md) | When a U.S. company is caught, which dates apply today, and what the Omnibus changed |
| [NIST](results/nist.md) | How a small team uses the framework, and why it matters although it is voluntary |
| [U.S. laws](results/us_laws.md) | Who each state or city law binds, its penalty, what starts on January 1, 2027, and what is under challenge |

## LegacyBridge before those rules

- [The classification](results/legacybridge_classification.md): **not high-risk in the EU as it is used today.** 22 of the 73 entries apply, 34 would
  apply only if the use changed, and 17 do not apply.
- [The crosswalk](results/evidence_crosswalk.md): what covers the 22 that apply. None is fully covered: 16 are partial and 6 are gaps. The first gap
  to close is the notice that tells users that they are dealing with AI.

The verdicts are data, in [legacybridge.json](systems/legacybridge.json). [check_system.py](register/check_system.py) refuses an entry of the register without a
verdict, a claim without a file that shows it, and a gap without a next step. Another system can be assessed with its own file.

[build_pages.py](register/build_pages.py) writes the tables of the five pages from the register and the assessment, and CI fails when a page is out
of date.

## The register

One entry per obligation, in [eu.json](register/eu.json), [nist.json](register/nist.json) and [us.json](register/us.json), with
the shape of [schema.json](register/schema.json). [check_register.py](register/check_register.py) refuses:

- an entry marked `verified` whose source is not an official site of the European Union or of a U.S. government;
- a status that disagrees with the effective date;
- a review more than 180 days after the source was read, or 90 for a law that is scheduled, proposed or challenged;
- markup, links inside the text, characters outside plain English, and source links that are not plain `https`.

An official address does not prove that the entry says what the law says. That is the job of the review in activity 9.

## Run it

```bash
uv sync --only-group semana25
uv run --no-sync python semana-25/setup/check_environment.py
uv run --no-sync python semana-25/register/check_register.py --fresh
uv run --no-sync python semana-25/register/check_system.py
uv run --no-sync python semana-25/register/build_pages.py
uv run --no-sync python semana-25/register/build_map.py
uv run --no-sync python semana-25/register/filter_register.py --check
uv run --no-sync python -m pytest -q semana-25/tests
```

- [`eval-semana-25`](../.github/workflows/eval-semana-25.yml) runs on pull requests of any week, because LegacyBridge's
  assessment cites their files.
- [`freshness-semana-25`](../.github/workflows/freshness-semana-25.yml) runs every Monday and on this week's pull requests. It fails
  when an entry is past its review date, or is still marked as scheduled after it starts to apply.

`uv sync --only-group` replaces the packages of the active environment. Set `UV_PROJECT_ENVIRONMENT` to another folder to keep it.
