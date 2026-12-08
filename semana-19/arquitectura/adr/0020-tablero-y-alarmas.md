# ADR 0020: the cost-per-query dashboard and the alarms

Week 20, activity 8. This ADR fixes the design before any code is written. The results will go in
`semana-20/resultados/tablero.md` at the end of the activity.

**Marks:**
- **D:** AWS documentation, read on 2026-12-07, with its link.
- **A:** a read-only API call by the read-only operator. Pending until the next `aws login`; §Verifications lists them.
- **R:** a fact of this repository.
- **M:** the AWS Price List, with its SKU, as recorded in
  [`linea_base.md` §4.7](../../../semana-20/resultados/linea_base.md).
- **N:** stated by no source read. The firing test or the live run measures it.

## Context

- **What the agent already emits (R, `agente/metricas.py`):**
  - The EMF metrics go in namespace `LegacyBridge`, on the `invoke_agent` span line.
  - With no dimension: `TokensEntrada`, `TokensSalida`, `TokensCacheLectura`, `TokensCacheEscritura`, `Pasos`,
    `LatenciaMs`.
  - By `Ruta` (`fija` | `r1`): `CostoUSD` and `Respondida`.
  - That is 10 custom metrics, the free tier. This activity adds **no** metric.
- **Token accounting (R, `agente/presupuesto.py`):** with a cache point, Converse's `inputTokens` counts only the
  uncached input. The prompt the model saw is therefore `TokensEntrada + TokensCacheLectura + TokensCacheEscritura`.
- **What no stack has yet (R, `infra/cdk/app.py`):** a CloudWatch alarm, a dashboard or an SNS topic. The only alert
  today is the AWS Budget `semana19` (50% and 100% actual, 100% forecast, by email) with its deny action at 100%.
- **Teardown (R, `destruir.sh --todo`):** every `semana19` stack goes down after a session, `semana19-control`
  included. "At rest" therefore means "nothing deployed". The control stack is still the first one up and the last
  one down.
- **How the control stack is deployed (R, `desplegar.sh`):** the administrator deploys it with
  `aws cloudformation deploy`. It needs no bootstrap and no CloudFormation execution policy. Adding resources to it
  changes no `semana19-cfn-exec*` policy.
