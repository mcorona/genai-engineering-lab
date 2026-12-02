# Week 20, activity 6: capacity (throttling, quotas, terminal states, provisioned throughput)

[Glossary](../../docs/glossary.md) · [Week 20 plan](../Fas5Sema20.md) ·
[ADR 0017](../../semana-19/arquitectura/adr/0017-throttling-y-concurrencia.md) ·
[ADR 0018](../../semana-19/arquitectura/adr/0018-estados-terminales.md)

This report fills in as the activity's pull requests merge. A section marked *pending* has no result yet.

## 1. The quota and the measured steps

Quotas, read with the read-only operator on 2026-12-02 ([cuotas.json](capacidad/cuotas.json)):

| Quota | Code | Value |
|---|---|---|
| Haiku 4.5 cross-Region, requests per minute | L-CCA5DF70 | 50 |
| Haiku 4.5 cross-Region, tokens per minute | L-58BE175A | 5,000,000 |
| Lambda concurrent executions | L-B99A9384 | 400 (100 must stay unreserved, D) |
| API Gateway throttle rate, per account and Region | L-8A5B8E43 | 10,000 per second |
| API Gateway throttle burst | L-CDF5615A | 5,000 |

A query takes from the tokens quota its uncached input, its cache writes and 5 times its output. Cache reads do not
count ([quotas-token-burndown](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-token-burndown.html), read
2026-12-02; the 5 for Haiku 4.5 is inferred from its version, as the page does not name it).

The steps, from the cache run (caching on, router off: the configuration in force), main phase, 20 tasks
([cache_detalle.jsonl](cache_detalle.jsonl)):

| Per query | Median | p95 | Maximum |
|---|---|---|---|
| Model calls | 5 | 10.1 | 12 |
| Tokens that count for the quota | | 34,035.3 | 46,961 |
| Latency, seconds | | 48.7165 | |
| Longest model call, seconds | | | 10.6923 |

## 2. Throttling per route (H1)

The math is [ADR 0017](../../semana-19/arquitectura/adr/0017-throttling-y-concurrencia.md) and
[`capacidad/limites.py`](../capacidad/limites.py). The values are in `semana-19/spike/perfiles.json`
(`capacidad`), the same for lab and prod.

- The requests quota sustains 50 / 10.1 = 4.9505 queries per minute; the tokens quota 146.9063. The requests quota
  binds.
- Times 0.8: 0.066 per second on `POST /consultas`.

| Route | Rate (per second) | Burst |
|---|---|---|
| `POST /consultas` | 0.066 | 4 |
| `GET /consultas/{id}` | 8 | 16 |
| `POST /aprobaciones/{id}` | 1 | 2 |
| stage default | 1 | 2 |

*Pending:* the synth test (step 5) and the live burst (step 7).

## 3. Concurrency and the event's maximum age

- The agent's reserved concurrency goes from 2 to 4, enough for 0.066 queries per second at the p95 latency.
- The maximum event age is 60 seconds (the minimum).
- Before: past 2 questions at once, Lambda kept the agent's events in its queue for up to 6 hours, with retries,
  although `retry_attempts` is 0. That setting covers only function errors.

## 4. Terminal states (H4)

The design is [ADR 0018](../../semana-19/arquitectura/adr/0018-estados-terminales.md): an on-failure destination, a
deadline in the worker (the loop stops at 98 seconds of the 120-second timeout; the week 13 loop's own limit was 180,
above the timeout) and a safety net in `GET` after 210 seconds. The state the threat model called `pendiente` is
`en_curso`.

*Pending:* the offline tests (step 5) and the forced timeout (step 7).

## 5. Retrieve on the query path (H2)

*Pending (step 3).*

## 6. The project key at rest (H10, H14)

*Pending (step 4).*

## 7. Provisioned throughput, priced

Nothing is bought. The tool is [`capacidad/aprovisionado.py`](../capacidad/aprovisionado.py), its result
[aprovisionado.json](capacidad/aprovisionado.json), and every price and rule, with its SKU or link, is in
[aprovisionado_precios.json](capacidad/aprovisionado_precios.json) (read 2026-12-02).

**What can be bought for Haiku 4.5 in us-east-1:**

