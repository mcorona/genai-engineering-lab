# ADR 0021: the optimized run and quotation v4

Week 20, activity 9. This ADR fixes the design before any code is written. The results will go in
`semana-20/resultados/optimizado.md` at the end of the activity.

**Marks:**
- **R:** a fact of this repository, or a figure computed by its code today (2026-12-08).
- **M:** the AWS Price List, with its SKU, as recorded in `semana-19/costos/precios.json`.
- **A:** a read-only API call by the read-only operator. Pending until the next `aws login`; §Verifications lists them.
- **N:** stated by no source read. The live run measures it.

## Context

- **What each activity decided (R):**
  - **Caching (activity 3, ADR 0014):** `CACHE_PROMPT=historial` with the 5-minute TTL. 20 tasks cost 0.505822 USD
    against 0.927825 without the cache (−45.5%), 17/20, and 55 of 55 calls that could read did read. v3 predicted
    0.510544 (−0.9%).
  - **Routing (activity 4, ADR 0015):** R1 was rejected at +75% cost with no gain in success. `RUTEO` stays off.
  - **Capacity (activity 6, ADR 0017, ADR 0018):** throttling per route, reserved concurrency and the agent's
    deadlines. They are not flags: every synth has them.
  - **Traces (activity 7, ADR 0019):** `TRAZAS_OTLP=on` is a synth-time choice; off by default.
  - **Dashboard and alarms (activity 8, ADR 0020):** in `semana19-control`, deployed with every session.
- **The cost model (R, `costos/modelo.py`):** v3 gives 0.02555773 USD per query and 0.04189 USD per hour for `lab`
  (100 queries a day, 8 hours a day). Its per-hour lines assume the `lab` profile of week 19, activity 2: 2 interface
  endpoints and 2 customer managed keys.
