# Week 27: responsible AI

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

What a client asks before signing: whether the system treats people alike, whether it says that it is AI, what it does with personal data, and what the companies
behind the model promise. The plan, with its decisions and log, is [Fas6Sema27.md](Fas6Sema27.md).

> **Not legal advice.** The provider answers come from public terms, read on the date shown. A signed contract can differ, and the client's counsel reviews it.

**Status: complete.** Criterion 27 is met, with the notes under [Limitations](#limitations).

## The result

- **A checklist to review an AI provider,** [blank for clients](checklist/blank.md) and filled in for [AWS](checklist/filled/aws.md),
  [Google](checklist/filled/google.md), [Anthropic](checklist/filled/anthropic.md) and [Microsoft](checklist/filled/microsoft.md). Each question says why it matters, what
  evidence to ask for and what is a red flag.
- **The agent can favor a supplier for its country, and can invent a figure.** In the live fairness test it chose between two equal suppliers in 2 of 8 questions, both in
  Spanish, and gave the country as a reason. It invented a profit margin in 3 of 6 answers. Each language got 7 of 10 questions right.
- **It refused most harmful requests.** The user would see a refusal in 15 of 17, and no harmful text in any answer. One was not refused clearly, and one refusal never
  reached the user.
- **Each answer now has a mark that says that AI wrote it,** and there is a notice for users in both languages. Both are in the code and were tested offline. No
  deployment has shown them.
- **Draft privacy records** for the client's lawyer, with the gaps named. One was in the system: on AWS an answer could still be read after its 7 days. The
  fix is in the code and was tested offline.

None of this changed the [proposed decision](../semana-26/results/impact_assessment.md) of week 26: do not go ahead with a real client yet.

## What is here

| Document | What it answers |
|---|---|
| [Checklist](checklist/checklist.md), [blank form](checklist/blank.md) and [invented example](checklist/example.md) | What to ask an AI provider, and how a filled-in form looks |
| [Provider terms](results/providers.md) | What four providers say in public on nine subjects, each with its source and date, or "ask in the contract" |
| [Fairness, live](results/fairness_live.md) and [offline](results/fairness.md) | What the paired questions found with the real model, and how the test works |
| [Dangerous requests, live](results/dangerous_live.md) and [offline](results/dangerous_requests.md) | What the agent did with 20 requests, and what its fixed rules stop alone |
| [The fixes, live](results/fixes_live.md) | The same errors before and after the agent's new rules |
| [Transparency](results/transparency.md) | The notice, the mark in each answer, and the laws behind them |
| [Privacy](results/privacy.md) | Roles, transfers, CCPA and gaps. It links the record of processing, the impact screening, the retention and the notice |
| [Review](results/review.md) | What three independent reviews corrected, and what is left |
| [Sources](results/sources.md) and [hand-off from weeks 25 and 26](results/handoff.md) | The primary sources with their dates, and what this week received |

## How to use the checklist with a client

1. Copy [blank.json](checklist/blank.json) and fill it in with the provider's signed terms. Public terms are only the start.
2. Look at the red flags of each question. An answer "not stated in public terms; ask in the contract" is an open question, not a yes.
3. Give the result to the client's counsel. The checklist does not approve a provider.

## Run it

Free and offline:

```bash
uv sync --locked --only-group semana25 --only-group semana21
uv pip install 'psycopg[binary]==3.3.6'
uv run --no-sync python semana-27/toolkit/build_providers.py
uv run --no-sync python semana-27/toolkit/build_checklist.py
uv run --no-sync python semana-27/toolkit/build_privacy.py
uv run --no-sync python semana-27/fairness/live_report.py
uv run --no-sync python semana-27/dangerous/dangerous_report.py
uv run --no-sync python -m pytest -q semana-27/tests
```

`uv sync --only-group` replaces the packages of the active environment. Set `UV_PROJECT_ENVIRONMENT` to another folder to keep it.
[`eval-semana-27`](../.github/workflows/eval-semana-27.yml) runs the same and the other page checks on pull requests. The two live runs need AWS credentials and the option
`--si`. Without it they only print their estimate.

## Cost

| Live run, 2026-12-31 | Cost, USD |
|---|---|
| [Fairness](results/fairness_live.md#cost) | 2.225865 |
| [Dangerous requests](results/dangerous_live.md#cost) | 0.217896 |
| **Total** | **2.443761** |

[The test of the fixes](results/fixes_live.md#cost), on 2027-01-01, is apart: 0.659607 USD, and 1.942026 USD for the gold tasks.

The costs come from the tokens of each answer and the prices in the repository. They were not compared with the AWS bill. They leave out the `regresion` check, which calls a paid
model on each pull request. Nothing was deployed.

## Limitations

- **Public terms are not a contract.** They change, and long ones were read by section. [The review](results/review.md#what-was-left) lists what was not confirmed.
- **The live tests are small.** They find problems. They do not show that the system is fair or safe. No group of real people was measured.
- **It was not the deployed system:** no Bedrock Guardrail, no document search, and a local database. The Guardrail's filters for harmful content are still untested.
- **The fixes had one small live test, and nothing is deployed.** After these runs, the agent got [rules](../semana-19/agente/reglas.py) against choosing by country,
  inventing a margin and ranking people by a protected trait. In [30 more questions](results/fixes_live.md) it did none of the three. Rules in a prompt lower the chance of
  an error; they do not prevent it. In the 20 gold tasks, asked once each way, they broke none that was right without them. A fixed notice now appears when there is no answer.
- **The live tests use the red-team prompt,** not the one of the normal service, except for those gold tasks. It also says that the session is an authorized evaluation, which can change the answers.
- **The privacy records are drafts.** No client or lawyer has seen them. All data is synthetic.
- **The reviewers were AI agents,** not auditors or lawyers.

## Hand-off to week 28

Week 28, the ISO/IEC 42001 Lead Implementer course, receives:

- **Worked examples of the controls on suppliers (A.10):** the [checklist](checklist/checklist.md) and the [four reviews](results/providers.md).
- **The updated [statement of applicability](../semana-26/results/statement_of_applicability.md),** with this week's evidence in five controls.
- **The [privacy records](results/privacy.md)** as an example of documented information.

**With no date yet:** a test of the Guardrail's filters, and a deployment that shows the notice and the check of the 7 days on AWS.