| Option | For Haiku 4.5 | Source |
|---|---|---|
| On demand, cross-region regional (`us.`, in force) | 1.10 / 5.50 USD per 1M input / output, cache read 0.11, cache write 1.375 | M, JQDUC8Q4K8C6GSGH, X629GDA2GXAP6R54, VJXPZKPF7EDCFXN3, CDG7WESKYQ9N9KDN |
| On demand, cross-region global | 1.00 / 5.00, cache read 0.10, cache write 1.25 | M, DY4B4Q3TRTAY8V6G, XADKFYXVGBFBJSU7, V6YWAS4REFW47M5K, W4WDUUMEWN8ZMKYT |
| On demand in one Region | not offered: the model supports `INFERENCE_PROFILE` only | M, get-foundation-model |
| Latency-optimized | not offered (only Nova Pro has rows) | N |
| Provisioned throughput by model units | not offered: no Claude 4.x in the supported list; in us-east-1 only Nova, Titan and Cohere embeddings | D, [prov-thru-supported](https://docs.aws.amazon.com/bedrock/latest/userguide/prov-thru-supported.html); M, list-foundation-models |
| Reserved tier, 1 or 3 months, regional or global | 0.066 / 0.33 USD per hour per 1K input / output TPM (1 month, regional); 3 months is 10% less; global is 1/1.1 of regional (0.06 / 0.30) | M, eight SKUs in the evidence; rules D, [service-tiers-inference](https://docs.aws.amazon.com/bedrock/latest/userguide/service-tiers-inference.html) |

The Reserved tier's rules (D):
- the minimum is 100,000 input TPM and 10,000 output TPM;
- the load above the reservation overflows to the standard tier;
- cache writes count toward it;
- it is bought through the AWS account team.

The Price List rows say "1M TPM Hour" in their unit field and "Per Hour per 1K Input TPM" in their description. The
description is the one that matches on demand (R): 1K TPM for an hour is 60,000 tokens, which costs 0.066 USD at
1.10 per 1M, the 1-month price. So a 1-month reservation costs what on demand costs at 100% use, and a 3-month one, 10%
less.

**Monthly cost at three client volumes** (USD; 8 h stack day as in the quotation; per question, the
cache run's mean: 4,877 input, 5,671 cache write, 17,895
cache read, 1,847 output tokens):

| Queries per day | On demand, regional | On demand, global | Reserved 1 month, regional | Reserved 3 months, regional | Reserved 1 month, global | Reserved 3 months, global | Recommended |
|---|---|---|---|---|---|---|---|
| 10 | 7.59 | 6.90 | 7,227.59 | 6,504.89 | 6,570.54 | 5,913.54 | `bajo_demanda_geo` |
| 100 | 75.87 | 68.98 | 7,232.91 | 6,510.21 | 6,575.37 | 5,918.37 | `bajo_demanda_geo` |
| 1,000 | 758.73 | 689.76 | 7,286.05 | 6,563.35 | 6,623.68 | 5,966.68 | `bajo_demanda_geo` |

The reservation is billed at its minimum every hour of the month. Under it, cache reads are taken at the on-demand price
(their reserved price is N).

**Break-even**: the queries per day at which the minimum reservation costs what on demand of its geography costs:

| Reservation | Its minimum, USD per month | Load over 8 h a day | Load even over 24 h |
|---|---|---|---|
| `reservado_1_mes_geo` | 7,227.00 | never (gap 4,638.10 USD/month with the reservation full) | 12,284.1 |
| `reservado_3_meses_geo` | 6,504.30 | never (gap 3,915.40 USD/month with the reservation full) | 10,454.0 |
| `reservado_1_mes_global` | 6,570.00 | never (gap 4,216.45 USD/month with the reservation full) | 12,284.1 |
| `reservado_3_meses_global` | 5,913.00 | never (gap 3,559.45 USD/month with the reservation full) | 10,454.0 |

- **8 h a day:** the reservation is billed for 24 hours and used for 8, so no volume pays it back.
- **Even over 24 h:** it pays back above about 10,500 queries a day (3 months) or 12,300 (1 month).
  - At that volume the minimum reservation is still not full: it fills at 13,650.8 queries a day.
  - The 1-month reservation can beat on demand at all because it counts cache writes at the input price, not at 1.25 times it.
- **The ceiling today:** today's requests quota sustains about 13,800 queries a day at the mean model calls. The
  stage's throttle (section 2, set from the p95) admits 0.066 per second, about 5,700 a day. Reaching break-even needs
  both raised first.

**Recommendation:**
- **10, 100 and 1,000 queries a day:** on demand through the regional cross-region profile, as today.
- **Global on demand** is about 9% cheaper. It routes requests to any commercial Region, so it is the client's call on
  where their data may be processed.
- **No reservation** until the load is near 10,000 queries a day, spread over the whole day, and the quotas allow it.

## 8. Live test and real cost

*Pending (step 7).*
