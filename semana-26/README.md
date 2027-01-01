# Week 26: the impact assessment of LegacyBridge

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

Who LegacyBridge affects, what could go wrong for them, and what is done about it, following ISO/IEC 42005, ISO/IEC 23894 and ISO/IEC 42001. The plan,
with its decisions and log, is [Fas6Sema26.md](Fas6Sema26.md).

> **Not legal advice, and not a certification.** Nothing here says that LegacyBridge or the lab conforms to an ISO standard.

**Status: complete.** Criterion 26 is met, with the notes under [Limitations](#limitations).

## The result

- **18 harms to seven groups of people: 3 are high today.** A private note can reach the wrong employee. A client could cut jobs with the time saved, or use the
  system to judge its staff.
- **The proposed decision: do not go ahead with a real client yet.** First the treatments, with evidence. Then a pilot of three months, with questions only.
- **None of the 38 controls of ISO/IEC 42001 is fully covered.** The technical side has something to show. What is missing is an organization: names, signatures, goals and
  audits.
- **The assessment found three defects that the pass rates had hidden:** the approver's missing view, English questions answered in Spanish, and a list of products to
  reorder that left one out, in two of five runs. The three are [fixed](results/defects.md) and [verified live on AWS on 2026-12-30](results/live_aws.md). That evidence lowered four ratings; the other fourteen stay as they were.
- **Week 27 added evidence and lowered no rating.** The notice that it is AI is in the code, and two small live tests found new errors: a supplier chosen for its
  country, and an invented profit margin. Seven harms and five controls cite it.

## What is here

| Document | What it answers |
|---|---|
| [Impact assessment](results/impact_assessment.md) | What the system is, who it affects, the benefits, the harms, what to do about each one, and the decision to sign |
| [Model card](results/model_card.md) | What it is for, how well it works, its known errors and what was never measured |
| [The 38 controls](results/statement_of_applicability.md) | For each control and clause of ISO/IEC 42001: why it applies, what covers it and what is missing |
| [Energy](results/energy.md) | How much a question may use, as a range with its assumptions |
| [AI policy](governance/ai_policy.md), [forbidden uses](governance/forbidden_uses.md), [literacy plan](governance/literacy_plan.md), [incident procedure](governance/incident_procedure.md) | The governance documents, all drafts. The last one has the way to switch the agent off |
| [Blank assessment for clients](template/README.md) | The same form, empty, with help for each field and an invented example |
| [The three defects](results/defects.md) | Why each one happened, how it was fixed, and what the live run showed |
| [The live run on AWS](results/live_aws.md) | The results of 2026-12-30, its cost, and the ratings it changed. The plan and steps are in [live_run.md](results/live_run.md) |
| [Sources](results/sources.md) and [review](results/review.md) | What confirms each clause, and what the independent reviews found |

## How it works

The assessments are data, and the pages are generated from them:

| Data | What refuses a wrong one | Its page |
|---|---|---|
| [legacybridge.json](assessments/legacybridge.json) | [check_assessment.py](toolkit/check_assessment.py): a clause left out, a claim without a file, a group with no benefit and no harm, or a harm that stays high without the decision naming it | [build_assessment.py](toolkit/build_assessment.py) |
| [controls.json](assessments/controls.json) | [build_controls.py](toolkit/build_controls.py): a control without a verdict, a claim without a file, or a gap without a next step | The same command |
| [assessment_schema.json](toolkit/assessment_schema.json) | Its tests | [build_template.py](toolkit/build_template.py) makes the blank form and its guide |
| [references.json](toolkit/references.json) | [check_references.py](toolkit/check_references.py): an unknown standard or source, a repeated clause, or a text long enough to be a copy | – |

**The checks do not read the evidence.** They see that a file exists, not that it says what the claim says. That is the job of the review.

## Run it

```bash
uv sync --only-group semana25
uv run --no-sync python semana-26/toolkit/check_references.py
uv run --no-sync python semana-26/toolkit/check_assessment.py
uv run --no-sync python semana-26/toolkit/build_assessment.py
uv run --no-sync python semana-26/toolkit/build_controls.py
uv run --no-sync python semana-26/toolkit/build_template.py
uv run --no-sync python -m pytest -q semana-26/tests
```

After a change in the data, add `--write` to the three `build_` commands. The packages are week 25's. `uv sync --only-group` replaces the packages of the active
environment. Set `UV_PROJECT_ENVIRONMENT` to another folder to keep it. [`eval-semana-26`](../.github/workflows/eval-semana-26.yml) runs the same on pull
requests.

## Limitations

- **Nobody has signed** the decision or the governance documents, and most of the 18 treatments have not been done. Three had a first live measurement on 2026-12-30.
- **Nobody affected was consulted.** The ratings are the lab's own judgment, on synthetic data and with no client.
- **The ISO texts were not bought.** The clause numbers and topics are confirmed, and the full wording was not read.
- **The switch that turns the agent off was never tried** on the deployed system.
- **The reviewers were AI agents,** not auditors or lawyers.
- It covers the AWS deployment. The port to Google Cloud appears only for comparison.

## Hand-off to weeks 27 and 28

**Week 27, responsible AI,** receives:
- the notice that it is AI and the mark on generated text;
- the harms about bias, privacy and offensive text, and the tests that they need: fairness, and dangerous requests;
- the review of suppliers and contracts, which controls A.4.4, A.10.2 and A.10.3 also ask for.

Its [evidence](../semana-27/results/handoff.md) was added to this week's assessment and controls on 2026-12-31.

**Week 28, the ISO/IEC 42001 Lead Implementer course,** receives the [38 controls and the clauses](results/statement_of_applicability.md), as a worked example to read
again with the full text of the standard.

**With no date yet:** the second factor at sign-in, a test of the switch, and a live run of the language fix on Google Cloud.
