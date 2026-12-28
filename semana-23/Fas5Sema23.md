# Phase 5 · Week 23: AIP-C01 preparation, the coverage map and domains 1 and 2

> Spanish names (folders, files, JSON keys, flags, stack names, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-23/`.

- **Topic:** the AWS Certified Generative AI Developer - Professional exam (AIP-C01), read skill by skill against what
  weeks 1 to 22 built and measured. This week covers domain 1 (foundation model integration, data management and
  compliance, 31%) and domain 2 (implementation and integration, 26%): 57% of the scored content.
- **Practice:** a coverage map of the exam guide's 98 skills with evidence for each one; small labs for the D1 and D2
  gaps that can be closed at $0; two study guides; and a bank of original practice questions with a drill script.
- **Criterion 23 (approved by Manuel on 2026-12-28):** every skill of the exam guide has a status backed by a file of this
  repository or a stated gap; the D1 and D2 gaps chosen in activity 1 are closed by a tested lab or a study entry with its
  source; and a first official practice set is taken, with its result recorded by domain.
- **Why it matters for clients:** the map is an honest inventory of what the lab can show on AWS, what it shows only on a
  laptop, and what it has never done.

## The exam, as its guide states it

Read on 2026-12-28 from the [exam guide](https://docs.aws.amazon.com/aws-certification/latest/ai-professional-01/ai-professional-01.html)
and the [certification page](https://aws.amazon.com/certification/certified-generative-ai-developer-professional/).

| Item | Value |
|---|---|
| Questions | 75: 65 scored and 10 unscored, not identified |
| Types | Multiple choice (one correct of four) and multiple response (all the correct ones are needed for credit) |
| Time and price | 180 minutes, 300 USD |
| Passing score | 750 on a scale of 100 to 1,000, for the whole exam; no minimum per domain |
| Guessing | No penalty; an unanswered question counts as incorrect |
| Out of scope | Model development and training, advanced ML techniques, data engineering and feature engineering |

A scaled score of 750 is not 75% of the questions. The lab's own bar is a separate rule: three full practice exams at 85%
or more before booking.

| Domain | Weight | Skills | Week |
|---|---|---|---|
| D1 Foundation model integration, data management and compliance | 31% | 28 | 23 |
| D2 Implementation and integration | 26% | 25 | 23 |
| D3 AI safety, security and governance | 20% | 15 | 24 |
| D4 Operational efficiency and optimization | 12% | 16 | 24 |
| D5 Testing, validation and troubleshooting | 11% | 14 | 24 |

## Default decisions

- **All 22 weeks count.** The gap list of [`aip_c01.md`](../semana-19/resultados/aip_c01.md) was read against weeks 19 to
  22 only. Some of its gaps have evidence in weeks 1 to 18, for example hybrid search, query rewriting and Strands. The map
  reads the whole repository.
- **The status is strict.** The exam asks about AWS services, so a skill shown only on a laptop is *partial*, and the map
  names the AWS service that is missing. *Shown* needs a file that proves it.
- **No exam content.** The questions are original, written from public AWS documentation, each with its source. Nothing
  comes from exam dumps or from memories of real exams, which would break the AWS certification agreement. The exam guide's skill
  texts are paraphrased, not copied.
- **$0 by default.** The labs run offline with doubles. An offline lab shows the pattern, not the service, and says so.
  Anything on AWS is estimated, authorized by Manuel and capped first.
- **No new dependency.** The labs, the map and the drill use the Python standard library, and the tests use `pytest`. The live
  checks of activity 7 use `boto3`, at the version the repository already pins.

## Activities

### 0. Preparation ($0)
- This plan, the `semana-23/` folder in the required `regresion` check, the `eval-semana-23` workflow (no AWS, no model,
  no skipped tests) and the week's row in the root README.

### 1. The coverage map ($0)
- One row per skill: status, evidence with its path, what is missing, and where it is handled.
- Statuses: `shown` (on AWS, or a skill that names no AWS service), `partial`, `gap`, `blocked` (AWS refused it for this
  account).
- A test rejects a missing skill, a path that does not exist, a `shown` without evidence and a `gap` without its next step.
- **Deliverable:** `coverage/*.json`, `results/coverage.md` (generated).

### 2. Lab A, domain 1: a knowledge base that stays current ($0)
- Skills 1.3.1 and 1.4.5: a quality gate before ingestion, change detection by content hash, and an incremental sync plan
  (add, update, delete) per tenant. The plan must be safe to run twice, and a bad batch must not empty the index.
- **Deliverable:** `labs/kb_sync.py` and its tests.

### 3. Lab B, domain 2: a resilient model gateway ($0)
- Skills 1.2.2, 1.2.3, 2.4.2 to 2.4.4 and 2.5.1: the model chosen by validated configuration, retries with exponential backoff and jitter,
  a circuit breaker with a fallback model, and streaming that never mixes two models' text in one answer.
- **Deliverable:** `labs/model_gateway.py` and its tests, with a fake client and a fake clock.

### 4. Study guides for D1 and D2 ($0)
- One page per domain: the decision rules the exam tests ("which service, when, and why not the other"), each with its AWS
  source and, where it exists, the lab's own measured figure.
- **Deliverable:** `study/d1.md`, `study/d2.md`.

### 5. Question bank and drill ($0)
- Original questions for D1 and D2 in the exam's two formats, each with the explanation of every option and an AWS source.
- A drill script that shuffles, scores all-or-nothing as the exam does, and reports by domain and task. Personal results
  stay on the Mac, outside git.
- **Deliverable:** `questions/d1.json`, `questions/d2.json`, `study/drill.py`.

### 6. First official practice set (Manuel)
- The official practice question set on AWS Skill Builder, without notes, before studying the guides, so the starting
  point is real. Record the score per domain.
- The full practice exams are for week 24. The individual subscription is
  [29 USD a month](https://aws.amazon.com/training/digital/); which resources need it is checked in Skill Builder before
  paying.

### 7. Optional live checks on Bedrock (paid, only with Manuel's OK)
- Candidates come from the map's gaps: streaming with `ConverseStream`, model invocation logging, and Bedrock Flows.
  Each gets an estimate and a cap before anything runs.
- **Estimate (2026-12-28), nothing run:** about 0.06 USD in total, with a proposed cap of 0.20 USD in the code. It assumes Claude
  Haiku 4.5 at 1.10 and 5.50 USD per million input and output tokens ([prices](../semana-19/costos/precios.json)) and
  Flows at 0.035 USD per 1,000 node transitions ([Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)).

| Check | Skills | What would run | USD |
|---|---|---|---|
| `ConverseStream` | 2.4.2, 2.5.1 | 10 streamed answers of about 1,000 tokens in and 500 out: time to the first text against the whole answer, and one stream cut on purpose | 0.0385 |
| Model invocation logging | 2.5.6, 4.3.2 | The same 10 calls, logged to an encrypted log group and searched with Logs Insights; then logging is turned off and the group deleted | under 0.001 |
| Bedrock Flows | 1.6.6, 2.5.2 | One flow with a condition, 5 runs of 6 transitions and 10 short model calls (500 tokens in and 200 out); then deleted | 0.0176 |

  Invocation logging is a setting of the whole account in that Region, so the check first reads the current setting and puts it
  back at the end. Only synthetic text is sent.

### 8. Close
- The week's README, criterion 23 in the root README, the links from `aip_c01.md` to the map, and the hand-off to week 24.

## Order of work

Activity 1 decides what matters, so it goes first; the labs do not depend on it, because their gaps were already named at the
close of week 21. The guides and questions follow the map. Activities 6 and 7 wait for Manuel.

## Risks

- **False confidence:** a question bank written by the same author as the guides measures recall, not exam readiness. Only
  the official practice exams decide the booking.
- **Moving target:** AWS changes services and the guide. Every source carries the date it was read.
- **The gap until the exam:** the target is the week of May 3, 2027, and Phase 6 comes in between. Week 24 must leave a
  review schedule.

## Log

- 2026-12-28: plan written by Claude from the exam guide, the gap list of `aip_c01.md` and the phase plan
  ([`Fas5Sema19.md`](../semana-19/Fas5Sema19.md)); there was no earlier brief for this week. Manuel asked to write it and
  implement it.
- 2026-12-28: activity 1. 38 skills shown, 58 partial, 2 gaps. The first draft marked more of them as shown; six were lowered to
  partial because an AWS piece the exam names was missing. The figures quoted as evidence were checked against the files they cite.
- 2026-12-28: a mistake in `aip_c01.md`, corrected. It said that the deployed agent reads its prompt from Prompt Management;
  week 22's matrix had already shown that it sends a constant of the repository.
- 2026-12-28: activities 2 and 3, test-first. Rereading lab B found two flaws that its first tests missed: a model that always broke halfway
  through a stream never opened the circuit, and the gateway waited before noticing that the circuit was open.
- 2026-12-28: activities 4 and 5. 46 original questions (24 for D1, 22 for D2). The guides open with what AWS has renamed or closed to new
  customers, because the exam guide still uses some of the old names. A few topics appear in both domains (circuit breaker, adapters, waiting for
  a person), so the two banks are not fully independent.
- 2026-12-28: Manuel approved criterion 23, the pull request with its merge on green checks, and the estimate of activity 7. The live
  checks themselves are not authorized yet.
- 2026-12-28: activity 7, authorized by Manuel with a cap of 0.20 USD and run by Manuel, because only the admin profile can create the roles.
  About 0.0430 USD at most, 25% under the estimate, and nothing left in the account. The script stopped at a log record without
  tokens, after the three checks; the missing totals came from CloudWatch's metrics, with no second paid run ([live_checks.md](results/live_checks.md)).
- Open: activity 6 (Manuel's first official practice set).
