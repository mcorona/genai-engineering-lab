# ADR 0017: throttling per route from the model quota, the agent's concurrency sized to it, a 60-second event age

Week 20, activity 6, finding H1. This is the design, fixed before the code. The results go in
[`semana-20/resultados/capacidad.md`](../../../semana-20/resultados/capacidad.md). The math is code:
[`semana-20/capacidad/limites.py`](../../../semana-20/capacidad/limites.py), and its test rebuilds every value in
[`spike/perfiles.json`](../../spike/perfiles.json) (`capacidad`) from the committed measurement and quota files.

**Marks:**
- **M** is Service Quotas, read with the read-only operator on 2026-12-02T17:46:58Z
  ([`cuotas.json`](../../../semana-20/resultados/capacidad/cuotas.json)).
- **D** is AWS documentation read on 2026-12-02, with its link.
- **R** is a fact computed in this repository.
- **N** is not stated by any source read.

## Context

- **H1:** the HTTP API stage has no throttling. Only Lambda reserved concurrency and the per-tenant budgets bound a
  flood ([`threat_model.md`](../../seguridad/threat_model.md)).
- **The quotas (M):**
  - Haiku 4.5 cross-Region: 50 requests per minute (L-CCA5DF70) and 5,000,000 tokens per minute (L-58BE175A);
  - Lambda: 400 concurrent executions (L-B99A9384);
  - API Gateway: 10,000 requests per second (L-8A5B8E43) and a burst of 5,000 (L-CDF5615A), per account and Region,
    shared by every API.
- **How Bedrock counts tokens per minute (D,
  [quotas-token-burndown](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas-token-burndown.html)):**
  - a request counts `InputTokenCount + CacheWriteInputTokenCount + OutputTokenCount × burndown`;
  - "`CacheReadInputTokenCount` don't contribute to this calculation";
  - the burndown is 5 for "all other Anthropic models version 4.7 and below". The page does not name Haiku 4.5, so its
    5 is inferred from its version.