- **The synthesized `lab` stack today (R, a synth with the configuration of §1):**
  - 3 interface endpoints: `logs` and `states` in `semana19-base`, `secretsmanager` in `semana19-datos`;
  - 2 customer managed keys in the templates (`semana19-base`, `semana19-control`), plus the CDK bootstrap's key
    (activity 6, H10): 3 in all;
  - 1 Secrets Manager secret (the database's), with no line in the model;
  - 1 dashboard and 4 alarms (10 alarm metrics), within the free tier (ADR 0020, §Costs).
- **The bill already disagreed (R, `cotizacion.md`, week 19, activity 8):** 0.037562 USD per hour over 26.004 h, with
  the VPC above the model ("3 interface endpoints, not 2") and RDS below it. The per-hour lines were never fixed.
- **Two per-query lines are N (R, activity 6):** KMS requests (Decrypt, GenerateDataKey) per question and the
  guardrail's text units on retrieved passages. Both say "measured in the live run".
- **A pin on old figures (R, `tests/test_costo_real.py`):** the prediction of week 19, activity 2 (0.04189 USD per
  hour for `lab`, 0.09326 for `prod`) is recomputed by today's code. Changing `PERFILES` in place would change it.

## Alternatives

- **Change `PERFILES` in place.** Rejected: it rewrites old predictions that tests pin and documents cite.
- **Tracing on.** Rejected for this run: it measures nothing new, and it would add the traces' cold-start cost to
  the latency comparison with activity 3.
- **`PRESUPUESTO_TAREA=semana17`, production's default.** Rejected: it cut 5 of 20 tasks in week 19. The comparison
  needs no task cut, and the per-task budget is a guard, not an optimization.

## Decision

### 1. The configuration: every optimization that was adopted, nothing else

| Setting | Value | Why |
|---|---|---|
| `CACHE_PROMPT`, `CACHE_TTL` | `historial`, absent (5 minutes) | activity 3, adopted |
| `RUTEO` | absent (off) | activity 4, R1 rejected |
| Throttling, reserved concurrency, deadlines | as synthesized | activity 6; not a flag |
| `PRESUPUESTO_TAREA` | `techo_semana20` (0.12 USD and 100,000 tokens) | the corrected run and activity 3 used it, so the budget cuts no task and the comparison holds |
| `TRAZAS_OTLP` | absent (off) | activity 7 measured traces; tracing saves nothing, and activity 3 ran without it, so the latencies compare like for like |
| `CAMINO_HERRAMIENTAS` | absent (`directo`) | the default; activity 7 found the gateway publishes no span |
| `semana19-control` | deployed, with `ALERTA_EMAIL` | the dashboard and the alarms during the run (§6) |

With `techo_semana20`, the cost-per-query alarm's threshold is 0.12 USD (ADR 0020 takes it from the per-task budget).

**The deployed code is the repository's.** Activity 3 compared six agent files in the Lambda's zip with the
repository (`CODIGO_CACHE`). Activity 6 changed more of them (deadlines, terminal states, the guardrail on retrieved
passages), so this run compares **every** `.py` file under `semana-19/agente/`. Nothing is sent when one differs.

### 2. The run

- **Reused:** activity 1's `Corrida` (`linea_base/corrida.py`), as activity 3 did:
  - the warm-up and then the 10 + 10 CI golden tasks;
  - the public API with real Cognito tokens;
  - the week 13 verifier, the week 17 graders and the week 10 rule.
- **Its own files:**
  - `resultados/optimizado/` for the run;
  - `resultados/optimizado_detalle.jsonl` for the detail: activity 3's columns plus `modelos`, the model of each call
    taken from the chat spans.
- **Caps, over this run's files:** 1.50 USD and 2,200,000 tokens, with activity 3's reasoning:
  - v3's worst case is 1.175 USD for the 22 tasks;
  - the margin leaves room for one more task at the 0.12 ceiling.

### 3. The prediction, committed before the run: v3 per query, v4 per hour

- **Per task (v3, unchanged):** nothing in §1 changes the price of a model call against activity 3.
  - **Central:** v3's optimistic scenario, 0.510544 USD for the 20 tasks. Activity 3 measured a hit rate of 1.0.
  - **Bounds:** the pessimistic and worst scenarios.
  - **Reference:** activity 3's real 0.505822 USD. Per task the error ran from −54.9% to +149.4%, because the model
    takes a different number of calls each run. Only the 20-task total is held to ±20%.
- **Per hour (v4, new):** v4 is v3 with the fixed lines counted from the synthesized stack:
  - 3 interface endpoints;
  - 3 customer managed keys;
  - the Secrets Manager secret (its price: A1).
  - Its `lab` and `prod` profiles are new entries, so v1 to v3 and their pinned figures do not change.
  - A test synthesizes the stacks and fails when v4's counts differ from the templates. The next stack change then
    breaks a test, not the quotation.
- **Per month:** with v4:
  - `lab` at 100 queries a day and 8 hours a day;
  - `prod` at activity 6's three volumes, 10, 100 and 1,000 queries a day.
- **The file:** `semana-20/resultados/optimizado_prediccion.json`. A test fails if it changes after the run's commit.

### 4. Where the saving comes from, task by task

The saving is the corrected run's model cost minus the optimized run's, over the same 20 tasks. It splits into three
parts that add up to it exactly:

- **Cache:** the optimized run's own calls priced with no cache, minus their real cost. With no cache, the read and
  written tokens are priced as plain input.
- **Routing:** 0 when every call is Haiku 4.5. `modelos` shows that per call; if any call used another model, the
  run reports how much of the cost that model took.
- **The rest:** the corrected run minus the optimized run priced without a cache. This is how many calls and tokens
  the model took this time, against the baseline.

Fixed costs are attributed by line: what v4 adds to v3 per hour, and what activity 8's resources cost (0 in the free
tier, per ADR 0020).

### 5. Quality

- **Success:** the week 10 rule against the corrected run (16/20), the same report as activities 1 and 3, also set
  beside activity 3 (17/20).
- **Trajectory:** the week 17 graders.
- **The silently-wrong rate:** tasks answered (`respondida`) that the verifier rejects. One definition, reused from
  `ruteo/r0_local.py` (`silenciosamente_equivocadas`), not copied.
- **Latency:** p50 and p95, cold and warm (`resumen_latencia`), plus the first call and the calls after it, as in
  activity 3.

### 6. The dashboard during the run

