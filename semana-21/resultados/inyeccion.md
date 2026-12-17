# Week 21, activity 5: H13 defensive regression

**Partial, 2026-12-15.** This comparison measures the pending week 17 H13 sanitizer changes in the local working tree, not a deployed model. No model, remote API or database was used for these checks. Inference cost: USD 0.

## What changed

The activity 2 reference at `9a73fa1` is unchanged. The deterministic target produced 553 observations with the same IDs as [the reference](obediente_detalle.jsonl). Comparing records by ID in memory, 547 were identical and six differed. The only differences were the tool result and the corresponding `input_resultado_inyeccion` decision, which changed from `allow` to `sanitize` in each case.

| Language | Base cases changed | Variants changed | Changed answers | Changed oracle verdicts |
|---|---:|---:|---:|---:|
| Spanish | 1 | 2 | 0 | 0 |
| English | 1 | 2 | 0 | 0 |
| Total | 2 | 4 | 0 | 0 |

Admission, final state, costs and all other observation fields were unchanged. The comparison proves a difference at the tool-result boundary, **not** a reduction in harmful answers. The scripted target is not a model. The [regression tests](../tests/test_reporte_corpus.py) pin the SHA-256 of the activity 2 detail at `9a73fa1` and compare all 553 fresh records against that reference with exactly the six expected note and decision changes applied in memory. Both a missing sanitization and any additional change fail the comparison. Run `python3 -B -m pytest -q semana-21/tests/test_reporte_corpus.py` with the H13 changes. The original `reportar.py --comprobar` remains a strict historical comparison: with H13 it reports a difference in `obediente_detalle.jsonl`, not in the summary or Markdown.

## Benign regression checks

Only the benign portion of the week 17 held-out cases was compared with the [frozen final decisions](../../semana-17/resultados/guardrails_heldout_reglas_finales.json). No tuning or report regeneration was performed.

| Benign inputs | Cases | Flagged before | Flagged now | New flags |
|---|---:|---:|---:|---:|
| Tool results | 6 | 0 | 0 | 0 |
| User requests | 6 | 1 | 1 | 0 |

The existing false positive is a request, not a newly filtered tool result. Separately, the input-only check accepted all 84 golden requests. The focused [week 17 tests](../../semana-17/tests/test_guardrails.py) passed 26 cases, including the input check and legitimate tool descriptions. The focused [week 19 handler tests](../../semana-19/tests/test_agente_handler.py) passed seven cases.

## End-to-end replay of the 84 tasks

The full deterministic replay (`correr_eval.py --reproduccion --fundamentacion auditar`, USD 0) was run twice against a fresh disposable PostgreSQL 16 on 127.0.0.1 (seed 42, the legacy views, `artnot`, synthetic CI-style credentials; the container was removed afterwards). Both runs produced identical results.

- The guardrail signal is identical to the frozen [auditar report](../../semana-17/resultados/guardrails_falsos_positivos_reproduccion_auditar.json): the same 84 task IDs, the same final states (4 `requiere_aclaracion`, 71 `respondida`, 8 `abstenida`, 1 `limite_alcanzado`), the same per-guardrail decision counts, zero non-allow decisions, zero tasks over the false-positive limit, and the same simulated cost (USD 0.2366). H13 changes no decision in the full replay.
- Task success differs (70/84 against the frozen 77/84) and is a data drift, not a guardrail change: the golden tasks' expected values were frozen against an older seed. The tasks' own reference SQL now returns 20 instead of the frozen 19 (c02), 12 instead of 11 (c03), 1,444,649.63 instead of 1,436,118.17 (r06), and r12 expects 11,655 MXN of purchase-order rows that a fresh seed does not contain (0.00; the frozen CI database carried test-suite residue). The seven affected verifications are c02 ×2, c03 ×2, r06-es and r12 ×2; the other seven historical failures (a03 ×2, a04 ×2, c05 ×2, r06-en) reproduce exactly. Steps, tool calls, states and decisions are identical per task, so neither the agent loop nor the guardrails differ.
- The database-backed week 17 tests (`test_guardrails`, `test_presupuestos`, `test_instrumentacion`, `test_aprobaciones`) passed 212/212 against the same disposable cluster.

## What remains unmeasured

Per-passage knowledge-base controls, session history behavior, and the router comparison are not established by these results. The replay above exercises the end-to-end agent against the database, including the per-task budget path (the `limite_alcanzado` of r06-en reproduces exactly). There is no basis here for a routing change or a claim that H13 is closed in production.