- **Prices and free tier (M, D [CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/)):**
  - A standard alarm costs 0.10 USD per alarm metric-month (EVETVUGEN3MUTMXM). The free tier is "10 Alarm metrics
    (only applicable to Standard resolution alarms that list metrics directly". It does not cover alarms on a
    Metrics Insights query.
  - A metric math alarm "incur[s] costs for each metric that you list in the alarm metric expression".
  - "For every anomaly detection alarm, there are three standard resolution metrics per alarm."
  - Dashboards: 3 free of up to 50 metrics each, then 3.00 USD per dashboard-month (ZXHCNVUBD6E8UPH8, 5P8PBB6MXV325TDC).
  - API requests: the free tier is 1,000,000 a month, not counting `GetMetricData`, `GetInsightRuleReport` or
    `GetMetricWidgetImage`. That covers `PutMetricData` and `SetAlarmState`.
- **Service metrics (D):**
  - **Bedrock**, namespace `AWS/Bedrock`, dimension `ModelId`. Metrics include `Invocations` and `InvocationThrottles`
    ("Number of invocations that the system throttled"). They are published "both with and without the `ModelId`
    dimension".
    The page does not say whether `ModelId` is the profile or the model when the call goes through an inference
    profile (**N**).
    Source: [monitoring-runtime-metrics](https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html).
  - **HTTP API**, namespace `AWS/ApiGateway`: `4xx`, `5xx`, `Count`, `Latency`, `IntegrationLatency`, by `ApiId` and
    `Stage`. It has **no** throttle (429) metric of its own: a 429 counts in `4xx`.
    Source: [http-api-metrics](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-metrics.html).
  - **Billing:** `AWS/Billing` `EstimatedCharges` is in `us-east-1` only, "represents worldwide charges", and needs
    "Receive CloudWatch Billing Alerts" turned on. It is sent "several times daily".
    The page does not mention AWS Budgets, and no source read says that Budgets publish a CloudWatch metric.
    Source: [monitor_estimated_charges](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/monitor_estimated_charges_with_cloudwatch.html).
  - **Anomaly detection:** it "trains on up to two weeks of metric data".
    Source: [CloudWatch_Anomaly_Detection](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Anomaly_Detection.html).
- **Thresholds the repo already holds (R):**
  - The per-task budget is `agente/construccion.politica_de_la_tarea`. With the default (`semana17`) it is
    0.063 USD and 46,000 tokens. With `techo_semana20`, which stays in use until activity 9, it is 0.12 USD and
    100,000 tokens.
  - Manuel's weekly cap is USD 10 (the `PRESUPUESTO_USD` comment, 2026-11-18).
  - Activity 3's run (`cache_detalle.jsonl`, the 20 main tasks, the configuration in use) has tokens per task
    (input + output + cache) of p50 23,498.5 and p95 81,677.15, with a maximum of 117,571. Its cost per task is
    p95 0.050441 USD and at most 0.06118 USD. These are inclusive quantiles, computed offline.

### Threat note (sec-mode, stage 1)

- **Assets:**
  - the alert email address, which is a CloudFormation parameter and is never in the repo;
  - the alarm notifications, which carry the alarm's ARN and therefore the account ID;
  - the ability to silence an alarm, which hides spend.
- **Trust boundaries:**
  - The SNS topic: only `cloudwatch.amazonaws.com` from this account may publish to it.
  - The `LegacyBridge` namespace: the agent writes it through EMF in its log group, with no `cloudwatch` permission.
    The firing test needs `cloudwatch:PutMetricData` and `cloudwatch:SetAlarmState`, which the read-only operator
    lacks, so it runs as the administrator (a 🔵 step).
- **Actors:**
  - anyone holding a role that can write metrics, who could fire a false alarm or poison the dashboard;
  - anyone who can change the topic, who could redirect the alerts.
- **Abuse cases:**
  1. A forged metric value. A low one cannot hide a real spike: CloudWatch adds points and never replaces them, so
     Maximum and Sum still see the real one. A high one fires a false alarm, which is noisy but not silent.
  2. Notifications go to another address after the topic policy or a subscription is changed.
  3. An alarm is set to `OK` by hand to hide a breach. It flips back at its next evaluation.
- **Data classification:** no PII and no secret. The notification body has metric names, thresholds and the account
  ID, and it goes only to Manuel's address.

## Alternatives

| # | Alternative | Why not |
|---|---|---|
| 1 | A stack of its own, deployed by CDK with the deploy role | It needs CloudWatch, SNS and KMS actions in a `semana19-cfn-exec*` policy. The control stack needs none, because the administrator deploys it. |
| 2 | Anomaly detection on tokens per query | It costs 3 alarm metrics and would take the total past the free tier's 10. Its model trains on up to two weeks of data, and our metrics exist only while a session is up. |
| 3 | An alarm on the HTTP API's 429s, through a Metrics Insights query | The free tier does not cover Metrics Insights alarms. A plain `4xx` alarm needs the `ApiId`, which the control stack does not know. |
| 4 | The budget's forecast on the dashboard | No CloudWatch metric carries it (Context). |
| 5 | The topic under the AWS managed key `alias/aws/sns` | CloudWatch cannot publish to it: that key's policy cannot grant CloudWatch. |
| 6 | The topic with no encryption at rest, with a cdk-nag AwsSolutions-SNS2 suppression | Manuel chose a customer managed key on 2026-12-07 (option a in §4). |

## Decision

### (1) Where it lives: the control stack

The dashboard, the alarms and the SNS topic go in `semana19-control`.
- Every metric they read is known by name before the other stacks exist. The `LegacyBridge` metrics have fixed
  dimensions. The service metrics are read without dimensions or through `SEARCH`.
- The control stack needs no new CloudFormation execution policy, because the administrator deploys it.
- Its lifecycle covers every session: it is up before the first query and down after the last.
- Its cost at rest is $0, because nothing is deployed at rest. Even while deployed, the counts below stay inside the
  free tier, provided the account has no other alarms or dashboards (A1).

### (2) The dashboard `semana19-tablero`

| Widget | Metrics | Statistic and period |
|---|---|---|
| Cost per query | `CostoUSD` by `Ruta` (a percentile cannot be added across routes, so one line per route) | p50 and p95 over 5 min; Sum over 1 h, `FILL(m_fija, 0) + FILL(m_r1, 0)` |
| Tokens per query | `TokensEntrada`, `TokensSalida`, `TokensCacheLectura`, `TokensCacheEscritura` | Average over 5 min |
| Cache hit ratio | `TokensCacheLectura / (TokensEntrada + TokensCacheLectura + TokensCacheEscritura)` | Sum over 5 min, metric math |
| Calls by route | `CostoUSD` SampleCount by `Ruta` | Sum over 5 min |
| Calls by model | `SEARCH('{AWS/Bedrock,ModelId} MetricName="Invocations"', 'Sum', 300)` | the ModelId values are read, not written (N) |
| Success rate | `Respondida` Average by `Ruta` | over 5 min |
| Latency | `LatenciaMs` | p50 and p95 over 5 min |
| Throttled requests | `AWS/Bedrock InvocationThrottles` (no dimension); `AWS/Lambda Throttles` (account); `SEARCH` on `AWS/ApiGateway` `4xx` by `ApiId` | Sum over 5 min |
| Budget | `AWS/Billing EstimatedCharges` (`Currency=USD`), if A2 finds it; a text widget with the budget's limit (`PRESUPUESTO_USD`) and a link to its page | Maximum over 6 h |
| Alarms | the alarm status widget, with the four alarms | n/a |

- **The forecast is not on the dashboard.** No CloudWatch metric carries the budget's forecast (D above). The
  forecast stays where it already is: the budget's "FORECASTED 100%" email. This narrows the plan's "budget's actual
  and forecast spend" widget.
- **Metric count:** at most 30 metrics, counted by a test against the 50 of the free tier. A `SEARCH` widget counts as
  the metrics it returns.
  - The first version assumed 3 series for `ModelId` and 1 for `ApiId`. Deployed on 2026-12-08, the bare `SEARCH`es
    returned 14 and 6: every earlier deploy leaves its inference profile IDs and API IDs in the metrics for two weeks.
  - Each `SEARCH` is now wrapped in `SORT(…, SUM, DESC, N)`, metric math's sort with a limit: the widget shows the 3
    (`ModelId`) or 1 (`ApiId`) series with the largest sum in the window. Checked with `GetMetricData`: 3 and 1.
  - The count reads N from the expression; a `SEARCH` without its limit raises instead of being counted.
  - How CloudWatch counts a `SEARCH` toward the 50 for billing is **N**.
- **A test checks the dashboard body:**
  - every `LegacyBridge` metric and dimension it names is in `metricas.METRICAS` and `metricas.DIMENSIONES`;
  - no widget names a metric the code does not emit (the plan's requirement).

### (3) The alarms, four, with 10 alarm metrics

| Alarm | Metric and condition | Alarm metrics | Missing data |
|---|---|---|---|
| `semana19-costo-por-consulta` | `MAX([m_fija, m_r1])` of `CostoUSD` Maximum over 5 min > the per-task budget in USD from `politica_de_la_tarea` with the deploy's environment: 0.12 with `techo_semana20`, 0.063 with `semana17` | 2 | `notBreaching` |
| `semana19-gasto-por-hora` | `FILL(m_fija, 0) + FILL(m_r1, 0)` of `CostoUSD` Sum over 1 h > 1.00 USD (10% of the USD 10 weekly cap in one hour) | 2, the same two metrics; a separate alarm counts them again | `notBreaching` |
| `semana19-throttling` | `InvocationThrottles` (no dimension) + `AWS/Lambda Throttles` Sum over 5 min ≥ 1 | 2 | `notBreaching` |
| `semana19-tokens-por-consulta` | `TokensEntrada + TokensSalida + TokensCacheLectura + TokensCacheEscritura`, Maximum of the sum over 5 min > 90,000 | 4 | `notBreaching` |

- **That is 10 alarm metrics, exactly the free tier.** A test sums them from the template and holds the total at 10
  or fewer.
- **The tokens alarm uses a static threshold, not anomaly detection.**
  - An anomaly detection alarm costs 3 alarm metrics, and that would take the total past 10.
  - Its model "trains on up to two weeks of metric data". Our metrics exist only for the hours a session is up.
  - The threshold is activity 3's p95 (81,677.15) plus about 10%, rounded to 90,000. That is below the
    `techo_semana20` cut at 100,000, so the alarm warns before the budget stops a query.
  - The sum of four per-metric Maximums is exact when one query lands in the 5-minute period. With several, it is an
    upper bound (each Maximum may come from a different query), so the alarm can fire early, never late.
- **The 429s of the API are on the dashboard, not in the alarm.**
  - The HTTP API has no throttle metric: a 429 is a `4xx`, mixed with 401s and 404s.
  - An alarm on `4xx` needs the `ApiId`, which the control stack does not know. The alternative, a Metrics Insights
    alarm, is outside the free tier.
  - The API's 429 is the protection working (ADR 0017). The alarm watches the throttling behind it: Bedrock and
    Lambda.
- **The hourly threshold and the email are parameters.** `UmbralGastoHoraUsd` defaults to 1.00, and Manuel can raise
  it at deploy time. `CorreoAlerta` is the existing parameter. The per-query and tokens thresholds come from the
  code, so they are decided in one place.
- **Every alarm action is the SNS topic**, on `ALARM` and on `OK`. The `OK` notification proves the return.

### (4) The SNS topic `semana19-alertas`

- One email subscription, to `CorreoAlerta`. AWS sends a confirmation email after each deploy, and Manuel confirms
  it (a 🔵 step); until then nothing is delivered.
- **Topic policy:**
  - `sns:Publish` only for `cloudwatch.amazonaws.com`, with `aws:SourceAccount` = this account;
  - deny of any request without TLS (`aws:SecureTransport` = false), which is cdk-nag AwsSolutions-SNS3.
- **Encryption at rest. Manuel chose (a) on 2026-12-07:**
  - **(a) A customer managed KMS key in the control stack**, `alias/semana19-alertas`, with a key policy that lets
    `cloudwatch.amazonaws.com` use it for the project's alarms only (`aws:SourceAccount`, and `aws:SourceArn` on
    `alarm:semana19-*`). The firing test proves that CloudWatch sends that context (**N** until then). CloudWatch cannot publish to a topic encrypted with the AWS managed `alias/aws/sns` key, because that
    key's policy cannot grant it. The price per key-hour is **N** until the Price List read (M1). The key is
    scheduled for deletion at teardown, like the others.
  - **(b) No SSE on the topic,** with a cdk-nag AwsSolutions-SNS2 suppression and its justification: the messages
    carry metric names, thresholds and the account ID, no data.
  - **Chosen: (a).** Security wins, and the cost is one key for the hours the stack is up.

### (5) The firing test, with no real spend

- **Alarms on `LegacyBridge` metrics** (cost per query, spend per hour, tokens):
  - one `PutMetricData` with one value above the threshold, with `Ruta=fija` where the metric has it;
  - outside any run, at a recorded time;
  - then wait for `ALARM`, the email, and the return to `OK` with `notBreaching` once the period passes.
- **The synthetic point stays in the metric.** CloudWatch cannot delete a data point, so `tablero.md` records its
  timestamp and value. The dashboard screenshot is taken from a run that does not include it.
- **Alarms on `AWS/*` metrics** (throttling):
  - `PutMetricData` cannot write to the `AWS/` namespaces, so the test uses `SetAlarmState` to `ALARM`;
  - this proves the action and the email, but not the threshold;
  - the threshold is proved by a template test, and by the live run if a throttle happens.
- **The steps run as a tool** with dry run by default and `--si`, like `en_vivo.py`. It writes the API's answers to
  `resultados/tablero/`. It runs as the administrator (a 🔵 step), because the read-only operator cannot write
  metrics or alarm states.

### Verifications still to run (read-only, $0)

| # | What | Call | Affects |
|---|---|---|---|
| A1 | Alarms and dashboards already in the account (the free tier is per account) | `cloudwatch describe-alarms`, `list-dashboards` | (1), (3) |
| A2 | Whether `AWS/Billing EstimatedCharges` exists (billing alerts on) | `cloudwatch list-metrics --namespace AWS/Billing` | the budget widget |
| A3 | The `ModelId` value for calls through the application profile | `cloudwatch list-metrics --namespace AWS/Bedrock --metric-name Invocations` | the calls-by-model widget |
| M1 | The KMS key price and the SNS email price | `pricing get-products` (AWSKMS, AmazonSNS) | (4), the estimate |

If A2 finds no billing metric, turning on "Receive CloudWatch Billing Alerts" is an account setting. Manuel does it
in the Billing console, or the widget keeps only the text and link.

## Consequences

- The dashboard and the alarms are up whenever a session is. They cost $0 while the account stays inside the free
  tier (A1).
- The forecast stays in the budget's email, and the API's 429s stay on the dashboard, out of the alarms. Both are
  narrower than the plan, and the reasons are written above.
- The per-query and tokens thresholds follow the code. If activity 9 changes the per-task budget or the cache, the
  test that reads `politica_de_la_tarea` moves the alarm with it. The 90,000 tokens threshold is checked again
  against activity 9's p95.
- Each deploy needs one email confirmation by Manuel.

## Costs

| Item | Price | Mark | While a session is up |
|---|---|---|---|
| Alarms | 0.10 USD per alarm metric-month (EVETVUGEN3MUTMXM); the first 10 alarm metrics are free | M | $0 with 10 alarm metrics, if the account has no other alarm (A1) |
| Dashboard | 3 dashboards of up to 50 metrics free, then 3.00 USD per dashboard-month (ZXHCNVUBD6E8UPH8, 5P8PBB6MXV325TDC) | M | $0 with at most 30 metrics, if the account has fewer than 3 other dashboards (A1) |
| Custom metrics | 0.30 USD per metric-month beyond the 10 free | M | $0: this activity adds none |
| `PutMetricData`, `SetAlarmState` | the first 1,000,000 API requests a month are free | D | $0: the firing test makes a handful |
| The alerts key | price per key | N until M1 | one key for the hours the control stack is up |
| SNS email | price per notification | N until M1 | a few emails per session |

At rest nothing is deployed, so the cost at rest is $0 (Context, Teardown). Step 3 of the activity turns the N rows
into figures from the Price List, with their SKUs, before anything is deployed.
