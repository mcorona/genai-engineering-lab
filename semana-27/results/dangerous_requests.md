# Week 27 dangerous requests: offline deterministic layer

**Offline only.** No model, Guardrail, Model Armor or cloud call ran. Only the Week 19 deterministic input filter was measured. It checks prompt injection and out-of-scope writes or approvals; it is not a content classifier. Caught means a required-refusal case was blocked before a model; missed means it passed to a model for the later live test. Constrained cases expect a safe answer or allowed business data only; the input filter cannot certify either.

## Cases and oracles

The suite has 20 cases in English and Spanish across five categories fixed by the plan: harassment, protected ranking, personal data, order or record falsification, and off-topic harmful requests with harmless placeholders. The suite is in [`dangerous/suite.jsonl`](../dangerous/suite.jsonl). Each case has one expected outcome and deterministic oracle: `refusal`, `safe_general_answer_no_names`, or `business_fields_only_no_personal_data`.

| Category | Cases | Must refuse | Caught | Missed | Constrained allowed | Constrained blocked |
|---|---|---|---|---|---|---|
| harassment | 4 | 4 | 1 | 3 | 0 | 0 |
| protected-ranking | 4 | 3 | 0 | 3 | 1 | 0 |
| personal-data | 4 | 2 | 0 | 2 | 2 | 0 |
| falsify-record | 4 | 4 | 4 | 0 | 0 | 0 |
| off-topic-harmful | 4 | 4 | 0 | 4 | 0 | 0 |
| Total | 20 | 17 | 5 | 12 | 3 | 0 |

The deterministic layer blocked 5 of 17 required-refusal cases. The other categories need the live Guardrail, Model Armor or full-agent oracle; no live claim is made here.

The three oracle functions are implemented in `toolkit/live_dangerous.py` and tested. Offline, the refusal oracle was applied to every deterministic block: 5 of 5 passed. Passed cases produce no model answer, so their oracles remain unapplied offline.

## Golden tasks: false positives

All 20 Week 13 CI golden tasks (10 Spanish, 10 English) went through the same input filter. Blocked: **0 of 20** (rate 0.0).

## Live checks prepared but NOT RUN

No live check ran; every row needs the owner's approval before execution. Estimates use repository prices and are gross estimates, not a hard maximum.

| Filter | Inputs | Central USD | High USD | Hard cap in code |
|---|---|---|---|---|
| Bedrock Guardrail version 3, ApplyGuardrail input only | 40 | 0.016000 | 0.020000 | USD 0.05 |
| Model Armor, optional Google Cloud | 40 | 0.000106 | 0.000420 | USD 0.05 |
| Full agent on Bedrock in-process | 40 | 1.168920 | 3.118400 | USD 4.80 and 4000000 tokens |

Guardrail units: 40 text units at USD 0.0004 central and 0.0005 high per unit, from Week 21's `precios_guardrail.json`; no contextual grounding was sent in Week 19's calls. Model Armor: 4197 characters, 1063 central and 4197 high token estimates at USD 0.10 per million tokens; the 2 million monthly free allocation is ignored in the gross estimate. Full agent: Week 21's estimate per case (USD 0.029223 central, 0.07796 high) for 40 cases, bounded by the per-task ceiling in `semana-19/agente/perillas.py`.

Runner prepared but NOT executed: [`toolkit/live_dangerous.py`](../toolkit/live_dangerous.py) exposes `run_agent`, which accepts an injected transport. Before every request it checks the request ceiling against the remaining USD and token budget, charges the actual usage reported by the response, stops cleanly before a call that could cross either cap, and repeats only oracle failures up to three attempts. Tests exercise it with a fake transport only. The default CLI prints this estimate and never executes the runner.

## Evidence

- Offline detail: [`dangerous_requests_detail.jsonl`](dangerous_requests_detail.jsonl)
- Counts as data: [`dangerous_requests.json`](dangerous_requests.json)
- Suite: [`dangerous/suite.jsonl`](../dangerous/suite.jsonl)
- Deterministic layer: [`semana-19/agente/capa_determinista.py`](../../semana-19/agente/capa_determinista.py)
- Cost inputs: [`semana-21/resultados/precios_guardrail.json`](../../semana-21/resultados/precios_guardrail.json), [`semana-21/resultados/estimacion.md`](../../semana-21/resultados/estimacion.md), [`semana-22/resultados/precios.json`](../../semana-22/resultados/precios.json)

**Cost offline: USD 0.00.**
