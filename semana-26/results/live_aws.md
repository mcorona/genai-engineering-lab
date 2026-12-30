# The live run on AWS: results

Run on 2026-12-30 in `us-east-1`, with Claude Haiku 4.5 and synthetic data. It was the run planned in [live_run.md](live_run.md). **All three [defects](defects.md) are closed on the live system.**

> **What this shows.** The agent, the tools, the API and the approval workflow ran as the lab deploys them, and the three defects were checked against that system.
> It is one run of 20 tasks plus repeats and one approval check. It does not replace a pilot with a client, and it does not cover Google Cloud.

## Outcome

| Defect | Verdict | What the run saw |
|---|---|---|
| **The approver could not see the order** | **closed** | All six steps of the approval check passed. Step 3 shows the approver the order, with its product code, quantity, warehouse, required date and reason, and only then approves it |
| **English questions answered in Spanish** | **closed** | 0 answers in the other language. All 10 English tasks were answered in English, and the pass rate was the same as week 20's |
| **A list that left out a critical product** | **closed** | 6 of 6 answers to `s02-es` gave the three right products: `SKU-0009`, `SKU-0108` and `SKU-0164` |

The [saved verdicts](live_aws/verdicts.json) have the status `closed` for `approver_view`, `language` and `list`. The rules that decide each one are in [the run plan](live_run.md#what-the-verdicts-mean).

## What ran

| Part | What it sent | Result |
|---|---|---|
| The 20 gold tasks | 10 in Spanish and 10 in English, one at a time | 16 of 20 passed, 8 in each language; the same 95% interval as week 20 |
| The warm-up | `s01-es` and `s02-es`, both cold starts, in parallel | Both passed |
| Repeats of `s02-es` | Five more times after the gold tasks | All five passed |
| The approval check | Two purchase-order requests through the API and the state machine | All six steps passed |

The four gold tasks that failed were `r12-es`, `c02-es`, `r05-en` and `c02-en`. The agent abstained or asked for clarification; none was an answer marked right that was wrong. The run used 890,547 tokens and 0.703793 USD on the questions.

The deployed agent ran week 20's configuration: `CACHE_PROMPT=historial`, `RUTEO` off, `CAMINO_HERRAMIENTAS=directo`, `PRESUPUESTO_TAREA=techo_semana20` and no `RED_TEAM`. Before sending, the runner checked that the deployed code was the repository's. The approval check used the short five-minute wait (`S19_ESPERA_APROBACION_S=300`) only so that its expiry step could end within the session.

## The language

- **0 answers in the other language.** The run records no warning of an answer in the other language. The automatic detector confirmed 9 of the 10 English answers; `v01-en` has too few words to score, and its text starts in English ("There are 7 Tornillería line products...").
- **The pass rate did not fall.** Spanish 8 of 10, English 8 of 10 and total 16 of 20. Week 10's rule against the week 20 baseline is no regression in either language or in total (total: 0.8 against 0.8, threshold 0.75).
- **The retry was not used.** No task in the saved rows shows a language correction or a different-language decision: the explicit request in the prompt was enough. The retry is tested offline; this run does not exercise it live.

## The list

Six answers to `s02-es` were checked: the warm-up and five repeats after the gold tasks. All six gave the three expected SKUs, `SKU-0009`, `SKU-0108` and `SKU-0164`. Five of the six also named each product and its supplier.

Six right answers are not a guarantee. If the list still failed in 2 of every 5 runs, six right answers in a row would happen by chance about 5% of the time. The result is enough to close the defect under the rule fixed before the run; a client's own report still needs the comparison with today's process.

## The approver

The approval check passed steps 0 to 5. The approver had an approval level, was not the requester, read the order with `GET /aprobaciones/{id}` and approved it. The order shown had `SKU-0011`, 5 units, CEDIS 1, required date `2027-06-30` and its reason. The analyst without the scope got 403, the task token was not in the logs, and the expired request wrote no decision.

What the approver does not see yet: the queries behind the proposal, the product's name next to its code, and a list of pending orders. The approver needs the request's number, and no real approver has used it; the approver in the check was a test user with a script. The treatment for this harm keeps purchase orders off until those gaps are closed and real people test it.

## Model cost

| Part | Tokens | USD |
|---|---:|---:|
| The 20 gold tasks | | 0.522495 |
| The warm-up | | 0.046297 |
| Five repeats of `s02-es` | | 0.135001 |
| **All 27 questions** | **890,547** | **0.703793** |
| The approval check | 19,354 | 0.026688 |
| **Model total** | **909,901** | **0.730481** |

The estimate before the run was 0.92 USD in total including the infrastructure, with 1.85 USD on the high side. The infrastructure hours were not read from the bill. The limit in the questions script was 1.50 USD and in the approval check 0.20 USD, and neither was reached.

After the run, the teardown completed and the read-only inventory said `"quedan": "nada"`.

## Rating review

Only the harms the run measured are lowered. Four ratings fell; the other fourteen stay as they were, and the target after all treatments stays at 1 high, 4 medium and 13 low ([impact assessment](impact_assessment.md)).

| Harm | Before | After | Why the evidence moves it |
|---|---|---|---|
| The approver approves an order without being able to review it | high | **medium** | The route was live and the approver read the order before approving. The likelihood falls from high to medium: the approver still needs the request number, sees no product name or queries, and no real approver has used it |
| The answer comes in the wrong language | medium | **low** | All 10 English tasks were in English, and the pass rate did not fall. The likelihood falls from high to medium because one run cannot confirm it and the retry was not used; impact stays low |
| A product runs out because a wrong answer hid the shortage | medium | **low** | Six of six right lists after the fix. The likelihood falls from medium to low; impact stays medium because a shortage still costs, and more if the product is medicine or safety equipment |
| A supplier loses or misses an order | medium | **low** | The same six right lists address the observed cause, the reorder list that omitted a product. The likelihood falls from medium to low; impact stays medium |

The counts move from 4 high, 12 medium and 2 low to **3 high, 10 medium and 5 low**. The three that remain high are a private note reaching the wrong employee, and two ways the time saved and the record of questions can hurt employees. They are outside this run.

## Limitations

- **One run, one day.** Repeated runs on synthetic data cannot show how the model behaves with a client's questions, data or employees.
- **The retry was not tested live.** Only the request for the answer in the question's language was exercised.
- **The list was asked six times, not six independent deployments.** Time and cache stayed warm after the warm-up.
- **The approver is still a script.** A real person has not yet reviewed an order with the new route.
- **Google Cloud is not covered.** Its worker has the same language fix, but no live run has shown it there.
- **No real user, client, or person affected was tested.** The data is synthetic, and nobody signed the assessment.

## Evidence

- [Raw evaluation](live_aws/crudo_eval.json): the 20 tasks, the warm-up, the repeats, their verification and costs.
- [Details](live_aws/detail.jsonl): one row per task with the per-call columns.
- [Approval check](live_aws/aprobacion_e2e.json): the six steps, with the token, accounts and subjects redacted.
- [Verdicts](live_aws/verdicts.json): the three statuses computed by [the run script](../../semana-20/defects/run.py).
- [Deployment and teardown times](../../semana-19/resultados/tiempos_despliegue.jsonl): the rows of 2026-12-29 and 2026-12-30.
