# Week 20, activity 8: the cost-per-query dashboard and the alarms

[Glossary](../../docs/glossary.md) · [Week 20 plan](../Fas5Sema20.md) ·
[ADR 0020](../../semana-19/arquitectura/adr/0020-tablero-y-alarmas.md)

## 1. What ran

- **Code (#439, #440, #441):**
  - the dashboard and the alarms as data, in [`tablero.py`](../../semana-19/infra/cdk/tablero.py);
  - the resources in `semana19-control`: the alerts key `alias/semana19-alertas`, the topic `semana19-alertas`, the
    4 alarms and the dashboard `semana19-tablero`;
  - the firing test tool, [`tablero/disparo.py`](../tablero/disparo.py).
- **Read-only checks before the deploy (2026-12-07, profile `semana19-lectura`):**
  - **A1:** the account had 0 alarms, 0 dashboards and 0 anomaly detectors, so the free tier (10 alarm metrics,
    3 dashboards of up to 50 metrics) was whole.
  - **A2:** `AWS/Billing` has no metric in us-east-1, so the budget widget is text (ADR 0020 §2).
  - **A3:** Bedrock reports `ModelId` as the inference profile `us.anthropic.claude-haiku-4-5-20251001-v1:0`; the
    dashboard reads it through `SEARCH`. `InvocationThrottles` had no series yet.
- **Deploy (Manuel, `desplegar.sh --solo-control --si`, 2026-12-08 06:38 UTC):** `semana19-control` in 69 s and the
  bootstrap in 87 s ([tiempos_despliegue.jsonl](../../semana-19/resultados/tiempos_despliegue.jsonl)).
  - The control template (104,846 bytes) is over CloudFormation's 51,200, so it was staged in a temporary bucket,
    deleted right after (checked: `HeadBucket` 404).
  - The synth sets `COMPUTO=1`, which asks for the agent package. `S19_SIN_DEPENDENCIAS=1` let it use the layout-only
    package; `--solo-control` does not deploy computo, and the control template does not depend on the package.
  - The email subscription was confirmed by Manuel: `SubscriptionsConfirmed` 1, `SubscriptionsPending` 0.

## 2. The dashboard

![The dashboard's nine metric widgets, the last 3 hours in UTC, during the firing test](tablero/tablero.png)

- **How the image was made:** CloudWatch drew each metric widget of the deployed dashboard with
  `GetMetricWidgetImage` (read-only profile, 2026-12-08 07:45 UTC, `start` −3 h). The nine images were tiled into one
  PNG. The text widget (Budget) and the alarm widget cannot be drawn by that API; the alarms' states are in section 4.
  The console's view of the alarms at 07:40 UTC is [alarmas_overview.png](tablero/alarmas_overview.png), Manuel's
  capture: `semana19-gasto-por-hora` still in ALARM, `semana19-costo-por-consulta` back to OK with its peak above the
  threshold. Its metadata was removed before the commit. Neither image shows the account.
- **Why not a console screenshot of the whole dashboard:** the capture did not save on Manuel's Mac; Manuel chose the
  API. The images hold the same data as the dashboard. Price: 0.02 USD per 1,000 metrics requested
  (EDDRQFQPARRD3RXJ); about 44 metrics, under 0.001 USD.
- **What the image shows:** the synthetic points of the firing test: cost per query 2.0 USD at 06:50, input tokens
  100,000, the hour's spend 2.0, one query on route `fija`, cache hit ratio 0. Success rate and latency are empty:
  no agent ran. The plan asks for the dashboard "during a run"; that run is activity 9's.

| Widget | Position | Statistic |
|---|---|---|
| Cost per query (USD), p50 and p95 by route | row 1, left | p50, p95 over 5 min |
| Spend per hour (USD), both routes | row 1, right | Sum over 1 h |
| Tokens per query (average) | row 2, left | Average over 5 min |
| Cache hit ratio (%) | row 2, right | metric math |
| Queries by route | row 3, left | SampleCount |
| Calls by model (Bedrock Invocations by ModelId) | row 3, right | `SEARCH`, Sum |
| Success rate by route (`Respondida`, average) | row 4, left | Average |
| Latency per query (ms) | row 4, right | p50, p95 |
| Throttled requests | row 5, left | Sum |
| Budget | row 5, right | text: the limit and a link to the budget |
| Alarms | row 6, full width | the four alarms |

- **Metric count: 41 as deployed, 25 after #443.**
  - The count assumed a `SEARCH` returns 3 series for `ModelId` and 1 for `ApiId`. Deployed, they returned 14 and 6
    (`ListMetrics`, 2026-12-08): every earlier deploy left its inference profile IDs and API IDs in the metrics.
    21 + 14 + 6 = 41, still under the 50 of the free tier. The image above shows the 14 and the 6.
  - #443 wraps each `SEARCH` in `SORT(…, SUM, DESC, N)`, so the widgets show at most 3 and 1 series (checked with
    `GetMetricData`, read-only: 3 and 1), and the count refuses a `SEARCH` without its limit. Not redeployed in this
    session; the next deploy carries it.
  - How CloudWatch counts a `SEARCH` toward the 50 for billing is **N**.
- Every `LegacyBridge` metric and dimension a widget names is one the code emits (`test_tablero.py`,
  `tablero.fuera_del_codigo`).
- **Narrower than the plan:** the budget's forecast is not on the dashboard. No CloudWatch metric carries it, and
  `AWS/Billing` has no metric in this account (A2). The forecast stays in the budget's "FORECASTED 100%" email.

## 3. The alarms

Read from the deployed stack (`DescribeAlarms`, 2026-12-08):

| Alarm | Condition | Threshold | Alarm metrics | Missing data |
|---|---|---|---|---|
| `semana19-costo-por-consulta` | `MAX` of `CostoUSD` Maximum by route, 5 min | > 0.0693 USD, the per-task budget of `PRESUPUESTO_TAREA=semana17` (`perillas.tope_de_la_tarea`) | 2 | `notBreaching` |
| `semana19-gasto-por-hora` | `CostoUSD` Sum of both routes, 1 h | > 1.00 USD (`UmbralGastoHoraUsd`, default) | 2 | `notBreaching` |
| `semana19-throttling` | `AWS/Bedrock InvocationThrottles` + `AWS/Lambda Throttles`, Sum, 5 min | ≥ 1 | 2 | `notBreaching` |
| `semana19-tokens-por-consulta` | the four token metrics' Maximums, summed, 5 min | > 90,000 (activity 3's p95, 81,677.15, plus about 10%) | 4 | `notBreaching` |

