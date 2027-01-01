# Week 25: the regulatory map for AI systems

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

The rules that reach a GenAI system built in the U.S. and used in Europe, read for a company that uses AI: the EU AI Act, the
NIST AI Risk Management Framework and U.S. state laws. The result will be a one-page map for clients, applied first to
LegacyBridge. The plan, with its decisions and log, is [Fas6Sema25.md](Fas6Sema25.md).

> **Not legal advice.** This material orients a client and their counsel. The classification of any system is for review by the
> client's counsel.

**Status: complete.** The register has 74 entries: 27 for the EU, 16 for NIST and 31 for U.S. laws. LegacyBridge is classified against each one, and the
one-page map and the client questionnaire come from the same data. Every entry was [reviewed](results/review.md) against its official text, except Illinois's proposed
rules, which were read in a state agency's summary. A short version
for clients is the [case study](../case-studies/regulatory-map.md).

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
| [U.S. laws](results/us_laws.md) | Who each state or city law binds, its penalty, what started on January 1, 2027, and what is under challenge |

## LegacyBridge before those rules

- [The classification](results/legacybridge_classification.md): **not high-risk in the EU as it is used today.** 22 of the 74 entries apply, 34 would
  apply only if the use changed, and 18 do not apply.
- [The crosswalk](results/evidence_crosswalk.md): what covers the 22 that apply. None is fully covered: the 22 are partial. [Week 26](../semana-26/README.md) wrote
  the documents that were missing, and [week 27](../semana-27/Fas6Sema27.md) the notice that it is AI, the tests and the review of the providers' public terms. The first
  thing to close is to show that notice in a deployed system.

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

An official address does not prove that the entry says what the law says. That is the job of [the review](results/review.md).

**How to keep it fresh.** When the weekly check fails, read the entry's source again, correct the entry, and set `read_on` and `review_by`. Then run
`build_pages.py --write` and `build_map.py --print`, and commit the pages and the PDF. On January 1, 2027, 13 entries changed from `scheduled` to
`in_force`. The next dates are Colorado's review on January 18, 2027, after its rules start, and the EU's on December 2, 2027.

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

## Limitations

- It is not legal advice, and no lawyer has reviewed it.
- Sector rules, the national laws of EU member states, the AI laws of other U.S. states and general privacy law are out of scope.
- [What is not settled](results/sources.md#what-is-not-settled): Colorado's enforcement, the challenge to California's AB 2013, and Illinois's rules.
- LegacyBridge's assessment is the lab's own judgment, on synthetic data and with no client.

## Hand-off to week 26

Week 26 covers ISO/IEC 42001, ISO/IEC 23894, model cards and impact assessments. It receives:

- **The register and its schema**, so the impact assessment and the ISO controls cite the same entries.
- **LegacyBridge's open work for week 26:** an AI literacy plan, a list of forbidden uses, an AI policy with roles, an impact assessment and a model card, an
  incident procedure with a way to switch the agent off, and an estimate of energy use.
- **For week 27:** the notice that it is AI, the mark on generated text, the fairness test, the test of dangerous requests, privacy, and the contracts with model
  providers.
- **The crosswalk**, ready to be mapped to the controls of ISO/IEC 42001, Annex A.
