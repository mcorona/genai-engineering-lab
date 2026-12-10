# Week 19, activity 2: predicted vs real cost

Predicted by `semana-19/costos/modelo.py` (`precios.json`). v1 is activity 2's model (token p95 of week 13); v2 is
the correction from activity 8 (the deployed agent's mean tokens). The real and error columns come from Cost
Explorer, read on 2026-11-21 (`resultados/costo_real.md`). Error = (real − predicted) / predicted.

## Parameters used

- Queries per day: 100; stack up 8 h per day; tokens at p95 of week 13 (input 52712, output 3978).
- Haiku 4.5, `us.` profile, regional prices (M, Price List 2026-11-13). Haiku 5.5 has quota 0 and is not used.
- Lambda: 512 MB and 3 s per query (declared assumption). Titan V2: 50 tokens per query. CloudWatch: 20 KB of logs per query. Cognito: 10 MAU. 1 GB of endpoint traffic per month.
- Credits: US$142, no expiry (H5, Manuel's Billing screen, D). Free tier is not applied (not measured).
- Profiles: lab = 1 AZ, Single-AZ database, 0 public IPv4, 2 endpoints, 2 KMS keys; prod = 3 AZ, Multi-AZ database (N), 2 public IPv4, 2 endpoints, 3 KMS keys.

## Predicted per hour and per query

| Version | Profile | Item | Predicted (USD) | Real (USD) | Error % | Marks |
|---|---|---|---|---|---|---|
| v1 | lab | per hour of stack | 0.041890 | 0.037562 | −10.3 | M |
| v1 | lab | per query | 0.07989162 | 0.038562 (bound) / 0.030913 (model) | −51.7 / −61.3 | M (Haiku 4.5, Lambda, Titan, API GW, CloudWatch) |
| v1 | prod | per hour of stack | 0.093260 | n/a | — | partial: RDS Multi-AZ N; prod was never deployed |
| v1 | prod | per query | 0.07989162 | 0.038562 (bound) / 0.030913 (model) | −51.7 / −61.3 | M |
| v2 | lab | per hour of stack | 0.041890 | 0.037562 | −10.3 | M (unchanged from v1) |
| v2 | lab | per query | 0.03094130 | 0.038562 (bound) / 0.030913 (model) | +24.6 / −0.1 | partial: ApplyGuardrail N |
| v2 | prod | per hour of stack | 0.093260 | n/a | — | partial: RDS Multi-AZ N; prod was never deployed |
| v2 | prod | per query | 0.03094130 | 0.038562 (bound) / 0.030913 (model) | +24.6 / −0.1 | partial: ApplyGuardrail N |

## Predicted per month (100 queries/day, 8 h/day)

No month ran at this volume, so there is no real column here.

| Version | Profile | Predicted total (USD) | Net with credits (USD) | Not measured (N, outside total) |
|---|---|---|---|---|
| v1 | lab | 249.9186 | 107.9186 | none |
| v1 | prod | 262.3673 | 120.3673 | RDS Multi-AZ, additional instance |
| v2 | lab | 103.0676 | 0.0000 | ApplyGuardrail, text units |
| v2 | prod | 115.5164 | 0.0000 | RDS Multi-AZ, additional instance; ApplyGuardrail, text units |

## Activity 8: the first real row

Source: Cost Explorer calls 2 and 3 of 3, period [2026-11-19, 2026-11-21) UTC, read on 2026-11-21. The base stack
was up 26.004 h inside it. Every figure in this section is in `resultados/costo_real.md`, which is rendered from
`resultados/eval_aws/costo_real.json`.

**Fixed per hour and per query.**

- **Fixed per hour:** VPC endpoints, RDS, KMS and Secrets Manager, 0.976755 USD, or 0.037562 USD per hour.
- **Per query:** the model, Bedrock, API Gateway, DynamoDB, S3, Lambda and Step Functions, 2.198034 USD over 57
  agent tasks.
- **Set apart:**
  - Cost Explorer itself, 0.02 USD;
  - activity 7's AgentCore charges, 0.001655 USD;
  - activity 7's model spend on the same UTC day, 0.481538 USD. That spend comes from activity 7's own spans; once
    it is set apart, the Haiku line equals activity 8's spans to the cent (1.762053 USD).

**Per query: the dominant item is Claude Haiku 4.5.** It is 1.762053 of the 2.198034 USD per query, or 80%.

- **v1 error: −61.3%** against the model part, and −51.7% against the upper bound, beyond ±20%.
- **Why v1 was off:** v1 priced week 13's local p95, 52,712 input and 3,978 output tokens. The deployed agent's mean
  over the same 57 tasks Cost Explorer billed is 21,273 input and 1,366 output tokens. Two causes:
  - **the statistic:** a p95 priced against a mean bill;
  - **the runs:** week 13's runs were Haiku 5.5 locally, and these are Haiku 4.5 behind the API.
- **No prompt cache:** 0 cached tokens were measured, so caching explains none of the gap.
- **The fix:** v2 takes that mean. It changes the model, not the number.
- **v2 error: −0.1%** against the model part, and +24.6% against the upper bound. The rest of the upper bound is
  Cost Explorer's "Amazon Bedrock" line, 0.432590 USD, which joins the Bedrock judge's job (an eval cost, not a
  query's), ApplyGuardrail and Titan, and cannot be split by service. v2 lists ApplyGuardrail as N until its price
  and units per query are measured.

**Per hour: −10.3% (lab), within ±20%, so the per-hour model is unchanged.** The total hides two items that move in
opposite directions:

| Item | Predicted (USD/h) | Real (USD/h) |
|---|---|---|
| VPC | 0.020000 (2 interface endpoints) | 0.028073 |
| RDS (instance and storage) | 0.019151 | 0.007591 |

- **VPC is higher:** the IaC has 3 interface endpoints (logs and states in the base, Secrets Manager in datos).
- **RDS is lower:** the cause was not verified.
- **Prod:** its per-hour row is n/a, since prod was never deployed.

## Per-item detail

### lab

| Item | Frequency | Mark | Amount | USD |
|---|---|---|---|---|
| KMS, customer managed keys (prorated) | per hour | M | 0.00273973 key-hour | 0.002740 |
| RDS db.t4g.micro, instance | per hour | M | 1 instance-hour | 0.016000 |
| RDS gp3, 20 GB (prorated) | per hour | M | 0.0273973 GB-hour | 0.003151 |
| Public IPv4 in use | per hour | M | 0 address-hour | 0.000000 |
| VPC interface endpoints (endpoints x AZ-hour) | per hour | M | 2 endpoint-AZ-hour | 0.020000 |
| Cognito, MAU | per month | M | 10 MAU | 0.150000 |
| CloudWatch Logs, storage | per month | M | 1 GB-month | 0.030000 |
| VPC endpoints, data processed | per month | M | 1 GB | 0.010000 |
| Step Functions, transitions per approval | per month | D | 0 transitions | 0.000000 |
| Haiku 4.5 (us.), input tokens | per query | M | 0.0527117 M tokens | 0.057983 |
| Haiku 4.5 (us.), output tokens | per query | M | 0.0039783 M tokens | 0.021881 |
| Lambda, GB-second | per query | M | 1.5 GB-s | 0.000016 |
| Lambda, requests | per query | M | 1 request | 0.000000 |
| API Gateway HTTP API, requests | per query | M | 1 request | 0.000001 |
| Titan V2, query embedding | per query | M | 0.05 K tokens | 0.000001 |
| CloudWatch Logs, ingestion | per query | M | 2e-05 GB | 0.000010 |
| AgentCore Gateway, invocations | per query | M | 0 invocations | 0.000000 |

### prod

| Item | Frequency | Mark | Amount | USD |
|---|---|---|---|---|
| KMS, customer managed keys (prorated) | per hour | M | 0.00410959 key-hour | 0.004110 |
| RDS db.t4g.micro, instance | per hour | M | 1 instance-hour | 0.016000 |
| RDS gp3, 20 GB (prorated) | per hour | M | 0.0273973 GB-hour | 0.003151 |
| RDS Multi-AZ, additional instance | per hour | N | 1 instance-hour | N |
| Public IPv4 in use | per hour | M | 2 address-hour | 0.010000 |
| VPC interface endpoints (endpoints x AZ-hour) | per hour | M | 6 endpoint-AZ-hour | 0.060000 |
| Cognito, MAU | per month | M | 10 MAU | 0.150000 |
| CloudWatch Logs, storage | per month | M | 5 GB-month | 0.150000 |
| VPC endpoints, data processed | per month | M | 1 GB | 0.010000 |
| Step Functions, transitions per approval | per month | D | 0 transitions | 0.000000 |
| Haiku 4.5 (us.), input tokens | per query | M | 0.0527117 M tokens | 0.057983 |
| Haiku 4.5 (us.), output tokens | per query | M | 0.0039783 M tokens | 0.021881 |
| Lambda, GB-second | per query | M | 1.5 GB-s | 0.000016 |
| Lambda, requests | per query | M | 1 request | 0.000000 |
| API Gateway HTTP API, requests | per query | M | 1 request | 0.000001 |
| Titan V2, query embedding | per query | M | 0.05 K tokens | 0.000001 |
| CloudWatch Logs, ingestion | per query | M | 2e-05 GB | 0.000010 |
| AgentCore Gateway, invocations | per query | M | 0 invocations | 0.000000 |


## Estimate to authorize activity 3

The base stack of activity 3 (KMS, VPC endpoints, IAM and budget), with 1 AZ in lab. Every item is measured (M), except the per-AZ multiplier of the endpoints, which comes from the official pricing page (D).

| Item | Price | Per hour (lab) |
|---|---|---|
| KMS, 2 customer managed keys | 1.00 USD per key-month (M, `us-east-1-KMS-Keys`) | 0.00273973 |
| Interface endpoints, 2 × 1 AZ | 0.01 USD per endpoint-hour (M, `USE1-VpcEndpoint-Hours`) | 0.02000000 |
| AWS Budgets, 1 budget | 0.00 USD within 62 budget-days a month (M, `BudgetsUsage`) | 0.00000000 |
| IAM | no charge | 0.00000000 |
| **Total per hour (lab)** | | **0.02273973** |

**A session of N hours = 0.02273973 × N USD** (lab). Examples: 1 h = 0.0227 USD; 4 h = 0.0910 USD; 8 h = 0.1819 USD.
Prod (3 AZ, 3 keys): 0.06410959 USD per hour. RDS Multi-AZ is not part of the base stack.

## Activity 7: estimated vs real

Real figures come from Cost Explorer on 2026-11-19: 2 calls, saved in `resultados/agentes/costo_cost_explorer.json`.
Cost Explorer days are UTC, so the runs of the evening of 2026-11-18 (CST) fall on 2026-11-19. Both days were still
marked Estimated. Every charge was covered by credits, so the net is 0. Cost Explorer does not split charges by
activity. Where other runs of the same days share a line, the real figure is an upper bound (≤).

| Item | Estimated (USD) | Real (USD) | Source of the real figure |
|---|---|---|---|
| Model, paths (a) and (b) | 0.24 | 0.6430 | the spans of the three runs: (a) discarded 0.1614, (a) 0.2405, (b) 0.2410. Cost Explorer bills Haiku 4.5 at the same 1.10 and 5.50 USD per million tokens; its line for both days is 0.7689 for 543,238 tokens, against 453,893 in the spans |
| Model, path (c) | ≤ 0.36 | 0 | no agent could be created |
| Gateway invocations and Policy authorizations | 0.0007 | 0.001655 | Cost Explorer: 56 invocations (0.00028) and 55 authorizations (0.001375). Only activity 7 used AgentCore |
| ApplyGuardrail | ≤ 0.29 | ≤ 0.1424 | Cost Explorer: 356 text units per policy over both days, from every run of those days |
| Lambda, API and logs | < 0.01 | 0.000492 | Cost Explorer: API Gateway; Lambda and CloudWatch billed 0 |
| Cost Explorer calls | not estimated | 0.02 | 2 calls at 0.01 USD each |
| **Total new spend of the activity** | **≈ 0.90** | **≤ 0.8075** | −10% at the upper bound |

The total was close, but the items were not:

- **Model cost per task was about twice the estimate.** A task of (a) used 17,146 tokens, against 7,154 to 8,223 input
  tokens per query in activity 6. The week 13 task message and the 4.6 steps per task explain it.
- **The unrun path (c) offset that difference.**
- **AgentCore was 2.4 times its estimate, and still under 0.002 USD.** The estimate counted 30 invocations and 20
  authorizations. The bill counts 56 and 55, which include `tools/list` and the live Policy test.

The stack hours (0.16 in the estimate) were not new spend, since the base stack ran all day.

## Week 20, activity 3: v3, prompt caching (predicted before the run)

v3 is v2 with prompt caching (`costos/modelo.py`: `cache_por_paso`, `costo_cache_usd`, `tokens_v3`). It prices each
model call of the week 20 corrected run (2026-11-23, 20 tasks, the same tasks the cache run repeats) with the design
of ADR 0014 (`CACHE_PROMPT=historial`, TTL 5 minutes). The cache prices are Price List rows (M), now in `precios.json`:
read 0.11 (SKU VJXPZKPF7EDCFXN3), write 1.375 with 5 minutes (CDG7WESKYQ9N9KDN) and 2.20 with 1 hour
(WTCBCUF6TGQ5M3NB), USD per 1M tokens, regional. The prediction file is
`semana-20/resultados/cache_prediccion.json`, committed before the run; a test fails if it changes.

The model reproduces the corrected run exactly without the cache: 0.927825 USD for the 20 tasks, a median of
0.034076. With the cache:

| Scenario | Hit probability | Per task, median (USD) | Per task, p95 | 20 tasks | Saving |
|---|---|---|---|---|---|
| Corrected run, no cache (real) | — | 0.034076 | 0.106158 | 0.927825 | — |
| v3 optimistic (central) | 1 | 0.021740 | 0.046182 | 0.510544 | 45.0% |
| v3 pessimistic | 1/3 (3 Regions) | 0.033436 | 0.098515 | 0.892078 | 3.9% |
| v3 worst | 0 | 0.039846 | 0.128702 | 1.082845 | −16.7% |

- Break-even hit probability: 0.27. With the 1-hour TTL, the optimistic total would be 0.602366 (35.1%).
- Latency: N. The docs give no figure for Bedrock.
- Per query in the quotation (lab, 100 queries a day, 8 h a day): v3 is 0.02555523 USD, against 0.0309413 for v2, and
  the month is 86.9094 USD against 103.0676 for v2. The two use different token bases (v2 is week 19's 57 tasks,
  v3 the corrected run), so the saving is read against the corrected run's own 0.046391 mean, not against v2.
  ApplyGuardrail stays N in both.

### The real row (run of 2026-11-26)

The same 20 tasks with `CACHE_PROMPT=historial` and the 5-minute TTL (`semana-20/resultados/cache.md` §4,
`cache_comparacion.json`):

| | v3 predicted (optimistic, central) | Real | Error |
|---|---|---|---|
| 20 tasks, USD | 0.510544 | 0.505822 | −0.9% |
| Median per task | 0.021740 | 0.022060 | +1.5% |
| p95 per task | 0.046182 | 0.050441 | +9.2% |
| Hit rate | 1 (scenario) | 1.0 (55 of 55 calls that could read) | — |

- **Within ±20%: v3 stands, with no v4.** v1, v2 and v3 stay in `costos/modelo.py`.
- The hit rate, the one unknown, came out at the optimistic end. The pessimistic and worst scenarios stay as the
  bounds of the quotation.
- Per task the error runs from −54.9% to +149.4%. The model takes a different number of calls each run (r05-es: 3
  against 11; c02-en: 10 against 6), and v3 prices the corrected run's calls. Over 20 tasks those differences cancel.
- Latency, N in the prediction: no gain at these prefix sizes (task latency over its calls 4.08 s, against 4.11 s
  without the cache).

## Week 20, activity 4: routing, not adopted (no v4)

The in-house router (R1, ADR 0015) was measured on the same 20 tasks and rejected (`semana-20/resultados/ruteo.md`
§6). The quotation keeps v3 with routing off, so the quoted cost per query stays 0.02555523 USD.

| 20 tasks, model only | Mean per task | p50 | p95 | Total |
|---|---|---|---|---|
| Cache run, Haiku 4.5 alone (v3's real row) | 0.025291 | 0.022060 | 0.050441 | 0.505822 |
| R1, the in-house router | 0.044264 | 0.036694 | 0.109934 | 0.885288 |

- At 100 queries a day for 30 days (3,000 queries) and each run's mean per task, R1 would add 56.92 USD a month of
  model: 132.79 against 75.87 USD.
- R1's prediction gave routes and a bound, not a central figure, so there is no predicted-vs-real error to report. The
  run fell between two predicted routes (0.429098 and 1.025042 USD) and at 45% of the bound (1.951023).

## Week 20, activity 5: batch inference for the data dictionary (on demand measured, batch refused by AWS)

The prediction was committed before the runs (`semana-20/resultados/lote/prediccion.json`, `semana-20/lote/prediccion.py`).
Marks: M is measured, S is a stated assumption, N is not measured (never added as 0). Real figures are from the
on-demand run's tokens at the Price List price (`semana-20/resultados/lote/on_demand.jsonl`); Cost Explorer's one call
(2026-12-05, `semana-20/resultados/lote/cost_explorer.json`) gives the same 0.210676 USD.

| Line | Predicted, expected (USD) | Real (USD) | Error |
|---|---|---|---|
| On demand, 101 records | 0.258961 | 0.210676 (M) | −18.6% |
| — input tokens | 83,919 | 67,719 | −19.3% |
| — output tokens | 30,300 (300 per record, S) | 24,761 (245 per record) | −18.3% |
| Batch, the same 101 records | 0.129480 | none: refused at the account level, and AWS declined to enable it (2026-12-05) | n/a |
| Stack hours (2 KMS keys, 26 h window) | 0.071233 | 0.001389 (Cost Explorer): three short cycles, not one 26-hour window | −98.0% |
| S3 requests | N | 0.000213 (Cost Explorer) | n/a |
| Judge, 30 records × 2 metrics (estimated in step 5) | 0.190530 | N: no tokens reported, not under the tag in Cost Explorer | n/a |
| Cost Explorer, one call | 0.01 | 0.01 | 0% |

- **Within ±20%: the model stands.** The on-demand line, the only one with a real figure, is −18.6%.
- **Why it erred, so the next prediction does better:**
  - The input used activity 3's characters per token: 2.937 median, a range of 2.70 to 3.57, measured on the agent's
    prompts. These dictionary prompts give 3.64, outside that range: they are dense JSON facts, not tools and SQL.
  - The output assumed 300 tokens per record; the answers averaged 245.
  - The bound held: characters / 2.0 gave 123,257 input tokens, 1.82 times the real.
  - The next prediction of this task uses 3.64 and 245, marked as measured on this prompt.
- **The quote per record, for LegacyBridge's enrichment:**
  - On demand: 0.002086 USD per record (M).
  - Batch: 0.001043 USD per record (S). The Price List's batch price is half the on-demand price; the job did not run.
  - Per 1,000 records (a column in two languages is two records): 2.09 USD on demand, 1.04 USD in batch (S).
- **The batch row stays quoted (S).** AWS refused batch inference for the account (`semana-20/resultados/batch.md`
  §4.3), so the 50% saving is the Price List's, not a measurement. The hours row erred by −98% because the prediction
  took the job's 24-hour window and the job never ran.

## Week 20, activity 9: the optimized run, v3 per query and v4 per hour (predicted vs real)

v4 is v3 per query, with the per-hour lines counted from the synthesized stack: 3 interface endpoints, 3 customer
managed keys and the Secrets Manager secret (ADR 0021 §3, `PERFILES_V4` in `costos/modelo.py`). v1 to v3 keep their
counts and their pinned figures. The prediction was committed before the run
(`semana-20/resultados/optimizado_prediccion.json`, #451); the run is `semana-20/resultados/optimizado.md`, and Cost
Explorer's one call (2026-12-10, `semana-20/resultados/optimizado/cost_explorer.json`) gives the agent's model cost to
the cent fraction of the spans.

**Per query (v3), the same 20 tasks with every adopted optimization (cache on, routing off):**

| | v3 predicted (optimistic, central) | Real (2026-12-09) | Error |
|---|---|---|---|
| 20 tasks, USD | 0.510544 | 0.490253 | −4.0% |
| With the 2 warm-ups | 0.565418 | 0.546109 (Cost Explorer: 0.546109) | −3.4% |
| Median per task | 0.021740 | 0.021235 | −2.3% |
| p95 per task | 0.046182 | 0.055494 | +20.2% |
| Hit rate | 1 (scenario) | 1.0 (54 of 54 calls that could read) | — |

**Per hour (v4, lab), against the bill.** The lines v4 counts, billed for 2.009 hours (the RDS instance's
0.032147 USD at 0.016 per hour):

| Line | v4 per hour | Over 2.009 h | Cost Explorer | Error |
|---|---|---|---|---|
| VPC interface endpoints (3) | 0.030000 | 0.060270 | 0.060000 | −0.4% |
| RDS db.t4g.micro | 0.016000 | 0.032147 | 0.032147 | 0% (sets the hours) |
| RDS gp3, 20 GB | 0.003151 | 0.006331 | 0.006211 | −1.9% |
| KMS customer managed keys (3) | 0.004110 | 0.008257 | 0.005376 | −34.9%: the bootstrap's key has no `proyecto` tag, so 2 of the 3 appear |
| Secrets Manager secret | 0.000548 | 0.001101 | 0.001127 | +2.4% |
| **Sum** | **0.053808** | **0.108106** | **0.104861** | **−3.0%** |

- **Within ±20%, both: v3 stands per query and v4 per hour.** v1 to v4 stay in `costos/modelo.py`.
- v3 and v4 price a query alike, 0.02555773 USD (lab, 100 queries a day, 8 h a day). v4 raises the lab's fixed month
  from 10.2437 to 13.1040 USD and the total from 86.9169 to 89.7772 USD.
- The p95 per task missed by +20.2%: c02-en took 11 steps against 6 in the corrected run. Only the 20-task total is
  held to ±20% (ADR 0021 §3).
- **KMS requests per query, N until now:** 120 at most (CloudTrail's event history over the run, every key and
  caller), 0.00036 USD per query at the Price List price (MFEBZPX8NHM5FY7Z). Billed 0: the account stays within the
  free 20,000 a month. It is not added to the quotation's total yet (`optimizado.md` §6).
- **The monthly quotation with the optimizations** (v4, 8 h a day; Multi-AZ's second instance and the Guardrail's text
  units are N, so every row is partial):

| Profile | Queries a day | Fixed per month (USD) | Per query (USD) | Total per month (USD) |
|---|---|---|---|---|
| lab | 100 | 13.104 | 0.02555773 | 89.7772 |
| prod | 10 | 30.024 | 0.02555773 | 37.6913 |
| prod | 100 | 30.024 | 0.02555773 | 106.6972 |
| prod | 1,000 | 30.024 | 0.02555773 | 796.756 |