- 10 alarm metrics in total, the free tier; a test holds the template at 10 or fewer.
- Each alarm notifies on ALARM and on OK, to the topic `semana19-alertas`, encrypted with its own key. The key and the
  topic accept only alarms named `semana19-*` of this account (`aws:SourceArn`, `aws:SourceAccount`).
- **The tokens alarm has a static threshold, not anomaly detection.** Anomaly detection costs 3 alarm metrics (over
  the 10) and trains on up to two weeks of data our metrics do not have (ADR 0020 §3).
- The AWS Budget and its deny action stay as the last layer.

## 4. The firing test

[`tablero/disparo.py`](../tablero/disparo.py), run by Manuel as the administrator at 06:50:22 UTC; ledger
[disparo.json](tablero/disparo.json):
- Pre-checks passed: the four alarms existed, all in OK, and the subscription was confirmed.
- **2 writes:**
  - `PutMetricData`: `CostoUSD` `Ruta=fija` = 2.0, twice the larger cost threshold (the hourly 1.00), and
    `TokensEntrada` = 100,000, the tokens threshold plus 10,000. Both are metrics the code emits.
  - `SetAlarmState` of `semana19-throttling` to ALARM. `PutMetricData` cannot write to `AWS/*`.

History read with the read-only profile (`historial --si`, [historial.json](tablero/historial.json)), times UTC:

| Alarm | To ALARM | Back to OK | Notifications executed | Failed |
|---|---|---|---|---|
| `semana19-throttling` | 06:50:24 | 06:51:16 | 2 | 0 |
| `semana19-gasto-por-hora` | 06:51:47 | 07:51:47 | 2 | 0 |
| `semana19-tokens-por-consulta` | 06:51:49 | 06:56:49 | 2 | 0 |
| `semana19-costo-por-consulta` | 06:51:55 | 06:56:55 | 2 | 0 |

