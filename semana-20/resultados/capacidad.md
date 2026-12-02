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

*Pending (step 6).*

## 8. Live test and real cost

*Pending (step 7).*
