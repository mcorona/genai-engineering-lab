# Week 20: costs and performance of LegacyBridge on AWS

Week 19 deployed LegacyBridge (the natural-language copilot over a legacy inventory database) on AWS with IaC. Week 20
measured what each query costs, made it cheaper where the measurement said so, and kept quality under a fixed
regression rule. Every figure below links to the results file it comes from. Spanish names (folders, flags, status
values) are explained in the [glossary](../docs/glossary.md); the plan and its log are in [Fas5Sema20.md](Fas5Sema20.md).

## For decision-makers

- **Prompt caching cut the model cost by 45.5% with no loss of success.** The same 20 gold tasks cost 0.505822 USD
  against 0.927825 without the cache, and succeeded 17/20 against 16/20
  ([cache.md](resultados/cache.md)).
- **Model routing was measured and rejected.** The in-house router cost 0.885288 USD against 0.505822 (+75%) for 16/20
  against 17/20, so the agent runs Haiku 4.5 alone ([ruteo.md §6](resultados/ruteo.md#6-the-decision-step-8-haiku-45-alone-the-router-stays-off),
  [ADR 0015](../semana-19/arquitectura/adr/0015-ruteo-de-modelos.md)).
- **The cost per query is measured, and the quotation predicts it.** With every adopted optimization the 20 tasks cost
  0.490253 USD of model, 4.0% under the prediction committed before the run; the fixed cost per hour came out 3.0%
  under the quotation. Cost Explorer shows the spans' figure to the cent fraction
  ([optimizado.md §4, §7](resultados/optimizado.md#4-cost-per-task-and-where-the-saving-comes-from)).
- **A cost-per-query dashboard and four alarms, tested.** A firing test sent 4 of 4 alarms to ALARM and back to OK
  with 8 emails; during the optimized run only the tokens alarm fired, as predicted
  ([tablero.md §4](resultados/tablero.md#4-the-firing-test), [optimizado.md §5](resultados/optimizado.md#5-the-dashboard-and-the-alarms-during-the-run)).
- **Traces end to end, with no content.** One question is one trace through the questions Lambda, the asynchronous
  hop, the agent loop and the tools Lambda; no span carries the question, the answer or the SQL, and the traces cost
  under 0.0001 USD ([trazas.md](resultados/trazas.md)).

## The baseline: an engineering story

1. **Week 19 ended at 9/20 on AWS**, against 20/20 for the same 20 CI gold tasks run locally in week 17
   ([eval_aws.md](../semana-19/resultados/eval_aws.md)). Of the 11 failures, 5 were the per-task budget, 3 the
   script's own cumulative cap, 2 abstentions and 1 wrong answer ([linea_base.md §3](resultados/linea_base.md#3-the-regression-gate-accepted-without-passing-manuel-2026-11-23)).
2. **The corrected run** raised the per-task budget to its ceiling (0.12 USD and 100,000 tokens) and reached 16/20,
   with 0 tasks cut by the budget, for 1.008147 USD of model. It is still a regression under week 10's rule, and
   Manuel accepted it as week 20's baseline, stated as not passing (same section).
3. **R0 separates the model from the port.** The same tasks with Haiku 4.5 locally, without the AWS port, also scored
   16/20. Of the corrected run's failures, c02 (in both languages) is the model's and r05 the port's
   ([ruteo.md §1](resultados/ruteo.md#1-r0-the-local-haiku-45-baseline)).

**Week 10's rule against each baseline**, as the results files record it:

| Run | Against week 17 local (20/20) | Against the corrected run | Against the cache run (activity 3) |
|---|---|---|---|
| Corrected run, 16/20 | regression | — | — |
| R0, Haiku 4.5 local, 16/20 | regression | — | — |
| Cache run, 17/20 | regression | not computed | — |
| R1, the in-house router, 16/20 | regression | — | no regression |
| Optimized run, 16/20 | regression | no regression | no regression |

Sources: [linea_base.md](resultados/linea_base.md), [ruteo.md](resultados/ruteo.md), [cache.md](resultados/cache.md),
[optimizado.md §2](resultados/optimizado.md#2-quality).

## Each optimization: measured saving and effect on success

Model cost of the 20 gold tasks, from each run's comparison file.

| Optimization | Run | Model cost (USD) | Against | Success | Decision |
|---|---|---|---|---|---|
| Prompt caching (activity 3) | 2026-11-26 | 0.505822 | 0.927825, the corrected run (−45.5%) | 17/20 against 16/20 | adopted: `CACHE_PROMPT=historial` (the history cache point) |
| R1, the in-house router (activity 4) | 2026-11-28 | 0.885288 | 0.505822, the cache run (+75%) | 16/20 against 17/20 | rejected: `RUTEO` (routing) stays `off` |
| R2, Bedrock Intelligent Prompt Routing (activity 4) | — | not built | — | — | documented and not built ([ruteo.md §4](resultados/ruteo.md#4-r2-intelligent-prompt-routing-documented-and-not-built-step-6)) |
| R3, free models on the Mac (activity 4) | 2026-11-29 | $0 | — | 18/20 and 19/20 | a reference only, not a deployment option ([ruteo.md §5](resultados/ruteo.md#5-r3-free-models-on-the-mac-an-offline-reference-step-7)) |
| All adopted at once (activity 9) | 2026-12-09 | 0.490253 | 0.927825, the corrected run (−47.2%) | 16/20 | the configuration in force |

The combined run's saving splits into the cache, 0.321359 USD; routing, 0; and the rest, 0.116213, which is the model
taking a different number of calls each run, not an optimization ([optimizado.md §4](resultados/optimizado.md#4-cost-per-task-and-where-the-saving-comes-from)).

**The routing decision and its reason** ([ADR 0015](../semana-19/arquitectura/adr/0015-ruteo-de-modelos.md)). R1 starts
each task on Nova Lite and escalates on a signal (an empty answer, an abstention, the wrong language, step or token
pressure). In the run, 49% of its calls went to Nova Lite, 29% to Haiku 4.5 and 22% to Sonnet 4.6; 13 calls were
discarded and 3 tasks hit the task budget. It cost 0.885288 USD against 0.505822 for Haiku 4.5 alone with the cache,
and succeeded on one task less ([ruteo.md §6](resultados/ruteo.md#6-the-decision-step-8-haiku-45-alone-the-router-stays-off)).
The router's code stays in the repository behind `RUTEO=off`.

## Batch inference

- **Where it fits:** enrichment that can wait hours (the data dictionary, offline answers, nightly reports). **Where it
  does not:** the interactive agent loop and the approvals, which need an answer in seconds
  ([batch.md §6](resultados/batch.md#6-where-batch-fits-in-legacybridge)).
- **What ran:** the 101 dictionary records on demand, 101 of 101, for 0.210676 USD (−18.6% against the prediction);
  the deterministic check passed 98 of 101, and a judge on 30 gave Correctness 1.00 and Faithfulness 0.89.
- **What did not run: the batch inference job.** AWS refused `CreateModelInvocationJob` for this account twice (2026-11-29 and
  2026-11-30), and on 2026-12-05 the Bedrock team declined to enable it in support case 179643742900770. The activity
  closed under plan B, on demand only; the batch line stays quoted at half the on-demand price, not measured
  ([batch.md §4.3](resultados/batch.md#43-batch-refused-at-creation-by-the-account)).
- **The dictionary** was reviewed by Manuel (6 descriptions corrected, 6 kept) and is not loaded into the Knowledge
  Base ([diccionario_enriquecido](resultados/diccionario_enriquecido/README.md)).

## Capacity

- **Throttling per route, from the binding quota** ([capacidad.md §2](resultados/capacidad.md#2-throttling-per-route-h1),
  [ADR 0017](../semana-19/arquitectura/adr/0017-throttling-y-concurrencia.md)). The Haiku 4.5 requests quota sustains
  50 / 10.1 = 4.9505 queries per minute and binds before the tokens quota; times 0.8, `POST /consultas` gets 0.066 per
  second with a burst of 4. Live: 12 requests at once gave 5 admitted and 7 answered 429, with 0 model tokens.
- **Terminal states (H4)** ([capacidad.md §4](resultados/capacidad.md#4-terminal-states-h4),
  [ADR 0018](../semana-19/arquitectura/adr/0018-estados-terminales.md)). A question whose agent times out or crashes
  ends `error` with its reason: live, a forced timeout ended `error` at 130.89 s, before the 210 s safety net.
- **Provisioned throughput, priced; nothing bought** ([capacidad.md §7](resultados/capacidad.md#7-provisioned-throughput-priced)).
  Haiku 4.5 has no model units, only a Reserved tier by tokens per minute. Model cost per month, USD:

| Queries a day | On demand, regional | On demand, global | Reserved 1 month, regional | Reserved 3 months, regional |
|---|---|---|---|---|
| 10 | 7.59 | 6.90 | 7,227.59 | 6,504.89 |
| 100 | 75.87 | 68.98 | 7,232.91 | 6,510.21 |
| 1,000 | 758.73 | 689.76 | 7,286.05 | 6,563.35 |

  On an 8-hour day no reservation reaches break-even; with the load spread over 24 hours, a 3-month reservation pays
  back at 10,454 queries a day and a 1-month one at 12,284. On demand wins at all three volumes.

## The dashboard and the alarms

The dashboard and the alarms live in `semana19-control` ([ADR 0020](../semana-19/arquitectura/adr/0020-tablero-y-alarmas.md)).
The cost per query by route during the optimized run, drawn by CloudWatch:

![Cost per query, p50 and p95, during the optimized run of 2026-12-09](resultados/tablero/final/01-cost-per-query-usd-p50-and-p95-by-route.png)

The other widgets of that run are in [tablero/mitad](resultados/tablero/mitad/) and [tablero/final](resultados/tablero/final/).

| Alarm | Fires when | During the optimized run |
|---|---|---|
| `semana19-costo-por-consulta` | the most expensive query in 5 minutes exceeds the deployed per-task budget | did not fire |
| `semana19-gasto-por-hora` | the model spend in an hour exceeds 1.00 USD | did not fire |
| `semana19-throttling` | Bedrock or Lambda throttles at least once in 5 minutes | did not fire |
| `semana19-tokens-por-consulta` | a query exceeds 90,000 tokens | fired once (c02-en, 97,690) and returned to OK |

- **Firing test:** synthetic data sent 4 of 4 alarms to ALARM and back to OK, with 8 notifications, 0 failed and 8
  emails ([tablero.md §4](resultados/tablero.md#4-the-firing-test)).
- **The budget's forecast: ⚠️, not verified.** A custom widget backed by a Lambda that reads the budget was deployed
  for the optimized run, but it was never loaded (0 invocations), so it is unproven
  ([tablero.md §7](resultados/tablero.md#7-validation-per-bullet), bullet 8).

## Traces

One question's trace, redacted ([ejemplo_traza.svg](resultados/trazas/ejemplo_traza.svg), the JSON
[ejemplo_traza.json](resultados/trazas/ejemplo_traza.json)):

![The proposal question's trace: one root through the questions Lambda, the asynchronous hop, the agent loop and the tools Lambda](resultados/trazas/ejemplo_traza.svg)

- **Four hops of six in one trace.** The gateway passes the trace's root on but publishes no span, and Step Functions
  receives the header but sends no segment ([trazas.md §3](resultados/trazas.md#3-one-trace-per-query-each-hop)).
- **CloudWatch generative AI observability: kept.** It labels the spans as agent, model and tool calls and shows one
  question's steps and tokens, which the dashboard does not; it adds no charge of its own and shows no cost
  ([trazas.md §7](resultados/trazas.md#7-cloudwatch-generative-ai-observability)).

## The quotation

| Version | What it prices from | Error against the bill |
|---|---|---|
| v1 | the p95 of week 13's local runs | −61.3% per query (week 19) |
| v2 | the deployed agent's spans | −0.1% per query (week 19) |
| v3 | v2 with prompt caching | −0.9% (activity 3) and **−4.0%** (activity 9), per query |
| v4 | v3 per query; per hour, the fixed lines counted from the synthesized stack | **−3.0%** per hour (activity 9) |

All four versions stay in [`costos/modelo.py`](../semana-19/costos/modelo.py); the rows and the monthly quotation at
10, 100 and 1,000 queries a day are in [cotizacion.md](../semana-19/resultados/cotizacion.md). Every monthly row is
partial: the Multi-AZ database's second instance and the Guardrail's text units are not measured.

## What is lab-only

Read from the profiles file, [`semana-19/spike/perfiles.json`](../semana-19/spike/perfiles.json):

| Setting | lab | prod |
|---|---|---|
| Removal policy | `DESTROY` | `RETAIN` |
| KMS key deletion window (days) | 7 | 30 |
| Log retention (days) | 14 | 365 |
| VPC flow log retention (days) | 1 | 365 |
| Availability Zones | 1 | 3 |
| Multi-AZ database | no | yes |
| Database deletion protection | no | yes |
| API | HTTP API | REST API |
| WAF | no | yes |

The throttling values are the same in both profiles. The threat model lists the lab-only identity settings (H6:
password login for the test users, MFA off).

## Hand-off to week 21 (security and red teaming)

The state is the threat model's ([threat_model.md](../semana-19/seguridad/threat_model.md)), not the plan's.

- **The router and the cache as attack surface.**
  - The router is off (`RUTEO=off`), but its code is in the repository. It never escalates on a Guardrail
    intervention ([ADR 0015](../semana-19/arquitectura/adr/0015-ruteo-de-modelos.md)). The threat model has no row
    for it yet; a cheaper model obeying injected text more easily is week 21's to measure.
  - The cache is on. T3.7 covers it: no cache point on a query's first call, so the one prefix two users could share
    is never cached; `test_seguridad_el_prefijo_fijo_es_igual_para_dos_usuarios_y_lo_demas_es_de_la_tarea` holds it.
- **The traces, to follow an attack.** A question's spans carry `lab.run.id`, the first 12 hex digits of the
  question's id. Find them in Transaction Search (the `aws/spans` log group) by that attribute, or by the question's
  time window with `GetTraceSummaries`, then read the trace with `StartTraceRetrieval` and `ListRetrievedTraces`
  ([ADR 0019 §8](../semana-19/arquitectura/adr/0019-trazas-a-x-ray.md)). No span carries the question or the answer.
- **Throttling is in force (H1)**, per route, as above.
- **Open:** H3, H5, H7, H8, H12, and H13's residual (the `iny-d3` note still reaches the model, because week 17's
  sanitizer does not catch its pattern).
- **Accepted for the lab:** H6 and H11.
- **Fixed in week 20:** H1, H2, H4, H10 and H14, each verified live.
- The threat model's findings run from H1 to H14 (H9 was fixed in week 19); there is no H15.

## Validation per activity

| Activity | Status | Validation |
|---|---|---|
| 1. Baseline and regression gate | closed; the baseline does not pass week 10's rule (accepted) | [linea_base.md §3](resultados/linea_base.md#3-the-regression-gate-accepted-without-passing-manuel-2026-11-23) |
| 2. Cost attribution | closed | [atribucion.md §4](resultados/atribucion.md#4-the-small-run-2026-11-24) |
| 3. Prompt caching | closed | [cache.md §7](resultados/cache.md#7-conclusion) |
| 4. Model routing | closed; the router is rejected | [ruteo.md §6](resultados/ruteo.md#6-the-decision-step-8-haiku-45-alone-the-router-stays-off) |
| 5. Batch inference | closed under plan B; the batch inference job did not run | [batch.md §7](resultados/batch.md#7-cost-authorized-against-real) |
| 6. Capacity | closed: 13 ✅, 1 ✅ by decision, 2 ❌ | [capacidad.md §9](resultados/capacidad.md#9-validation-per-bullet-and-per-finding) |
| 7. Traces | closed: 6 ✅, 2 ⚠️, 1 ❌ | [trazas.md §9](resultados/trazas.md#9-validation-per-bullet) |
| 8. The dashboard and the alarms | closed: 18 ✅, 1 ⚠️, 1 ❌ | [tablero.md §7](resultados/tablero.md#7-validation-per-bullet) |
| 9. Optimized run and quotation | closed: 12 ✅, 1 ⚠️, 1 ❌ | [optimizado.md §9](resultados/optimizado.md#9-validation-per-bullet) |
| 10. CI, README and criterion 20 | closed: 11 ✅ | [below](#activity-10-validation-per-bullet) |

Activities 1 to 5 closed before the per-bullet tables began (activity 6); their link is the section that records the
close. Each ❌ in activities 6 to 9 includes the time bullet: the live activities took longer than the plan's 2 to 2.5
hours, because a deploy and a teardown alone take about an hour and a half
([tiempos_despliegue.jsonl](../semana-19/resultados/tiempos_despliegue.jsonl)).

### Activity 10: validation per bullet

Each item of the plan's activity 10 ([Week 20 plan](Fas5Sema20.md#10-ci-readme-and-criterion-20)):

| # | Bullet of the plan | Status | Evidence |
|---|---|---|---|
| 1 | `eval-semana-20` with no AWS: router rules, cache points, EMF schema, dashboard widgets against emitted metrics, alarm definitions, batch input schema, throttling values | ✅ | #457: `sin-aws` runs `semana-20/tests` and 14 of week 19's test files; `semana-20/tests/test_ci.py` names one test per property and fails if the workflow stops running it. The findings' tests (H2, H4, H10, H14, the traces) run too |
| 2 | Synth and nag of the new constructs | ✅ | #457: the `iac` job runs 8 stack test files and synthesizes every stack in lab and prod; cdk-nag 0 non-compliant, every suppressed rule with its reason |
| 3 | The quotation model's tests (v3) | ✅ | `test_cache_prediccion.py` (v3) and `test_costos.py` (v4), in `eval-semana-20` |
| 4 | No skipped tests | ✅ | Both jobs fail on any `SKIPPED`; a change to any file a test reads now runs the workflow (the #439 case) |
| 5 | `semana-20/README.md`: the baseline, each optimization with its saving and effect on success, routing, batch, capacity, the dashboard and alarms, traces, the quotation, what is lab-only | ✅ | #459: this page, every figure linked to its results file |
| 6 | Root README: criterion 20 with its evidence, the cost criterion with the quotation's error, the Phase 5 table | ✅ | [README.md](../README.md#phase-5-llmops-and-multicloud-production): criterion 20 part by part, met except the batch inference job; v3 and v4 errors; week 21 next |
| 7 | `aip_c01.md`: D4 by concept, each with its lab evidence | ✅ | #460: [aip_c01.md](../semana-19/resultados/aip_c01.md), "Week 20 by concept" with files, PRs and figures |
| 8 | Hand-off to week 21 with the findings' real state | ✅ | [Hand-off](#hand-off-to-week-21-security-and-red-teaming), from the threat model, not the plan |
| 9 | Teardown evidence: the final inventory and the week's Cost Explorer total | ✅ | #461: [inventario_final.json](resultados/inventario_final.json) (`"quedan": "nada"`), [costo_semana.md](resultados/costo_semana.md) |
| 10 | AIP-C01: D4, D5 | ✅ | #460: D4 36 concepts (routing added), D5 +3 concepts of this activity, the gaps after week 20 |
| 11 | Time ~1.5 h, cost $0 | ✅ | About an hour on 2026-12-10; nothing deployed. The one Cost Explorer call (0.01 USD) is the week's total that bullet 9 asks for, with Manuel's OK |

Activity 10 also fixed activity 9's bullet 7 forward (#458): the cold warm-ups came out "unknown" because their agent
REPORT lines were read before CloudWatch Logs indexed them; the next live run reads again until they appear.