- **No notification failed.** CloudWatch does send `aws:SourceArn` and `aws:SourceAccount` when it publishes to an SNS
  topic encrypted with a customer managed key: the key policy's conditions held. ADR 0020 marked this N; it is now
  measured.
- **All four came back to OK** without anything being written back: the throttling alarm at its next evaluation, the
  5-minute ones when the period with the synthetic point ended, the hourly one exactly an hour after it fired, when
  the point left its window. `historial.json` ends in `"todas": true`.
- **The emails arrived:** 8 in the alert inbox, 4 `ALARM: "semana19-…"` and 4 `OK: "semana19-…"`, one per alarm and
  state, plus the subscription confirmation (read in the inbox, 2026-12-08). SNS executed 8 notifications; 8 arrived.

## 5. Teardown and inventory

- Manuel ran `destruir.sh --si --todo` (it needs `S19_PYTHON_BOTO` when the worktree has no `.venv`). The bootstrap
  went in 33 s and `semana19-control` in 95 s ([tiempos_despliegue.jsonl](../../semana-19/resultados/tiempos_despliegue.jsonl)).
- No stack left at 07:57 UTC. The inventory with the read-only profile ends in `"quedan": "nada"`.
- The two keys (`alias/semana19-alertas`, the bootstrap's) wait for deletion; pending-deletion keys are not billed
  (KMS pricing page, quoted in [base.md](../../semana-19/resultados/base.md)).
- The stacks were up from 06:38 to 07:57 UTC, about 1.3 hours.

## 6. Cost

Estimated first, with Manuel's OK (2026-12-07): 0.018382 USD expected and 0.052709 USD at worst for 6 hours, both
keys included; cap 0.10 USD.

Computed from the Price List (us-east-1, 2026-12-07) and the measured hours. No Cost Explorer call: the plan allows one
per activity with Manuel's OK, and a figure this small is under what Cost Explorer shows reliably for one day.

| Item | SKU | Quantity | USD |
|---|---|---|---|
| KMS customer managed keys, 1 USD per key-month, prorated hourly | U553K98XGDXCYHWS | 2 keys, 1.32 + 1.27 h | 0.003548 |
| Custom metrics, 0.30 USD per metric-month (upper bound: no free tier counted) | KG586CTNGQ4VRZKZ | 2 series, 1 h | 0.000822 |
| `GetMetricWidgetImage`, 0.02 USD per 1,000 metrics | EDDRQFQPARRD3RXJ | 43 metrics | 0.000860 |
| `GetMetricData`, 0.01 USD per 1,000 metrics (the check of #443, upper bound) | ST83NCNZMVRKWEVJ | ≤ 40 metrics | 0.000400 |
| KMS requests, 0.03 USD per 10,000 (upper bound) | MFEBZPX8NHM5FY7Z | ≤ 100 | 0.000300 |
| Alarms (10 alarm metrics) and the dashboard | EVETVUGEN3MUTMXM | within the free tier (A1: the account had none) | 0 |
| SNS: 9 emails, a few API requests | BZ4UZ2ERDQACBPJ4, QDX8G2WMY9NPXXPG | within the free tier (1,000 emails, 1,000,000 requests) | 0 |
| CloudWatch API (`PutMetricData`, `SetAlarmState`, `Describe*`) | UTXVGKBT732UDP5N | about 50 requests, within the free tier of 1,000,000 a month (D, ADR 0020 Costs) | 0 |
| **Total, upper bound** | | | **0.005930** |

Under the expected figure (the stacks were up 1.3 hours, not 6) and far under the 0.10 cap.

## 7. Validation per bullet

Each item of the plan's activity 8 ([Week 20 plan](../Fas5Sema20.md#8-the-cost-per-query-dashboard-and-the-budget-alarm)):

| # | Bullet of the plan | Status | Evidence |
|---|---|---|---|
| 1 | Dashboard in IaC, in the persistent control stack if $0 at rest | ✅ | ADR 0020 §1; `semana19-control` (#441); $0 at rest because nothing is deployed at rest |
| 2 | Cost per query p50, p95 and sum per hour | ✅ | Section 2, rows 1 |
| 3 | Tokens per query: input, output, cache read, cache write | ✅ | Section 2, row 2 |
| 4 | Cache hit ratio | ✅ | Section 2, row 2 |
| 5 | Share of calls per model and route | ✅ | Section 2, row 3; per model through a `SEARCH`, limited to 3 series by #443 |
| 6 | Success rate; latency p50 and p95 | ✅ | Section 2, row 4 |
| 7 | Throttled requests | ✅ | Section 2, row 5: Bedrock, Lambda and the HTTP API's `4xx` |
| 8 | The budget's actual and forecast spend | ⚠️ | A text widget with the budget and a link. No CloudWatch metric carries the forecast and `AWS/Billing` has none in this account (A2); the forecast stays in the budget's email. Activity 9 added a custom widget backed by a Lambda that reads the budget (#452, Manuel's option c); it was deployed for the run of 2026-12-09 but never loaded (0 invocations), so it is not verified ([`optimizado.md`](optimizado.md) §5) |
| 9 | A test checks that the widgets name metrics the code emits | ✅ | `test_tablero.py`, `tablero.fuera_del_codigo` (#439), 5 negative cases |
| 10 | Alarm: cost per query above the week 17 per-query budget | ✅ | Section 3: > 0.0693 USD from `perillas.tope_de_la_tarea` |
| 11 | Alarm: hourly spend above the authorized rate | ✅ | Section 3: > 1.00 USD, `UmbralGastoHoraUsd` |
| 12 | Alarm: a spike in throttled requests | ✅ | Section 3: Bedrock + Lambda ≥ 1 in 5 min. The API's 429s are on the dashboard only (ADR 0020 §3) |
| 13 | Alarm: tokens per query above p95 + margin, anomaly detection if free | ✅ | Section 3: > 90,000, static; anomaly detection would pass the 10 free alarm metrics |
| 14 | SNS email from the environment | ✅ | `CorreoAlerta` from `ALERTA_EMAIL`, never in the repo; topic on its own key, publish only from these alarms |
| 15 | The AWS Budget and its deny action stay as the last layer | ✅ | Unchanged in `semana19-control` |
| 16 | Firing test: synthetic metric, the email arrives, the alarm returns to OK | ✅ | Section 4: 4 of 4 to ALARM and back to OK, 8 notifications, 0 failed, 8 emails in the inbox |
| 17 | Deliverable: `tablero.md` with a screenshot during a run, the alarm list and the firing test | ✅ | This report, and activity 9's run (2026-12-09): the dashboard's 9 metric widgets drawn by CloudWatch (`GetMetricWidgetImage`) in the middle of the run and at its end, [`tablero/mitad/`](tablero/mitad/) and [`tablero/final/`](tablero/final/), with the alarm history over the run ([`optimizado.md`](optimizado.md) §5). Closed by activity 9; before it, ⚠️ (the image was from the firing test, not a run) |
| 18 | AIP-C01: D4, D5 | ✅ | [aip_c01.md](../../semana-19/resultados/aip_c01.md): D4 +3 concepts, D5 +2 |
| 19 | Time: ~2 h | ❌ | 2026-12-07 12:30 GDL to 2026-12-08 01:00 Los Mochis, across sessions; most of it waiting on the hourly alarm and the image |
| 20 | Cost: cents, within the free tier if possible | ✅ | Section 6: under 0.006 USD; alarms, dashboard, SNS and API calls in the free tier |

## 8. Findings

| Finding | Status |
|---|---|
| A dashboard `SEARCH` returns every series of the past two weeks: 14 `ModelId` and 6 `ApiId`, not the assumed 3 and 1 | fixed in #443 (`SORT` with a limit, a count that refuses a bare `SEARCH`); deployed for activity 9's run, where `imagen.py` read the deployed body and counted 25 metrics |
| CloudWatch sends `aws:SourceArn` and `aws:SourceAccount` to KMS and SNS when an alarm publishes to a topic on a customer managed key | measured: 8 of 8 notifications executed (ADR 0020's N) |
| `desplegar.sh` always synthesizes with `COMPUTO=1`, so `--solo-control` asks for the agent package it does not deploy | worked around with `S19_SIN_DEPENDENCIAS=1`; worth a fix so `--solo-control` does not need it |
| `destruir.sh` looks for `.venv` in the worktree | worked around with `S19_PYTHON_BOTO`, which is read on line 29 but not listed in the script's header; worth adding there |
| ADR 0020 (#438) broke two architecture tests on main, unseen because a PR of `.md` only does not run week 19's CI | fixed in #439 |
