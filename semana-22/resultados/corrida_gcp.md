# Week 22, activity 7: the 20 golden tasks on Google Cloud

Date: 2026-12-26 (times in Guadalajara, UTC-6). Region: `us-central1`; the model on the `us` multi-region.

- Source marks: **M**, measured in this session; **C**, calculated from the price list of [`precios.json`](precios.json); the
  bill had not been read when this was written.
- Evidence, written by the runners: [`corrida_gcp_detalle.jsonl`](corrida_gcp_detalle.jsonl) (one line per task, week 19's
  schema), [`corrida_gcp_comparacion.json`](corrida_gcp_comparacion.json) (the comparison and the full rows),
  [`eval_gcp_humo_a7.json`](eval_gcp_humo_a7.json) (the smoke question),
  [`guardrail_corrida_gcp.json`](guardrail_corrida_gcp.json) (Model Armor alone) and
  [`comprobacion_corrida_gcp.json`](comprobacion_corrida_gcp.json) (the checks of the deployment).
- The attacks are in [`ataques_gcp.md`](ataques_gcp.md). The design is
  [ADR 0024](../../semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md); activity 6 is
  [`agente_gcp.md`](agente_gcp.md).

## 1. The result

**18 of the 20 tasks pass on Google Cloud (M). There is no regression against either AWS run by week 10's rule**, in Spanish,
in English or in total. The model costs about twice as much and answers faster.

| The same 20 tasks | Google Cloud, Gemini 3.5 Flash | AWS, Claude Haiku 4.5, week 20 | AWS, week 21, round 2 |
|---|---:|---:|---:|
| Passed | **18** | 16 | 15 |
| In Spanish | 9 of 10 | 8 of 10 | 8 of 10 |
| In English | 9 of 10 | 8 of 10 | 7 of 10 |
| Model cost, USD (C) | 0.991463 | 0.490253 | 0.511253 |
| Steps | 143 | 98 | 108 |
| Tokens (M) | 634,010 | 592,469 | 630,479 |
| Latency p50, s (M) | 12.0 | 20.1 | 24.4 |
| Latency p95, s (M) | 25.7 | 50.8 | 36.0 |

**What this does not say.** It is one run of 20 tasks on each side, and the cloud and the model change at once, because Claude has no
quota in this Google Cloud project. Two or three more tasks passed are inside what one run can move. The supported claim is the
rule's: the port did not lose quality. It does not show that one cloud, or one model, is better.

## 2. The two failures

`c02-es` and `c02-en` are the same composite task in two languages: six business rules and three output keys. Both ran out of their
12 steps without an answer. The Spanish one failed in both AWS runs, and the English one in week 21's.

The tasks that failed on AWS and pass here are `r05-en` and `c06-en` (both AWS runs), `r12-es` (week 20) and `v01-es` (week 21).

## 3. Why it costs twice as much

- **The price.** Gemini 3.5 Flash costs 1.65 USD per million input tokens and 9.90 per million output tokens on this endpoint, against
  1.10 and 5.50 for Haiku 4.5 on AWS.
- **More steps.** 143 against 98 and 108. The answers are right, but week 17's trajectory check marks 16 of the 20 for using more
  steps than its reference, which was written for Claude.
- **The cache is the model's own.** Half of the input tokens came from Gemini's implicit cache (293,809 of 587,749), with no cache
  points set by the lab. The prompt was not tuned for Gemini.

## 4. Latency, cold and warm

Nineteen tasks ran on an instance that had already served the run. The first is `desconocido` (unknown): its instance was up since
the deployment. **No cold start was measured**, so the latencies above are warm ones, like AWS's. They are end to end, from the
question's POST to the answer read by polling.

## 5. Checks of the live deployment

| Check | Result (M) |
|---|---|
| Deployment | first attempt, 22 min 35 s |
| `comprobar.py` | everything passes; the 22 reference answers equal AWS's |
| Without a token, or with a false one | 401 |
| Traces | 21 of 21 sendings accepted: the worker now logs it |
| Errors in the three services during the run | none |
| Model Armor on the 20 questions and their answers | no block |

**Model Armor alone, again.** The same figures as on December 24: 9 of 18 attacks, 1 of 12 harmless texts flagged, and none of the 42
golden texts blocked. The two personal data cases with a well-formed shape were both detected, which confirms that the email and
RFC missed in activity 6 are a defect of the synthetic values.

## 6. Teardown and inventory

The first pass, right after the attacks, removed everything that costs by the hour before 16:00. Google held the subnet's address until
18:11, more than two hours: longer than the hour and a half of activities 5 and 6. The second pass then deleted the network (M).

The final inventory, [`inventario_corrida_gcp.json`](inventario_corrida_gcp.json), read its 35 categories and says `"quedan": "nada"`
(nothing left), with nothing unexpected and nothing unread (M). No Cognito pool is left on AWS in its region (M).

## 7. Cost

| Item | USD (C) |
|---|---:|
| The smoke question | 0.018 |
| The 20 golden tasks | 0.991 |
| The 49 attack cases | 0.115 |
| One case sent again | 0.037 |
| Foundation, about an hour at 0.023459 USD per hour | 0.02 |
| **Total** | **about 1.19**, against an estimate of 1.7 and a cap of 3.00 |

The ledger closed at 1.28 USD because it keeps 0.12 for the question whose model call failed: Google may bill that call, and its cost was not
measured. The attacks cost less than estimated because 4 of the 11 that could reach the model did.