- **Throttling on an HTTP API (D):**
  - it can be set per route on a stage, and "can't exceed account-level rate limits"
    ([http-api-throttling](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html));
  - `ThrottlingRateLimit` is a double and `ThrottlingBurstLimit` an integer
    ([update-stage](https://docs.aws.amazon.com/cli/latest/reference/apigatewayv2/update-stage.html));
  - a throttled client gets "`429 Too Many Requests`";
  - "Throttles are applied on a best-effort basis" and are "targets rather than guaranteed request ceilings".
- **An asynchronous event when the agent is at its concurrency (D,
  [invocation-async-error-handling](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-error-handling.html)):**
  - "For throttling errors (429) and system errors (500-series), Lambda returns the event to the queue";
  - it tries again "for up to 6 hours by default", with an interval that grows "from 1 second after the first attempt to
    a maximum of 5 minutes";
  - the maximum event age goes from 60 to 21,600 seconds
    ([PutFunctionEventInvokeConfig](https://docs.aws.amazon.com/lambda/latest/api/API_PutFunctionEventInvokeConfig.html));
  - the maximum retry attempts (0 to 2) are for "when the function returns an error". The agent's `retry_attempts=0`
    therefore does not stop the retries of a throttled event.
- **Reserved concurrency (D,
  [configuration-concurrency](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html)):** "You can
  reserve up to the Unreserved account concurrency value minus 100." ADR 0012 said 10; this ADR corrects it.
- **The measurement (R):** the cache run, main phase, 20 tasks
  ([`cache_detalle.jsonl`](../../../semana-20/resultados/cache_detalle.jsonl)). Caching is on and the router is off,
  which is the configuration in force ([`ruteo.md`](../../../semana-20/resultados/ruteo.md)).

  | Per query | Median | p95 | Maximum |
  |---|---|---|---|
  | Model calls | 5 | 10.1 | 12 |
  | Tokens that count for the quota (input + cache writes + 5 × output) | | 34,035.3 | 46,961 |
  | Latency, seconds | | 48.7165 | |
  | Longest model call, seconds | | | 10.6923 |

### What happens today

The agent has a reserved concurrency of 2, and the stage has no throttling.

1. A burst of `POST /consultas` is accepted, and each request gets its 202.
2. Past 2 questions at once, Lambda throttles the agent's asynchronous events and keeps them in its queue for up to
   6 hours.
3. The client polls and gives up. The eval gives up after 150 seconds (`agentes/comparar.py` `ESPERA_MAX_S`).
4. Meanwhile the row stays `en_curso`.
5. When the event finally runs, hours later, the user's token may have expired (60 minutes by default, ADR 0007), so
   the question ends in `error`. If the token has not expired, the model is paid for an answer nobody reads.

## Alternatives

| Choice | Options | Chosen | Why |
|---|---|---|---|
| Where to stop a flood | (a) the API stage, per route; (b) only Lambda concurrency, as today | (a) | the client gets a 429 at once instead of a 202 for a question that waits for hours; the queue holds no tokens |
| The bound for `POST /consultas` | requests quota; tokens quota; the agent's concurrency | the lower quota bound (requests), times 0.8 | the model quota is the hard limit; the concurrency is ours to size |
| The agent's concurrency | keep 2; size it to the API rate | size it: 4 | with 2 the queue forms at 2.46 queries per minute, below what the quota sustains, so the throttling would admit questions that then wait |
| Maximum event age | 6 hours (default); 60 seconds (the minimum) | 60 seconds | with the API throttled the queue is rare; an event older than a minute serves nobody, and ADR 0018 turns it into a terminal `error` |

## Decision

### 1. The rate of `POST /consultas` comes from the model quota

- Queries per minute the requests quota sustains: 50 / 10.1 = **4.9505**. The tokens quota sustains
  5,000,000 / 34,035.3 = **146.9063**. The requests quota binds, by a factor of about 30.
- Times a margin of 0.8: 3.9604 queries per minute, so a rate of **0.066 requests per second**.
  - The margin leaves 20% of the quota for what the p95 does not cover: tasks of up to 12 calls, and the judge or a
    test calling the same model.
  - Nothing else in the lab calls Haiku 4.5 in the same minute. The judge is Nova Pro, and batch has its own quotas.
- Burst: **4**, the agent's concurrency. Four questions can start at once and each finds a free agent.
- The throttle is per route, for every client together. Fairness between users stays with the per-tenant budgets of
  week 17.

### 2. The agent's reserved concurrency is sized to that rate: 4

- 3.9604 queries per minute that each take 48.7165 seconds at p95 means 3.2156 running at once, rounded up to **4**.
- The reserved total is then 4 for the agent, 5 for the questions function and 12 for the other functions: 21 of the
  300 the account can reserve (400 minus 100). No quota increase is needed.
- The cost of a flood is bounded by the API rate, not by the concurrency. At 0.066 requests per second the stage admits
  at most 5,702 questions a day.

### 3. The other routes

| Route | Rate (per second) | Burst | Why |
|---|---|---|---|
| `POST /consultas` | 0.066 | 4 | §1 |
| `GET /consultas/{id}` | 8 | 16 | each question in flight (4) polls once a second (the eval's `SONDEO_S`), with a slack of 2; the burst is two seconds of polls. The questions function reads one DynamoDB item per call |
| `POST /aprobaciones/{id}` | 1 | 2 | a person deciding one proposal at a time; 1 per second is far above human speed and stops a script |
| `GET /aprobaciones/{id}` | 1 | 2 | the same person, reading the order first (added in week 26) |
| stage default (`$default`) | 1 | 2 | any route without its own setting, so none is unthrottled |

All of them are far below the account's 10,000 per second.

### 4. Maximum event age of the agent: 60 seconds

- It is the minimum Lambda accepts. With §1 and §2 an event should not wait at all.
- If one does wait (a throttling of the Bedrock quota by someone else, a cold start storm), after 60 seconds it goes to
  the on-failure destination of ADR 0018, and the question ends in `error` with reason `vencida`. It never runs hours
  later.

### 5. Lab and prod

- Both profiles carry the same parameters and therefore the same values: same account, same quota, same measurement.
- When a profile's quota or measurement changes, `limites.py` gives the new values, and the test fails until
  `perfiles.json` has them.
- Prod's design is a REST API (ADR 0002). The same rate and burst would go to its stage's method settings. The lab
  synthesizes the HTTP API for both profiles.

## Consequences

- A client over the rate gets a 429 and must retry later. The eval sends one question at a time, so it is not affected.
- Throttling is best-effort (D): a burst can pass a few requests over the target. The concurrency and the per-task
  budgets still bound what those requests cost.
- The values are tied to the measured run. A model or prompt change that adds steps lowers the rate, and the test asks
  for the new values.
- The live check (activity 6, step 7) sends a short burst over the limit to routes that never reach the agent. It
  expects 429s, 0 agent invocations and 0 tokens.

## Costs

- Throttling and reserved concurrency have no charge of their own (D, ADR 0012).
- A request the stage throttles: whether it is billed is **N**. The live burst is capped at a few hundred requests, at
  most 9e-07 USD each (`apigw_http_solicitud`, M) if they are billed.