- **The image:** after the last task, `GetMetricWidgetImage` draws the dashboard's metric widgets over the run's
  window.
  - Activity 8 drew it with a script in the scratchpad. This activity moves it into the repository
    (`semana-20/tablero/imagen.py`), with tests.
  - Price: 0.02 USD per 1,000 metrics, SKU EDDRQFQPARRD3RXJ (M, activity 8).
- **The alarms:** `DescribeAlarmHistory` over the same window. Both calls are read-only (A2).
- **The budget forecast (option c, Manuel's choice of 2026-12-08):** a custom widget beside the budget text. When the
  dashboard loads or refreshes, it calls `semana19-pronostico-presupuesto`. That Lambda in the control stack reads the
  budget `semana19` with `DescribeBudget` and shows its limit, actual and forecast. It never shows the account id that
  CloudWatch passes it, or an error's details.
  - Role: only `budgets:ViewBudget` on `budget/semana19`, and writes to its own log group (on the alerts key, like
    the topic, because control is deployed before base).
  - Cost per dashboard load, at most: 128 MB × 10 s (its timeout) = 1.25 GB-s × 1.06667e-5 USD (Lambda GB-s on ARM,
    M, `precios.json`) + 2e-7 USD per request (SKU K7BX6567RJ67A2KE, M) = 1.3533e-5 USD.
  - `DescribeBudget` has no row in the Price List for AWSBudgets (6 rows read 2026-12-08: reports 65GKVXQ58KMKSXD8,
    action budgets H8ZKA3NDUDG5HWHM, budget-days T2UVJ9XYT52FBFAF and others), so reading the budget adds no charge.
    It adds no custom metric either.
  - AWS Budgets updates the figures up to three times a day
    ([budgets-best-practices](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-best-practices.html),
    read 2026-12-08): the widget is as fresh as the budget, not as the run.
- **Predicted before the run (R):**
  - the tokens alarm (90,000) may fire, because activity 3's r05-en took 117,571 tokens;
  - the cost-per-query alarm (0.12 USD) should not fire, because activity 3's dearest task cost 0.061180 USD;
  - the spend-per-hour alarm (1.0 USD) should not fire, because the 22 tasks are predicted at 0.565418 USD.

  An alarm that fires sends its email. That is the alarm working, not a failure.

### 7. The two N lines per query

- **KMS requests per question:**
  - **Measured:** `cloudtrail:LookupEvents` over the run's window, Decrypt and GenerateDataKey on the base key,
    divided by the 22 tasks. Free, management events (A3).
  - **If it cannot run:** the line stays N.
- **Guardrail text units:** they stay N unless a free source gives them per call. None was found before this ADR.

### 8. The real cost

- **The call:** one Cost Explorer call the next day, by `proyecto` and `componente`, with Manuel's OK (0.01 USD).
- **Where it goes:** the v3 and v4 rows of `cotizacion.md` get their error in %.
- **Beyond ±20%:** the model is fixed, not the number.

### Verifications still to run (read-only, $0)

| # | What | Call | Used in |
|---|---|---|---|
| A1 | The Secrets Manager secret-month price, with its SKU | `pricing:GetProducts`, `AWSSecretsManager`, us-east-1 | §3, v4 per hour |
| A2 | The read-only operator may draw the image and read the alarm history | `cloudwatch:GetMetricWidgetImage`, `cloudwatch:DescribeAlarmHistory` (simulated with `iam:SimulatePrincipalPolicy`) | §6 |
| A3 | The read-only operator may read CloudTrail's event history | `cloudtrail:LookupEvents` (simulated) | §7 |

## Consequences

- **The run is activity 3's, on today's stack.** Any difference is the stack's or the model's run-to-run variance,
  and §4 separates the two.
- **v4 corrects a known gap before the run, not after it.** The rule "fix the model, not the number" still applies to
  what the run finds.
- **The quotation's per-hour figure rises** by one interface endpoint, one key and one secret. Step 3 of the activity
  computes it once A1 is in.

## Costs

The estimate is step 3 of the activity, with the quotation model and the deploy times of
`semana-19/resultados/tiempos_despliegue.jsonl`, before anything is deployed. The parts:
- the model, for 22 tasks;
- the stack's hours;
- the image;
- the Cost Explorer call.
