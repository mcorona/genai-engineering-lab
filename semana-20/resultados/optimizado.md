# Week 20, activity 9: the optimized run and quotation v3/v4

**Status: closed on 2026-12-10.** The run of 2026-12-09 cost 0.490253 USD of model for the 20 tasks, 4.0% under the
prediction committed before it (0.510544, v3 optimistic). Cost Explorer shows 0.546109 USD for `componente=agente` on
the run's day, the same as the spans for the 22 tasks (with the warm-up), and 0.652595 USD for the whole `proyecto`.
Design: [ADR 0021](../../semana-19/arquitectura/adr/0021-corrida-optimizada.md).

| What | File |
|---|---|
| Prediction, committed before the run (#451) | [`optimizado_prediccion.json`](optimizado_prediccion.json), from [`optimizado/prediccion.py`](../optimizado/prediccion.py) and quotation v3/v4 ([`costos/modelo.py`](../../semana-19/costos/modelo.py)) |
| Run, 2026-12-09 | [`optimizado/crudo_eval.json`](optimizado/crudo_eval.json) (raw), [`optimizado_detalle.jsonl`](optimizado_detalle.jsonl) (per task and per model call), [`optimizado_comparacion.json`](optimizado_comparacion.json), from [`optimizado/corrida.py`](../optimizado/corrida.py) |
| The dashboard during the run | [`tablero/mitad/`](tablero/mitad/) (21:30 to 21:40 UTC) and [`tablero/final/`](tablero/final/) (21:30 to 21:46:35 UTC), from [`tablero/imagen.py`](../tablero/imagen.py) |
| Cost Explorer, 2026-12-10 | [`optimizado/cost_explorer.json`](optimizado/cost_explorer.json), from `optimizado/corrida.py --cost-explorer` |
| Deploy and teardown times | [`tiempos_despliegue.jsonl`](../../semana-19/resultados/tiempos_despliegue.jsonl), the rows of 2026-12-09 |

## 1. What ran

Times in Guadalajara (UTC−6) unless marked UTC.

| Step | When | Notes |
|---|---|---|
| First deploy | 2026-12-09, after 13:57 | `semana19-control` rolled back: `RolPronostico` was created before the boundary policy `semana19-limite` existed (404). The boundary goes in as a built ARN, not a `Ref`, so CloudFormation saw no dependency. Fixed in #455: every role in control now waits for the policy, with a test. Nothing was left behind |
| Deploy, `desplegar.sh --si` | 14:40 to 14:59 | control 74 s, bootstrap 89 s, base 107 s, datos 757 s, ia 88 s, load and KB ingestion 8 s |
| Control with the bootstrap in place (`--solo-control`) | 15:22 | 45 s |
| `semana19-computo` | 15:24 to 15:34 | 584 s, with the deployment profile |
| Test users (`usuarios.py`) | 15:35 | |
| The run (`corrida.py --si`) | 15:35 to 15:45 (21:35 to 21:45 UTC) | 2 warm-up tasks and the 20 CI golden tasks |
| Teardown (`destruir.sh --si --todo`) | to 16:57 | computo 2,418 s, datos 1,291 s, base 34 s (the default security group's custom resource retained, as designed), bootstrap 32 s, control 63 s. The read-only inventory: `"quedan": "nada"`, checked again on 2026-12-10 |

**The configuration, as deployed.** Read from the deployed template of `semana19-computo` with the read-only profile
(the read-only role cannot decrypt the Lambda's variables, by design):

| Variable | Value | Decided in |
|---|---|---|
| `CACHE_PROMPT` | `historial`, default TTL (`CACHE_TTL` absent) | activity 3, ADR 0014 |
| `RUTEO` | absent (off) | activity 4 |
| `PRESUPUESTO_TAREA` | `techo_semana20` (0.12 USD / 100,000 tokens) | ADR 0021 §1 |
| `CAMINO_HERRAMIENTAS` | `directo` | ADR 0021 §1 |
| `TRAZAS_OTLP` | absent | ADR 0021 §1 |
| Throttling per route | `POST /consultas` 0.066/s, burst 4 | activity 6, ADR 0017 |

`corrida.py` checks the same variables against the deployed function, and every `.py` under `semana-19/agente/`
against the deployed zip, before it sends anything. Every model call of the 20 tasks was Haiku 4.5
(`modelos` in the detail), so routing saved 0.

## 2. Quality

| | Corrected run (activity 1) | Cache run (activity 3) | Optimized run |
|---|---|---|---|
| Success, 20 tasks | 16 | 17 | **16** (es 8/10, en 8/10; 95% CI 0.584 to 0.919) |
| Week 10 rule against the corrected run | — | not computed (activity 3 applied it against week 17 only) | **no regression** (es 0.8, threshold 0.7; en 0.8, 0.7; total 0.8, 0.75) |
| Week 10 rule against activity 3 | — | — | **no regression** (es 0.8, threshold 0.8; en 0.8, 0.7; total 0.8, 0.8) |
| Week 10 rule against week 17 local (20/20) | regression | regression | regression, as before |
| Answered but wrong (silently wrong) | none | c06-en | c06-en |
| Tasks cut by the task budget | 1 | — | 0 |

- **The four that failed:** r12-es, c02-es and r05-en abstained where an answer was expected; c06-en answered and the
  week 13 verifier rejected it. c06-en is the same silently-wrong task as in activity 3.
- **Trajectory (week 17 graders):** 20 graded, 10 OK, mean score 0.928. The failures: `pasos` 9, `recall_herramientas`
  1. Week 19's deployed agent had 7 of 17 OK and the same two failing graders.
- **Guardrail and layer blocks:** 0 by the Guardrail and 0 by policy; 1 by the agent's own input layer, in r05-en,
  and that task abstained. A legitimate task stopped by a defense counts as a failure here, not as a block that
  worked.

## 3. Latency

| | Tasks | p50 | p95 |
|---|---|---|---|
| Warm | 20 | 20.07 s | 50.77 s |
| Cold | 0 | — | — |
| Start unknown | 2 (the warm-ups) | | |

The first model call of a task took a median 2,543.95 ms, the calls after it 3,469.6 ms. No task of the 20 started
cold: the two warm-ups took the cold starts.

**Why the warm-ups are "unknown", and the fix (activity 10).** The raw file shows the questions function's REPORT
lines for both warm-ups, with an INIT of 126.02 ms, but none of the agent's. The run read them as soon as the two
parallel warm-ups ended, before CloudWatch Logs had made the agent's line searchable. Activity 3's run shows the same
(INIT 116.97 ms, agent lines missing); the corrected run read them in time and classified both warm-ups cold.
`eval_aws.arranque_con_espera` now reads a task's window again, up to 6 times 10 s apart, while the questions
function's lines are there and the agent's are not, so the next live run reports its cold tasks.

## 4. Cost per task and where the saving comes from

| | Predicted (v3 optimistic) | Real | Error |
|---|---|---|---|
| 20 tasks | 0.510544 | **0.490253** | **−4.0%** |
| With the 2 warm-ups | 0.565418 | 0.546109 | −3.4% |
| Median per task | 0.021740 | 0.021235 | −2.3% |
| p95 per task | 0.046182 | 0.055494 | +20.2% |

The range committed before the run was 0.510544 (optimistic) to 0.892078 (pessimistic) and 1.082845 (worst). Only the
20-task total is held to ±20% (ADR 0021 §3): each task takes a different number of calls each run, so the tasks
scatter and their sum holds. c02-en is the p95's cause: 11 steps and 0.070732 USD, against 6 steps in the corrected run.

**The saving against the corrected run (0.927825 USD), split as ADR 0021 §4 defines it:**

| Part | USD | Share of the saving |
|---|---|---|
| Cache: the run's own calls priced with no cache, minus their real cost | 0.321359 | 73.4% |
| Routing (every call Haiku 4.5) | 0 | 0% |
| The rest: fewer calls and tokens this time than in the corrected run | 0.116213 | 26.6% |
| **Total** | **0.437572** | 47.2% of the corrected run |

- **Cache:** 54 of 54 possible reads hit (activity 3: 55 of 55). Over the 22 tasks: 94,356 input, 41,415 output,
  381,508 cache-read and 125,505 cache-write tokens.
- **The rest is variance, not an optimization.** Per task it runs from −0.100492 (c02-en, 11 steps against 6) to
  +0.068769 (r05-es, 3 steps against 11). It is the model taking a different path each run.
- **Against activity 3** (the same configuration with the week 19 stack): 0.490253 against 0.505822, −3.1%, inside
  that variance.

The per-task table is in `optimizado_comparacion.json` (`tareas`): each task's cost, the corrected and activity 3
costs, the cache part, the rest and the models.

## 5. The dashboard and the alarms during the run

The images are CloudWatch's own drawing of the dashboard's 9 metric widgets (`GetMetricWidgetImage`, read-only),
taken at 15:40 (the middle of the run) and after the last task. 25 metrics per capture, 0.0005 USD each. Text,
custom and alarm widgets cannot be drawn by that API (activity 8).

| Alarm | Predicted before the run (ADR 0021 §6) | What happened |
|---|---|---|
| Tokens per query (> 90,000) | may fire: activity 3's r05-en took 117,571 | **fired**: ALARM at 15:41:37, back to OK at 15:49:37. c02-en took 97,690 tokens |
| Cost per query (> 0.12 USD) | should not fire (activity 3's dearest: 0.061180) | did not fire (dearest: c02-en, 0.070732) |
| Spend per hour (> 1.00 USD) | should not fire (0.565418 predicted) | did not fire |
| Throttling | — | did not fire |

The alarm history comes from `DescribeAlarmHistory` with the read-only profile. 3 of 3 predictions held.

**What the images show.** The cost per query p50 sat near 0.02 USD and the p95 near 0.07 in the 15:40 bucket. The
cache hit ratio (read over prompt tokens) was 64.82%, and the success rate by route was near 0.78 and 0.75 in the two
5-minute buckets. The last bucket (21:45 UTC) is drawn at 0 because no query ended in it: it is the window's edge,
not a drop.

**The budget forecast widget (#452) was not seen.** Its Lambda, `semana19-pronostico-presupuesto`, has 0 invocations
on 2026-12-09: nobody opened the dashboard in the console while the stack was up, and `GetMetricWidgetImage` cannot
draw a custom widget. Activity 8's bullet 8 stays ⚠️.

## 6. The two N lines per query

- **KMS requests (now measured, an upper bound).** CloudTrail's event history (`LookupEvents`, read-only, free) over
  21:34 to 21:46 UTC: 2,634 Decrypt, Encrypt and GenerateDataKey requests on every key in the account. The largest
  callers: the agent's role 775, Bedrock 747, the questions Lambda 343, S3 305, CloudWatch Logs 294.
  - Per task: 2,634 / 22 = 120 requests. It is an upper bound: the window also holds the run's own checks (136
    Decrypt by the administrator).
  - At 0.03 USD per 10,000 requests (`MFEBZPX8NHM5FY7Z`), that is 0.00036 USD per query, 1.4% of the 0.02556 quoted.
  - Billed: 0. Cost Explorer has no KMS request line on 2026-12-09, because the account is within the 20,000 free
    requests a month.
- **Guardrail text units:** still N. No free source gives them per call.

## 7. Cost Explorer: the real cost of the activity

One call on 2026-12-10 at 11:26, by `proyecto=semana19`, grouped by `componente` and usage type, for 2026-12-09 UTC
(the whole stack lifetime: 20:40 to 22:57 UTC).

| Component | USD | Main lines |
|---|---|---|
| agente | **0.546109** | output 0.227782, cache write 0.172569, input 0.103792, cache read 0.041966; the spans' figure to the cent fraction |
| datos | 0.060677 | RDS db.t4g.micro 0.032147, VPC endpoint 0.02, gp3 0.006211, Secrets Manager 0.001312, S3 Vectors 0.000916 |
| base | 0.042688 | VPC endpoints 0.04, KMS key 0.002688 |
| control | 0.002688 | KMS key |
| computo | 0.000432 | HTTP API 0.00034, DynamoDB 0.000093 |
| ia | 0 | |
| **Total** | **0.652595** | |

Against the estimate given for the OK (central 0.74, high 1.49 USD), the tagged cost is −11.8% under the central.
Outside the tag: this Cost Explorer call (0.01 USD) and the two captures (0.001 USD). The activity cost about
0.66 USD.

**v4 per hour against the bill.** The lines v4 counts were billed for 2.009 hours (RDS: 0.032147 / 0.016):

| Line (lab) | v4 per hour | × 2.009 h | Cost Explorer | Note |
|---|---|---|---|---|
| VPC interface endpoints (3) | 0.030000 | 0.060270 | 0.060000 | |
| RDS db.t4g.micro | 0.016000 | 0.032147 | 0.032147 | sets the hours |
| RDS gp3, 20 GB | 0.003151 | 0.006331 | 0.006211 | |
| KMS customer managed keys (3) | 0.004110 | 0.008257 | 0.005376 | the bootstrap's key carries no `proyecto` tag, so 2 of 3 appear |
| Secrets Manager secret | 0.000548 | 0.001101 | 0.001127 | |
| **Sum** | **0.053808** | **0.108106** | **0.104861** | **−3.0%** |

The other non-model lines (S3 Vectors, the API, DynamoDB, S3, Secrets Manager calls) add 0.001625 USD.

## 8. Quotation v3/v4, updated

- **Per query (v3), within ±20%: v3 stands.** The 20-task total missed by −4.0% (activity 3: −0.9%). The quoted cost
  per query stays 0.02555773 USD with Haiku 4.5 alone, caching on and routing off.
- **Per hour (v4), within ±20%: v4 stands.** −3.0% on the lines it counts.
- **The monthly quotation with the optimizations** (`optimizado_prediccion.json`, `por_mes`, 8 hours a day):

| Profile | Queries a day | Fixed per month | Per query | Total per month |
|---|---|---|---|---|
| lab | 100 | 13.104 | 0.02555773 | 89.7772 |
| prod | 10 | 30.024 | 0.02555773 | 37.6913 |
| prod | 100 | 30.024 | 0.02555773 | 106.6972 |
| prod | 1,000 | 30.024 | 0.02555773 | 796.756 |

  Partial, as before: the Multi-AZ database's second instance and the Guardrail's text units are N. KMS requests add
  at most 0.00036 USD per query (§6): 0.11 USD a month at 10 queries a day, 1.08 at 100 and 10.8 at 1,000, before the
  free 20,000 requests.
- The full rows, with v1 to v4, are in [`cotizacion.md`](../../semana-19/resultados/cotizacion.md).

## 9. Validation per bullet

Each item of the plan's activity 9 ([Week 20 plan](../Fas5Sema20.md#9-optimized-run-and-quotation-v3)):

| # | Bullet of the plan | Status | Evidence |
|---|---|---|---|
| 1 | Combined configuration: activity 3's cache, activity 4's routing decision, activity 6's throttling | ✅ | §1: read from the deployed template and checked by `corrida.py` before sending |
| 2 | The quotation model predicts the cost per query and per hour before the run, committed before it starts | ✅ | #451 (2026-12-08), `optimizado_prediccion.json`; a test fails if it changes |
| 3 | Live, the 20 tasks: success by the week 10 rule against the baseline | ✅ | §2: 16/20, no regression against the corrected run or activity 3; against week 17 local, regression as before |
| 4 | Trajectory, from the week 17 graders | ✅ | §2: 10 of 20 OK, mean 0.928 |
| 5 | Silently-wrong rate | ✅ | §2: 1 of 20 (c06-en) |
| 6 | Cost per task, each saving attributed: cache, routing, the rest | ✅ | §4: 0.321359 + 0 + 0.116213 = 0.437572 USD |
| 7 | Latency p50 and p95, cold and warm | ⚠️ | §3: warm p50 20.07 s, p95 50.77 s. No task of the 20 started cold, and the two cold warm-ups came out unknown: their agent REPORT lines were read before CloudWatch Logs indexed them. Fixed for the next live run in activity 10 (`arranque_con_espera`); this run's cold latency stays unmeasured |
| 8 | The dashboard during the run | ✅ | §5: the images in the middle and at the end, the alarm history (3 of 3 predictions held). The budget forecast widget was not seen |
| 9 | Real cost: Cost Explorer by `proyecto` and `componente`, the v3 rows with the error in % | ✅ | §7: 0.546109 for the agent, 0.652595 in all; v3 −4.0%, v4 −3.0%; `cotizacion.md` |
| 10 | The prod quotation updated: lab and prod monthly at activity 6's three volumes | ✅ | §8 |
| 11 | Deliverables: `optimizado.md`, `optimizado_detalle.jsonl` (week 19's schema plus route and cache fields), `cotizacion.md` | ✅ | This report; the detail carries the cache fields and `modelos` per call, which stands for the route (ADR 0021 §2) |
| 12 | AIP-C01: D4, D5 | ✅ | [aip_c01.md](../../semana-19/resultados/aip_c01.md): D4 +3 concepts, D5 +2 |
| 13 | Time: ~2.5 h | ❌ | The design and code on 2026-12-08 (#448 to #454); the live part on 2026-12-09 from 14:00 to 17:00, with a failed first deploy (#455); the cost and this report on 2026-12-10 |
| 14 | Cost: about a dollar or less, estimated and capped | ✅ | §7: about 0.66 USD against 0.74 estimated; model cap 1.50 USD and 2,200,000 tokens in code |

It also closes activity 8's bullet 17: the dashboard drawn during a run ([`tablero.md`](tablero.md) §7).

## 10. Findings

| Finding | Status |
|---|---|
| A role in `semana19-control` could be created before its permissions boundary: the boundary is a built ARN, not a `Ref` | fixed in #455, with a test that every role in control depends on the policy |
| The run itself does not move the price: the same configuration costs within 3.1% of activity 3, and the rest of the saving is the model's run-to-run variance | recorded; the quotation keeps v3 |
| The agent's input layer stopped a legitimate task (r05-en), which then abstained | recorded; for week 21 (red teaming), which tunes the defenses against both missed attacks and false blocks |
| The tokens alarm fires on a normal task (c02-en, 97,690 tokens against 90,000) | recorded; it fired once and returned to OK. Raising it is a decision for activity 10, against week 17's per-task budget |
| KMS requests per query are measurable for free from CloudTrail, and are within the free tier at the lab's volume | measured (upper bound); the line stays out of the quotation's total until the prod volume needs it |
| The budget forecast widget was never loaded | open: verify it the next time the stack is up, by opening the dashboard in the console |
| The read-only role cannot read the deployed Lambda's variables (KMS), so the configuration is read from the deployed template | by design |
