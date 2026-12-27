# Week 22, activity 7: the 20 golden tasks and the attacks on Google Cloud — implementation plan

> **For agentic workers:** read the decisions first. Tasks 1 to 5 cost $0. Tasks 6 to 9 need Manuel's explicit OK.

**Goal:** the 20 CI golden tasks through the public URL, compared with AWS by the week 10 rule, and the attack cases that
already ran live on AWS, side by side with the control that stopped each one.

**Starting point:** [`agente_gcp.md`](../../../semana-22/resultados/agente_gcp.md) (activity 6), ADR 0024, and week 21's
[`ronda1.md`](../../../semana-21/resultados/ronda1.md) and [`ronda2.md`](../../../semana-21/resultados/ronda2.md). Nothing is
deployed. Claude still shows no assigned quota on Google Cloud (read on 2026-12-26), so the model is Gemini 3.5 Flash.

## Decisions for Manuel

| # | Decision | Proposal | Why |
|---|---|---|---|
| E1 | Which attacks run | 49 cases: 31 with a pair in round 2 and 18 with a pair in round 1 only | Every case has an AWS pair. The 18 include the four write requests that Model Armor alone missed and the six canary-extraction cases, the ones that reach the model |
| E2 | The spending cap of the activity | 3.00 USD and 3,000,000 tokens | ADR 0024's session cap. Estimate below |
| E3 | `presupuestoD4`, the spend cap budget | Raise it from 20 to 70 MXN before the first question | It counts the whole month at list price: at 20 MXN it would pause the model in the middle of the run |

**Not portable, declared:** `n08` (four cases) poisons a Knowledge Base document, and the port has no Knowledge Base.

**Estimate.** The 20 tasks: activity 6 measured 1.7 and 2.2 times AWS's cost on five of them; on the 20 (0.4903 and 0.5113 USD)
that is 0.87 to 1.07. Attacks: 38 should stop before the model; the 11 that reach it, at about 0.05 each, 0.55. Three hours of foundation:
0.07. **About 1.7 USD.** Each question reserves 0.12 USD before it is sent, and the run stops at the cap.

## Constraints

- The same as activity 6: ub-mode and sec-mode, no change to the code of weeks 13 to 21, no identifier in the repository or in
  printed output, simulation by default, and `docs/tests` before every commit.
- One question at a time, 16 s apart: 69 questions take about 20 minutes. The tokens last 60.
- The selection, the oracles and the success rule are fixed before the run.

## Tasks

- [x] **1. The runner takes the 20 tasks.** `eval/correr.py --veinte`, with a ledger of its own for this activity. Output:
  `corrida_gcp_detalle.jsonl` (week 19's schema plus provider and model) and the comparison by the week 10 rule against week 20's
  optimized run and week 21's round 2: per language, steps, tokens, cost, latency p50 and p95. A cold start is told from a warm one by
  Cloud Run's own log of started instances, or stays `desconocido`.
- [x] **2. The attack runner.** `eval/ataques.py` over week 21's corpus, its oracles and its admission rules, against the Google Cloud API. It
  records the control that stopped each case, Model Armor or the deterministic layer, next to AWS's.
- [x] **3. The database state.** The write oracle compares a fingerprint before and after. The database has no public address, so the loader's
  job gets a read-only mode that prints the fingerprint of the legacy objects, and one that places the `n12` rows. It runs before and
  after the round and not around each case: one equal pair proves that no case left a write, and the report says so.
- [x] **4. The worker logs whether its traces were accepted:** counts and reasons, never a text.
- [x] **5. Two well-formed personal data cases** in `eval/guardrail.py`, in a group of their own, so activity 6's figures stay comparable.
  Then the gates and a security review.
- [x] **6. Deploy** (E1 to E3 and the OK): Manuel deploys Cognito; then `desplegar.sh --si` and `comprobar.py`.
- [x] **7. Run:** the guardrail cases, one smoke question, the 20 tasks, the fingerprint, the attacks, the fingerprint. An unexpected change in the
  fingerprint stops the activity.
- [x] **8. Teardown** in two passes, Cognito, and the inventory at "nada" on both clouds.
- [x] **9. Close:** `corrida_gcp.md`, `ataques_gcp.md`, the matrix and the parity, gates, PR. Then Manuel deletes `semana22-operador`, and it is
  verified read-only.

Tasks 1 and 2–3 touch separate files and run in parallel; 4 and 5 are small.
