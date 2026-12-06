# Week 20, activity 6: capacity (throttling, quotas, terminal states, provisioned throughput)

[Glossary](../../docs/glossary.md) · [Week 20 plan](../Fas5Sema20.md) ·
[ADR 0017](../../semana-19/arquitectura/adr/0017-throttling-y-concurrencia.md) ·
[ADR 0018](../../semana-19/arquitectura/adr/0018-estados-terminales.md)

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

**Synth (#413):** `semana-19/tests/test_infra_capacidad.py` synthesizes lab and prod and finds these values on the
stage, with a snapshot per profile; a route without its setting fails the synth. 12 passed; cdk-nag 0 non-compliant.

**Live, 2026-12-05** ([rafaga.json](capacidad/vivo/rafaga.json)), with the agent deployed to crash before it is built
(`S19_FORZAR_FALLO=crash`, lab only), so no admitted question reaches the model:

| Requests at once | Admitted (202) | Most the bucket admits | 429 | Other | Admitted that ended `error` / `crash` | Agent spans | Tokens |
|---|---|---|---|---|---|---|---|
| 12 (3 × the burst of 4); the burst took 8.703 s | 5 | 5 (burst 4 + refill) | 7 | 0 | 5 | 0 | 0 |

The stage as deployed matched the profile on all four routes, read back with the read-only operator
([evidencia.json](capacidad/vivo/evidencia.json), `throttling.coincide`). **H1 holds.**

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

**Offline (#413):** `consultas/fallo.py` (the destination), the worker's deadline and the `GET` safety net; 73 tests,
mutation 58 of 58 killed. Negative tests: a failure record with an invalid id changes nothing; the token, the question
and the error message never reach the log; the forced failure is refused outside lab.

**Live, 2026-12-05:**
- **Timeout** ([timeout.json](capacidad/vivo/timeout.json)): one question, the agent deployed to sleep past its
  120-second timeout (`S19_FORZAR_FALLO=timeout`). The question ended `error` with reason `timeout` at 130.89 s, before
  the safety net's 210 s. 0 agent spans, 0 tokens.
- **Crash:** the 5 questions admitted by the burst (section 2) ended `error` with reason `crash`, written by the same
  destination.

**H4 holds.**

## 5. Retrieve on the query path (H2)

The design is in [ADR 0008](../../semana-19/arquitectura/adr/0008-describir-esquema-y-kb.md) (week 20 section,
#414):
- `describir_esquema` calls `Retrieve` with the question and adds up to 3 passages under `significados`, each with
  its source.
- Each passage goes through the guardrail with `ApplyGuardrail` (source INPUT) before the model sees it, because
  Converse's guardrail does not check tool results (D).
- The agent role may call `Retrieve` on the project's knowledge base only.

**Live, 2026-12-05** ([h2.json](capacidad/vivo/h2.json), [evidencia.json](capacidad/vivo/evidencia.json)):
- **Access first:** `POST /consultas` without a token got 401, and an approval that is not the caller's got 403.
  Only then were the tasks sent.
- **The two tasks**, through the normal agent with `KB_ID` (`TAREAS_H2`):

| Task | State | Exact answer | `describir_esquema` | Latency, s | Tokens in / out | USD | Trajectory |
|---|---|---|---|---|---|---|---|
| r05-es | `respondida` | yes | 1 | 53.28 | 30,621 / 2,371 | 0.0467236 | 0.928571, passes |
| s06-en | `respondida` | yes | 1 | 21.19 | 23,541 / 1,342 | 0.0332761 | 0.904762; the `pasos` note fails (more steps than the reference) |

- **Model spend:** 57,875 tokens and 0.0799997 USD, under the phase's cap of 0.30 USD and 200,000 tokens.
- **The guardrail checked the passages.** CloudWatch counts Converse's own guardrail calls under
  `Operation=ApplyGuardrail` too: once on Input and once on Output per model call.
  - This guardrail: 26 invocations, the same as the account's `ApplyGuardrail` total in the window, so no other
    guardrail ran.
  - Output 10, the same as the 10 model calls; Input 16.
  - Passages checked: 16 − 10 = **6**, the 3 passages of each of the 2 `describir_esquema` calls.
  - The guardrail intervened 0 times.
  - The agent logged "knowledge base not available" 0 times.
- `ApplyGuardrail` is a data event, so CloudTrail's event history does not show it (H11). The count comes from
  CloudWatch.

**H2 holds.** Reading the evidence needed one fix (#422): the read-only operator cannot decrypt the agent's
environment (H10 at work), so the guardrail's id comes from stack `semana19-ia`'s output, and the passages are counted
over the dimension sets CloudWatch actually publishes.

## 6. The project key at rest (H10, H14)

The design and the offline tests are #416:
- **H10:** the base key on the Lambda environments, every log group, the state machine, the vector bucket and the KB
  data source.
- **H14:** the CDK bootstrap with its own customer key for the assets bucket.

**Live**, read-only with the operator, on 2026-12-06 over the 2026-12-05 deploy ([cifrado.json](capacidad/vivo/cifrado.json),
`vivo.py cifrado`, #426):
- It reads CloudTrail's creation events and the deployed templates (CloudTrail hides a function's variables).
- 33 project resources, each on its own key, no failure:

| Resource | Key |
|---|---|
| The vector bucket, the approval state machine, the KB data source, the docs bucket | base |
| 15 log groups `/semana19/*` | base |
| 9 function events with variables (7 creations, 2 updates of the agent) | base |
| The CDK assets bucket | the bootstrap's own key (H14) |
| 4 functions without variables | `FuncionTokens` on the base key anyway; the guardrail creator, the loader and CDK's default security group handler on none (nothing to encrypt) |

- During the h2 window CloudTrail recorded 332 KMS events, counted by origin
  ([evidencia.json](capacidad/vivo/evidencia.json), `kms`). Among the origins: Bedrock, DynamoDB, S3, CloudWatch Logs,
  Lambda, and the agent's and tools' roles.

**H10 and H14 hold in the deployed account.** Two limits:
- **`verificar_desplegado.py` was not re-run.** The plan names it for this re-check. It reads live resources, and
  the stacks were torn down before this check was built. The CloudTrail read above checks the same keys, resource by
  resource. On 2026-12-05 Manuel accepted this read in its place, rather than a new deploy to re-run the script.
- **#416's residual risk is not observed.** The state machine was created on the key, but no approval ran, so the
  delivery of an execution's log under `ArnLike` on `SourceArn` was not seen.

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

The tool is [`capacidad/vivo.py`](../capacidad/vivo.py) (#417): one phase per run, simulation by default.
- **Caps in code:** the model's 0.30 USD and 200,000 tokens over every h2 attempt; the Cost Explorer calls Manuel
  approved (one, then a second on 2026-12-06), with the ledger written before each call.
- **The model is called only in h2.** The burst and the forced timeout cost 0 tokens.
- **Manuel's OK:** about 0.19 USD expected (0.44 bound) on 2026-12-02, then a total cap of 0.68 USD for both attempts
  on 2026-12-04.

**The runs:**
- **Attempt 1, 2026-12-04:** stopped when stack `semana19-computo` failed. Its execution policy did not cover the
  approval role's fixed name. The fix is #418, and its test crosses every named role with the execution policies.
  Everything was torn down.
- **Attempt 2, 2026-12-05:**
  - A first deploy on the night of 12-04 was paused and torn down before any phase ran.
  - Then: the burst, the timeout, h2, the evidence (#422) and the encryption check (#426).
  - Torn down with `destruir.sh --si --todo`.
  - The read-only inventory found nothing left (`"quedan": "nada"`).
  - The deploy and teardown times are in
    [`tiempos_despliegue.jsonl`](../../semana-19/resultados/tiempos_despliegue.jsonl).

| Finding | Result | File |
|---|---|---|
| H1 throttling | 12 at once: 5 admitted, 7 answered 429, 0 tokens | [rafaga.json](capacidad/vivo/rafaga.json) |
| H4 terminal states | `error`/`timeout` at 130.89 s (< 210 s); 5 × `error`/`crash` | [timeout.json](capacidad/vivo/timeout.json) |
| H2 Retrieve | 2 of 2 exact; 6 passages through the guardrail; 0.0799997 USD | [h2.json](capacidad/vivo/h2.json), [evidencia.json](capacidad/vivo/evidencia.json) |
| H10, H14 keys at rest | 33 of 33 resources on their key | [cifrado.json](capacidad/vivo/cifrado.json) |

**Real cost: 0.918169 USD against the 0.68 USD cap (+35%), over the cap.** From Cost Explorer, `UnblendedCost` by
service and record type, UTC days 2026-12-04 to 2026-12-06
([costo.json](capacidad/vivo/costo.json), ledger [cost_explorer.json](capacidad/vivo/cost_explorer.json)).

| Service | 12-04 | 12-05 | 12-06 | Total USD |
|---|---|---|---|---|
| Amazon Virtual Private Cloud | 0.12 | 0.33 | 0.02 | 0.47 |
| Amazon Relational Database Service | 0.070781 | 0.206452 | 0.021637 | 0.29887 |
| Claude Haiku 4.5 (Amazon Bedrock Edition) | | 0.08 | | 0.08 |
| AWS Key Management Service | 0.008065 | 0.02957 | 0.005376 | 0.043011 |
| Amazon Bedrock | 0.000014 | 0.012835 | | 0.012849 |
| AWS Secrets Manager | 0.001643 | 0.006263 | 0.000683 | 0.008589 |
| Amazon Simple Storage Service | 0.001282 | 0.003194 | 0.000241 | 0.004717 |
| Amazon API Gateway, Amazon DynamoDB | | 0.000133 | | 0.000133 |
| **Activity 6** | **0.201785** | **0.668446** | **0.047937** | **0.918169** |
| AWS Cost Explorer | | 0.06 | | 0.06 |
| **All usage in the window** | | | | **0.978169** |

- **Credits** cover all of it (−0.978169 USD), so the net charge is 0.
- **Cost Explorer's 0.06 USD** on 2026-12-05 is left out of the activity's total: activities 4 and 5 made their own
  calls that day, and the row does not say whose each call was.
- **The model:** 0.08 USD for Haiku 4.5, the same as the spans (0.0799997). The rest is infrastructure: the stacks were
  up about 6.3 h in attempt 1, 5.1 h in the paused deploy and 5 h in attempt 2, against the 3 h of the estimate.
  VPC and RDS are 84% of the total.
- **Two calls:** the first (2026-12-05, 21:57 GDL) asked for 12-05 and 12-06 only. The tool took its days from the
  live results, and attempt 1 left none. 12-05 was not complete yet (0.433456 USD then,
  [costo_llamada_1.json](capacidad/vivo/costo_llamada_1.json)). On 2026-12-06 Manuel approved a second call from
  12-04 (`vivo.py costo --desde 2026-12-04`), and the tool now allows two.

## 9. Validation per bullet and per finding

Each row of the plan's activity 6 ([Week 20 plan](../Fas5Sema20.md#6-capacity-throttling-quotas-and-provisioned-throughput)),
with its evidence.

**Per bullet:**

| # | Bullet of the plan | Status | Evidence |
|---|---|---|---|
| 1 | Throttling (H1): rate and burst per route, derived from the model quota and the steps per query, with the math in the ADR | ✅ | Section 1 and 2; [ADR 0017](../../semana-19/arquitectura/adr/0017-throttling-y-concurrencia.md); [`capacidad/limites.py`](../capacidad/limites.py) (#411, #413) |
| 2 | Test: synth carries the values | ✅ | `semana-19/tests/test_infra_capacidad.py`, lab and prod, 12 passed, cdk-nag 0 (#413) |
| 3 | Test: a live burst over the limit gets 429 without reaching the agent, $0 in model tokens | ✅ | 12 at once: 5 admitted, 7 × 429, 0 agent spans, 0 tokens ([rafaga.json](capacidad/vivo/rafaga.json)) |
| 4 | H2 fixed: the agent calls the Knowledge Base, as ADR 0008 decided | ✅ | `describir_esquema` calls `Retrieve` through `ApplyGuardrail` (#414); live 2 of 2 exact, 6 passages checked (section 5) |
| 5 | H10 fixed: the resources not on the project key | ✅ | The base key on every resource that takes it (#416); live 33 of 33 resources on their key (section 6, #426) |
| 6 | H2 and H10 re-checked with `verificar_desplegado.py`, or carried to week 21 with its reason | ✅ by decision | Not re-run: the stacks were down before the check was built. The CloudTrail read and the deployed templates check the same keys ([cifrado.json](capacidad/vivo/cifrado.json)) and the H2 evidence is read live ([evidencia.json](capacidad/vivo/evidencia.json)). Manuel accepted this in its place on 2026-12-05 |
| 7 | Async timeout (H4): a question whose agent times out or crashes reaches a terminal state, tested offline | ✅ | Section 4: 73 tests, mutation 58 of 58 killed (#413); [ADR 0018](../../semana-19/arquitectura/adr/0018-estados-terminales.md) |
| 8 | H4 tested live with a forced timeout | ✅ | `error`/`timeout` at 130.89 s, before 210 s; 5 × `error`/`crash` ([timeout.json](capacidad/vivo/timeout.json)) |
| 9 | Provisioned throughput priced: on demand, cross-region on demand, latency-optimized if it exists, provisioned with and without commitment, at three client volumes | ✅ | Section 7: every option with its SKU or link; latency-optimized and model-unit provisioned throughput are not offered for Haiku 4.5; 10, 100 and 1,000 queries a day (#415) |
| 10 | The break-even volume and the recommendation per volume | ✅ | Section 7: never at 8 h a day; about 10,500 (3 months) or 12,300 (1 month) queries a day over 24 h; on demand at all three volumes |
| 11 | Nothing is bought | ✅ | No provisioned throughput, reservation or commitment; the tool only reads the Price List (#415) |
| 12 | Deliverable: `resultados/capacidad.md`, the throttling ADR and its tests | ✅ | This report; ADR 0017 and 0018; `test_infra_capacidad.py`, `test_consultas_terminales.py`, `semana-20/tests/test_capacidad_*.py` |
| 13 | AIP-C01: D4, D2 | ✅ | [aip_c01.md](../../semana-19/resultados/aip_c01.md): D2 +2 concepts, D4 +3 (#427) |
| 14 | Time: ~2 h | ❌ | Steps 1 to 6 on 2026-12-02; two live attempts on 2026-12-04 and 2026-12-05, the first stopped by the deploy (#418) |
| 15 | Cost: cents, the stack up for the throttling and timeout tests | ❌ | 0.918169 USD from Cost Explorer against the 0.68 USD cap (+35%); credits cover it. Two attempts and a paused deploy kept the stacks up about 16 h, not 3 (section 8) |

**Per finding:**

| Finding | Fix | Offline | Live | Status |
|---|---|---|---|---|
| H1 throttling | #413, ADR 0017 | Synth, lab and prod, 12 passed | 5 admitted, 7 × 429, 0 tokens | ✅ |
| H2 Retrieve | #414, ADR 0008 | `test_agente_significados.py` and the role's `Retrieve` scope | 2 of 2 exact, 6 passages through the guardrail, 0 interventions | ✅ |
| H4 terminal states | #413, ADR 0018 | 73 tests, mutation 58 of 58 | `timeout` at 130.89 s; 5 × `crash` | ✅ |
| H10 keys at rest | #416 | `test_infra_cifrado.py` | 33 of 33 resources on their key, from CloudTrail and the deployed templates | ✅ |
| H14 bootstrap key | #416 (`--bootstrap-customer-key`) | `test_infra_cifrado.py` | The assets bucket on the bootstrap's key | ✅ |
