# Phase 5 · Week 20: Costs and performance for LegacyBridge on AWS

> Spanish names (folders, files, JSON keys, flags, stack names, status values) are explained in the [glossary](../docs/glossary.md). The documentation is in English. Spanish data and recorded results stay as they are: the README in each data or results folder describes them in English.

## Status (2026-12-10): week 20 closed

| Activity | Status | Result | Evidence |
|---|---|---|---|
| 1. Baseline and regression gate | Closed | Corrected run: 16/20, 0 tasks cut by the budget, 1.008147 USD of model. Accepted as the baseline although it does not pass week 10's rule | [linea_base.md](resultados/linea_base.md) |
| 2. Cost attribution | Closed | Cost Explorer shows 0.0985182 USD for `componente=agente`, the same as the spans and EMF | [atribucion.md](resultados/atribucion.md) |
| 3. Prompt caching | Closed | 20 tasks: 0.505822 USD against 0.927825 (−45.5%), 17/20, 55 of 55 possible cache reads hit. Quotation v3 was off by −0.9%. Cost Explorer shows 0.54729378 USD for `componente=agente`, the same as the spans; the activity cost 0.69 USD against the authorized 0.73 to 1.34 | [cache.md](resultados/cache.md) |
| 4. Model routing | Closed | The in-house router (R1): 16/20 against 17/20, no regression, but 0.885288 USD against 0.505822 (+75%), so it is rejected and `RUTEO` stays `off`. R2 (Intelligent Prompt Routing) not built. R3 (free models on the Mac): 18/20 and 19/20 at $0, a reference only | [ruteo.md](resultados/ruteo.md) |
| 5. Batch inference | Closed under plan B | On demand: 101 of 101, 0.210676 USD (−18.6% against the prediction), the same in Cost Explorer. Deterministic check 98/101; judge on 30: Correctness 1.00, Faithfulness 0.89. AWS refused batch inference for the account, so the batch line stays quoted. Manuel reviewed the data dictionary (6 corrected, 6 kept); it is not loaded into the KB | [batch.md](resultados/batch.md) |
| 6. Capacity | Closed | Throttling per route from the binding quota; H1, H4, H2, H10 and H14 fixed and verified live: 12 at once gave 5 admitted and 7 × 429; a forced timeout ended `error` at 130.89 s; 2 of 2 tasks exact with 6 passages through the guardrail; 33 of 33 resources on their key. Provisioned throughput priced, nothing bought: on demand wins at 10 to 1,000 queries a day. Real cost 0.918169 USD in Cost Explorer against the 0.68 USD cap, over it (credits cover it) | [capacidad.md](resultados/capacidad.md) |
| 7. Traces | Closed | One question traced end to end through the questions Lambda, the asynchronous hop, the agent loop and the tools Lambda; the gateway passes on the Root but publishes no span, and Step Functions gets the header but sends no segment. No content in any span; cold starts 150.1, 97.8 and 689.0 ms; 25,258 bytes of spans, under 0.0001 USD, within the free tier (X-Ray 0.000000 in Cost Explorer). The whole-run cap stopped 3 of 4 questions (0.5016 USD projected). Real cost 0.468353 USD against 0.35 estimated (+33.8%), cap 0.50 | [trazas.md](resultados/trazas.md) |
| 8. The dashboard and the alarms | Closed | The dashboard (11 widgets) and 4 alarms (10 alarm metrics, the free tier) in `semana19-control`, on its own key and topic. Firing test: 4 of 4 to ALARM and back to OK, 8 notifications, 0 failed, 8 emails. A `SEARCH` returned 14 and 6 series, not 3 and 1: limited in #443. Cost ≤ 0.006 USD against 0.018 estimated, cap 0.10 | [tablero.md](resultados/tablero.md) |
| 9. Optimized run and quotation v3 | Closed | Every adopted optimization at once (cache on, routing off, throttling): 20 tasks for 0.490253 USD of model against 0.510544 predicted before the run (−4.0%), and against the corrected run's 0.927825 (−47.2%: cache 0.321359, routing 0, the rest 0.116213). 16/20, no regression against the corrected run or activity 3; 1 silently wrong (c06-en). The dashboard drawn in the middle and at the end of the run; only the tokens alarm fired, as predicted. Cost Explorer: 0.546109 USD for the agent (the spans' figure), 0.652595 for the project, against 0.74 estimated. v3 per query (−4.0%) and v4 per hour (−3.0%) stand | [optimizado.md](resultados/optimizado.md), [ADR 0021](../semana-19/arquitectura/adr/0021-corrida-optimizada.md) |
| 10. CI, README and criterion 20 | Closed | `eval-semana-20` runs a test for each optimization the plan lists and the synth and cdk-nag of every stack, on any change to a file its tests read (#457). The week's README, AIP-C01 by concept, the week's cost from one Cost Explorer call (6.015572 USD of usage, plus a paid Support plan of 27.389282, 0 net), the final inventory (`"quedan": "nada"`), and criterion 20: met except the batch inference job | [README.md](README.md), [costo_semana.md](resultados/costo_semana.md) |

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-20/`. Each activity closes with a PR, green checks and a merge
before moving on to the next. Documentation goes in separate PRs.

- **Topic:** cost and performance engineering for a deployed GenAI agent:
  - **prompt caching** on Bedrock (cache points, TTL, what can be cached in an agent loop);
  - **batch inference** (where a tool-using agent can and cannot use it);
  - **model routing**: an in-house router behind `modelo.invocar` that follows Cascada's escalation idea, Bedrock
    Intelligent Prompt Routing, and Cascada itself as an offline reference;
  - **provisioned throughput** and capacity (priced and compared, not bought);
  - **observability for cost and latency**: CloudWatch metrics and dashboards, X-Ray traces from the week 17 span
    schema, CloudWatch generative AI observability.
- **Practice:** **a cost-per-query dashboard and a budget alarm** for LegacyBridge. Every optimization is measured
  against the week 19 baseline, on the same tasks, with the week 10 regression rule.
- **Criterion 20 (root README):** a cost-per-query dashboard and a budget alarm, with prompt caching, batch inference
  and model routing measured against the week 19 baseline. Every saving claimed in the README comes from a measured
  run, with success held by the week 10 rule.
- **Why it matters for clients:** after "can it run in our account?" comes "what will it cost at our volume, and how
  do we keep it from growing?". The answer is three things:
  - a dashboard that shows the cost of each query;
  - an alarm that fires before the bill does;
  - measured savings, each with its effect on quality.

  It is also AIP-C01 D4 (efficiency, 12%) and part of D2 and D5. It feeds the ±20% quotation, which is the Phase 5 exit
  criterion.

## Phase 5 context (weeks 19–24)

| Week | Topic | What week 20 takes from the week before | What week 20 must leave for the weeks after |
|---|---|---|---|
| 19 | AWS reference architecture, LegacyBridge deployed with IaC | The baseline per task (`semana-19/resultados/eval_aws_detalle.jsonl`), the quotation model v2 (`costos/modelo.py`), the `proyecto` tag (on the base and datos stacks only; the preparation puts it on every stack), the `modelo.invocar` interface (added in the preparation over the week 19 Converse adapter), the span schema in CloudWatch Logs, the `lab` and `prod` profiles, and the open findings H1 (throttling) and H4 (async timeout) | — |
| **20** | **Costs and performance** | — | This plan |
| 21 | Security, red teaming (garak or PyRIT, OWASP Top 10 for LLM) | — | The router and the cache as new attack surface, listed in the threat model (a cheaper model may obey injected text more easily; a cache must not be shared across users). The X-Ray traces, so the red team can follow an attack through the agent, the gateway and the tools. Throttling (H1) already in place |
| 22 | Azure and GCP equivalents, a second cloud | — | The cost and observability matrix rows (caching, batch, routing, provisioned capacity, dashboards, tracing), each with its AWS mechanism and its measured effect |
| 23–24 | AIP-C01 prep | — | D4 concepts with lab evidence in `resultados/aip_c01.md` |

- **The ±20% quotation.** Week 19 measured −10.3% per hour and −0.1% (model) or +24.6% (upper bound) per query, with
  model v2. Week 20 changes the cost structure (cache, routing, batch), so model v3 must predict the optimized run
  before the run. `resultados/cotizacion.md` gets the rows for v3 with their error.

## What is measured as the baseline (from week 19, per task)

These figures come from `semana-19/resultados/eval_aws_detalle.jsonl` (activity 8, run 3, 2026-11-19). Activity 1
re-reads them and checks them before anything uses them:

| Figure | Value |
|---|---|
| Rows with a cost (2 warm-up rows and the 20 main tasks) | 19 of 22 (17 of the 20 main tasks) |
| Model cost per task, median and maximum | 0.03708 and 0.06301 USD |
| Input tokens per task, median | 26,266 |
| Output tokens per task, median | 1,348 |
| Cache read and write tokens | 0 and 0 (no cache point is sent today) |
| Steps per task, median and maximum | 6 and 8 |
| End-to-end latency, median and maximum | 23.6 and 49.95 s (the maximum is the cold warm-up) |
| Success (week 13 verifier) | 9 of 20, a regression against 20/20 local by the week 10 rule |

The input-to-output ratio is about 20 to 1, and nothing is cached. The system prompt and the tool definitions are
re-sent on every step of a 6-step loop, so prompt caching is the first lever to measure. **The regression comes
first, though.** Any saving measured on a baseline at 9/20 says little, so activity 1 checks what week 19 activity 10
decided about the regression. If the regression is still open, fixing it is the first deliverable of the week.

## Default decisions

- **Same account, region, profiles and teardown discipline as week 19.**
  - `us-east-1`, `lab` deployed and `prod` only synthesized and quoted;
  - `desplegar.sh` and `destruir.sh` with dry run by default;
  - the read-only inventory must report `"quedan": "nada"` after every session;
  - every paid run is estimated with the quotation model, authorized by Manuel, and capped in code;
  - Cost Explorer calls (0.01 USD each) are authorized one by one.
- **One evaluation set for every comparison.**
  - The 10 + 10 CI golden tasks through the public API, with real Cognito tokens.
  - Success comes from the week 13 execution verifier, trajectory from the week 17 graders, and the regression
    verdict from the week 10 rule, against the corrected week 19 baseline.
  - Each optimization is measured alone first, then all of them together (activity 9), so each saving is
    attributed.
  - The "silently wrong" rate is reported for each variant: answers the agent gives with confidence that the verifier
    rejects (the SWAR idea from Manuel's Cascada benchmark). It matters most for routing, where a cheaper model can be
    wrong without failing loudly.
- **Optimizations go behind the week 19 interfaces.**
  - Caching and routing live in `modelo.invocar` (and the Converse adapter), with one config value each in
    `ia/config.py`. The agent loop does not change.
  - Turning an optimization off is a config change, and a test proves it.
- **Cost attribution by component.**
  - Bedrock **application inference profiles** wrap the `us.` profile, one per component: agent, judge, batch
    enrichment.
  - Each profile carries the `proyecto` and `componente` tags, so Cost Explorer can split model cost by component.
    Activity 1 verifies that this works with a cross-region system profile.
  - `componente` is added to every stack's tags and activated as a cost allocation tag.
- **Metrics come from the spans.**
  - The agent already emits the week 17 span schema to CloudWatch Logs.
  - Cost, tokens (including cache read and write), latency, steps, model and route per query become CloudWatch metrics
    through the Embedded Metric Format (EMF) in the same log lines, with no extra API calls from the Lambda.
  - The dashboard reads those metrics.
  - Custom metrics, alarms and dashboards have their own price and free tier. Activity 1 verifies them, and the design
    keeps the metric count small, with a written list of dimensions.
- **Tracing.**
  - X-Ray receives the same spans through OpenTelemetry (ADOT layer or OTLP with SigV4; activity 7 decides), with
    the trace id carried from the API through the agent, the gateway, the tools and Step Functions.
  - CloudWatch generative AI observability is evaluated on the same traces; it is used if it adds something the
    dashboard does not.
- **Routing, three variants, one interface:**
  - **(R1) in-house router** behind `modelo.invocar`, following Cascada's escalation idea. The cheapest model that has
    quota tries first, and the call escalates to a stronger one on signals the loop already has: a tool error, an
    empty or unparsable answer, a deterministic-layer block, step budget pressure, or the language. The candidate
    models and the escalation rules are fixed **before** the run, from activity 1's quotas and prices.
  - **(R2) Bedrock Intelligent Prompt Routing**, if activity 1 finds a router whose models include the ones
    LegacyBridge can use. If not, it is documented and not built.
  - **(R3) Cascada itself, as an offline reference on Manuel's Mac**, on the same 20 tasks against the lab
    PostgreSQL, with local models and the free tiers. It costs $0 in AWS. It shows what a cascade with local models
    would save, and why the deployed product still routes inside AWS: data residency, the client's account, latency.
- **Batch inference is not for the agent loop.** A tool loop needs each answer before its next step, and batch
  returns hours later. Batch is measured where LegacyBridge has single-shot work:
  - **enrichment of the data dictionary**: a description per column of the `legado` views, for the Knowledge Base
    and the week 16 audit;
  - **the LLM judge**: re-running the week 19 judge prompts.

  Batch has a minimum number of records per job (activity 1 verifies it), and the plan sizes the job to it.
- **Provisioned throughput is priced, not bought.** Activity 6 compares on-demand, cross-region, latency-optimized
  (if available for the model) and provisioned throughput at client volumes with the quotation tool, and writes the
  break-even. Nothing is purchased. A commitment is an irreversible spend and needs Manuel's explicit approval, which
  this plan does not ask for.
- **The budget alarm has three layers:**
  - the AWS Budget `semana19` with the deny action from week 19, recreated with the control stack (the week 19 teardown
    removed it);
  - a CloudWatch alarm on the EMF cost-per-query metric (a query that costs more than its budget) and on the hourly
    spend rate, with an SNS email;
  - Cost Anomaly Detection: week 19 left the monitor out of its stack, so activity 1 checks whether one is on.

  The alarm is tested by firing it with a synthetic metric, not by spending.
- **API throttling (H1) is part of capacity.** Rate and burst per route come from the model quota (50 requests per
  minute cross-region for Haiku 4.5, measured in week 19) and from the steps per query. Activity 6 sets them and
  tests them.

## Preparation (before activity 1)

| Item | Where |
|---|---|
| This plan committed as `semana-20/Fas5Sema20.md` (this file is the source, without the "Para Claude CLI" section) | PR "Week 20: plan and preparation" |
| A `semana20` dependency group, locked (boto3, moto, pytest, the OTel packages already pinned in week 17, and the ADOT or exporter pieces chosen in activity 7) | `pyproject.toml`, `uv.lock`, `semana-20/preparar/versiones.json` |
| A readiness check ($0): the week 19 stacks synthesize, the profiles sign in, the week 19 baseline file is present and parses, the cost allocation tags' status | `semana-20/preparar/verificar_entorno.py` |
| **Model access and quota for the routing candidates (can take days):** list the candidates' on-demand quotas. Manuel requests any increase in Service Quotas and accepts model access in the console | Manuel, console |
| `componente` tag added to every week 19 stack, and activated as a cost allocation tag. It only applies from activation on and takes up to 24 h, so it goes before any paid run | `semana-19/infra/cdk/app.py`, Billing console (Manuel) |
| `semana-20/**` in the paths of the required `regresion` check | `.github/workflows/evals-semana-06.yml` |
| `eval-semana-20` workflow without AWS ($0): tests, synth and nag of the new constructs, no skipped tests | `.github/workflows/eval-semana-20.yml` |

## Dependencies and parallel work

```
1 baseline + regression gate ──► 2 cost attribution (app inference profiles, tags, EMF)
                                        │
            ┌───────────────────────────┼───────────────────────────┬──────────────────────┐
            ▼                           ▼                           ▼                      ▼
      3 prompt caching           4 model routing (R1, R2, R3)   5 batch inference    6 capacity: throttling,
            │                           │                           │                provisioned throughput
            └───────────────┬───────────┘                           │                      │
                            ▼                                       │                      │
              7 X-Ray and GenAI observability ──► 8 dashboard and alarms                   │
                            └───────────────────────────────┬───────────────────────────────┘
                                                            ▼
                                   9 optimized run, quote v3 ──► 10 CI, README, criterion 20
```

| Can start right after activity 1 | Part | Needs |
|---|---|---|
| 3 | Cache points in the Converse adapter, the cacheable prefix measured offline (tokens of system prompt + tools against the model's minimum per cache point) | Week 19 Converse adapter |
| 4 | The router (R1) with its rules and offline tests; Cascada (R3) on the Mac, $0 in AWS | Week 19 `modelo.invocar`, Manuel's Cascada |
| 5 | The batch input file (one record per column of the `legado` views) and its schema tests | Week 16 audit, the KB dictionary |
| 6 | The capacity and provisioned-throughput math with the quotation tool, and the throttling values | Activity 1 prices and quotas |

What must wait: anything that compares live runs (2 first), the dashboard (7), the combined run (3 to 6), and the
README (last).

## Activities

### 1. Baseline and regression gate
- **The week 19 hand-off, checked:**
  - read the week 19 README hand-off list and confirm each item exists: the baseline file and its schema, the tags,
    the model interface, the span schema in the logs, and the `prod` window still to schedule;
  - recompute the baseline table above from `eval_aws_detalle.jsonl`, and fail if a figure differs.
- **The regression gate:**
  - read what week 19 activity 10 decided about the 9/20 result;
  - if a corrected run exists and passes the week 10 rule, it becomes the baseline;
  - if not, diagnose from the saved spans ($0) and fix the cause in a PR, then re-run only the 20 tasks, estimated
    and capped, until the rule passes or Manuel decides otherwise;
  - week 20 compares against a passing baseline, or states plainly that it does not.
- **Prices and limits** (Price List with catalog ids, or the official docs with link and date; M, D or N as in week
  19):
  - Haiku 4.5 cache write and cache read prices, the minimum tokens per cache point, the TTL options (5 minutes and 1
    hour), and how many cache points a request may carry;
  - batch inference: the discount, the models supported, the minimum and maximum records per job, the input and output
    format, and the expected turnaround;
  - Intelligent Prompt Routing: the routers available in `us-east-1`, their models, whether one includes a model
    LegacyBridge can use, and its price;
  - the routing candidates: per-token prices and on-demand quotas (tokens and requests per minute) of the cheaper and
    stronger models with access;
  - provisioned throughput: model units, the no-commitment and commitment prices for the candidate models, and
    latency-optimized inference if it exists for them;
  - application inference profiles: creation from a cross-region system profile, tagging, and how they show up in
    Cost Explorer;
  - CloudWatch: custom metrics, EMF, dashboards, alarms, Logs Insights, Transaction Search and X-Ray traces, each with
    its free tier;
  - CloudWatch generative AI observability: what it needs (ADOT, Transaction Search) and its price.
- **Deliverable:** `resultados/linea_base.md` (matrix and prices with catalog ids), `linea_base/verificar.py` ($0
  checks) and the regression status.
- **AIP-C01:** D4, D5.
- **Time:** ~1.5 h, plus the regression fix if it is open. **Cost:** $0, plus the re-run if needed (estimated and
  authorized first).

### 2. Cost attribution: application inference profiles, tags and metrics from the spans
- **Application inference profiles**, one per component (`agente`, `juez`, `enriquecimiento`), created from the IaC
  over the `us.` Haiku 4.5 profile, tagged `proyecto` and `componente`.
  - `MODELO_ID` in `ia/config.py` becomes the agent's application profile ARN.
  - The IAM policy of week 19 activity 5 is updated to that ARN, and still denies any other model.
- **EMF metrics** from the agent Lambda's span log lines:
  - per query: cost, input, output, cache read and cache write tokens, steps, latency, success state, model and route;
  - a namespace `LegacyBridge`, and dimensions limited to a written list (route, model, language), so the metric count
    stays known.
  - A test counts the metrics the code can emit.
- **The cost of a query, three ways**, on one small authorized run of a few tasks:
  1. from the spans (tokens × price);
  2. from the EMF metric;
  3. from Cost Explorer by `componente` the next day.

  Any disagreement is explained.
- **Deliverable:** `resultados/atribucion.md`, the updated IAM policy and its tests.
- **AIP-C01:** D4.
- **Time:** ~2 h. **Cost:** cents (a few tasks plus the stack hours), estimated and authorized first.

### 3. Prompt caching
- **Offline ($0):** measure the cacheable prefix of each step: system prompt, tool definitions, and the stable start of
  the conversation.
  - Count its tokens against the model's minimum per cache point.
  - Decide where the cache points go (after the system prompt and the tools; whether a rolling point on the
    conversation pays off), and which TTL (5 minutes or 1 hour) fits a 6-step loop and the gap between queries.
  - Predict the saving with the quotation model before running.
- **Code:** cache points in the Converse adapter behind one config value (`CACHE_PROMPT = off | sistema | sistema+herramientas | ...`).
  - The tokens read and written from the cache are already recorded (week 19 activity 8).
  - Tests: the request carries the cache points only when the flag is on, and the Guardrail and the prompt version are
    unchanged.
- **Security note for week 21:** the cache is per account and per prefix. The prefix must not contain anything
  specific to the user (tenant, `sub`, the question). A test checks that the cached prefix is the same for two
  different users.
- **Live:** the 20 tasks with the cache on. Compare with the baseline:
  - cost per task;
  - cache hit tokens per step;
  - first-step and later-step latency;
  - success by the week 10 rule.
- **Deliverable:** `resultados/cache.md`, quotation v3 for caching (predicted vs. real).
- **AIP-C01:** D4.
- **Time:** ~2 h. **Cost:** under a dollar (20 tasks, cheaper than the baseline if caching works), estimated and
  capped.

### 4. Model routing
- **(R1) in-house router:**
  - the candidates and the escalation rules are fixed in `ia/config.py` and in an ADR before the run;
  - the router lives behind `modelo.invocar`, and the loop, the budgets and the guardrails stay the same;
  - each escalation is a span attribute (`gen_ai.request.model` and a `ruta` attribute) and an EMF dimension;
  - offline tests: each rule escalates on its signal and only then, the budget counts the stronger model's tokens,
    and a router off is identical to week 19.
- **(R2) Intelligent Prompt Routing:** only if activity 1 found a router with usable models. Same 20 tasks, through
  the router ARN.
- **(R3) Cascada offline:**
  - the same 20 tasks on Manuel's Mac, the agent pointed at Cascada's LiteLLM proxy, the lab PostgreSQL;
  - $0 in AWS, with the free tiers (OmniRoute or the local models);
  - report success, silently-wrong rate, tier reached and latency.

  It is a reference, not a deployed path. The report says why: data residency, the client's account, the network path
  from Lambda.
- **(R0) local Haiku 4.5 baseline** (week 19 hand-off, item 6; Manuel's decision of 2026-11-23):
  - the same 20 tasks with week 17's local harness, run with Haiku 4.5 instead of Haiku 5.5;
  - it separates the model's effect from the port's: week 17's 20/20 was Haiku 5.5 run locally, and week 20's
    baseline (16/20) is Haiku 4.5 on AWS;
  - it is run before R1, from the Mac, estimated and capped (about 1 USD of model, like week 20's corrected run), and
    its four failures are compared with the deployed run's (c02 and r05 in both languages).
- **Live (R1, and R2 if it applies):** the 20 tasks. Report, per variant:
  - success;
  - silently-wrong rate;
  - share of calls per model;
  - cost per task;
  - latency;
  - the regression verdict.

  A router that saves money and loses success under the week 10 rule is rejected, and the report says so.
- **Deliverable:** `resultados/ruteo.md` with the three-way table and the decision, plus an ADR.
- **AIP-C01:** D4, D1.
- **Time:** ~3 h. **Cost:** about a dollar (20 tasks × 1 or 2 variants), estimated and capped. R3 is $0 in AWS.

### 5. Batch inference
- **Job:**
  - a description per column of the `legado` views, for the data dictionary, from the week 16 audit's facts and the
    column samples (synthetic, seed 42), as one record per column;
  - sized to the batch minimum from activity 1; if the views have fewer columns than the minimum, the record count
    and its padding are documented;
  - the input and output are in the encrypted bucket (week 19 key), and the job runs under a role limited to that
    bucket and the enrichment profile.
- **Comparison:**
  - the same records on demand (a sample if the minimum makes the full on-demand run wasteful), and the batch inference job;
  - cost per record, total cost, turnaround time, failures and retries;
  - quality, checked against the facts the audit already holds (a deterministic check where possible, the week 19
    judge on a sample where not).
- **Where batch fits in LegacyBridge** (enrichment, offline evals, nightly reports) and where it does not (the
  interactive loop): one table.
- **Deliverable:** `resultados/batch.md`, the enriched dictionary as a reviewed artifact (not loaded into the KB
  without Manuel's OK).
- **AIP-C01:** D4, D1.
- **Time:** ~2 h. **Cost:** cents to a dollar, depending on the batch minimum, estimated and capped.

### 6. Capacity: throttling, quotas and provisioned throughput
- **Throttling (H1):** rate and burst per route on the HTTP API stage, derived from the model quota and the steps per
  query, with the math in the ADR. Tests: synth carries the values, and a live burst over the limit gets 429 without
  reaching the agent (a few requests, $0 in model tokens).
- **Week 19 findings H2 and H10** (decided for week 20):
  - H2: ADR 0008 decided that the agent calls the Knowledge Base, and no code calls `Retrieve` today;
  - H10: the resources not on the project key (KMS at rest, partial in criterion 19).

  Each is fixed and re-checked with `verificar_desplegado.py`, or carried to week 21 with its reason.
- **Async timeout (H4):** a question whose agent times out or crashes reaches a terminal state (not `pendiente` until
  the TTL). Tested offline and live with a forced timeout.
- **Provisioned throughput, priced:** with the quotation tool, the monthly cost of on-demand, cross-region on-demand,
  latency-optimized (if it exists for the model) and provisioned throughput (with and without commitment), at three
  client volumes (queries per day from the quotation model's client parameters). It ends with the break-even volume, and
  the recommendation per volume. Nothing is bought.
- **Deliverable:** `resultados/capacidad.md`, the throttling ADR and its tests.
- **AIP-C01:** D4, D2.
- **Time:** ~2 h. **Cost:** cents (the stack up for the throttling and timeout tests).

### 7. Traces: X-Ray and CloudWatch generative AI observability
- **Decision (ADR):** how the week 17 spans reach X-Ray: the ADOT Lambda layer, or the OTLP exporter with SigV4 to the
  X-Ray endpoint, with Transaction Search on. It covers cold start cost, package size, price per trace and the effort
  to keep the schema.
- **One trace per query:**
  - the trace id carried from the API Gateway request through the asynchronous invocation (ADR 0007), the agent loop,
    the gateway (path b), the tools Lambda and Step Functions;
  - a test with a stubbed exporter checks parentage across the async hop, which is where week 17 found context lost.
- **CloudWatch generative AI observability:** turn it on for the lab, and read the same queries there. Record what it
  shows that the dashboard does not, and what it costs. Keep it only if it adds something.
- **Content capture stays off** (week 17 rule): no prompt or answer text in traces. A test checks it.
- **Deliverable:** `resultados/trazas.md`, with one example trace redacted (as an image and as JSON).
- **AIP-C01:** D5, D4.
- **Time:** ~2 h. **Cost:** cents (traces within the free tier, verified), estimated first.

### 8. The cost-per-query dashboard and the budget alarm
- **Dashboard (IaC, in the persistent control stack if its cost is $0 at rest, otherwise in the ephemeral stack):**
  - cost per query (p50, p95, sum per hour);
  - tokens per query split into input, output, cache read and cache write;
  - cache hit ratio;
  - share of calls per model and route;
  - success rate;
  - latency p50 and p95;
  - throttled requests;
  - the budget's actual and forecast spend.

  Every widget reads an EMF metric from activity 2 or a service metric. A test checks that the widgets name metrics the
  code emits.
- **Alarms (IaC, SNS email from the environment):**
  - cost per query above its budget (the week 17 per-query budget in dollars);
  - hourly spend rate above the authorized rate;
  - a spike in throttled requests;
  - tokens per query above p95 + margin, with anomaly detection if it is within the free tier.

  The AWS Budget and its deny action stay as the last layer.
- **Tests:** every alarm is fired with a synthetic metric value (PutMetricData of one data point, costing nothing
  measurable), the email arrives, and the alarm returns to OK. No real spend is needed.
- **Deliverable:** `resultados/tablero.md` with a screenshot of the dashboard during a run, the alarm list, and the
  firing test.
- **AIP-C01:** D4, D5.
- **Time:** ~2 h. **Cost:** cents, plus the dashboard and alarm prices from activity 1 (within the free tier if
  possible).

### 9. Optimized run and quotation v3
- **Combined configuration:** the cache settings from activity 3, the routing decision from activity 4, and the
  throttling from activity 6, all on.
- **Prediction first:** the quotation model v3 predicts the cost per query and per hour before the run, and the prediction
  is committed before the run starts.
- **Live:** the 20 tasks. Report:
  - success, by the week 10 rule against the baseline;
  - trajectory, from the week 17 graders;
  - silently-wrong rate;
  - cost per task, and each saving attributed: cache, routing, and the rest;
  - latency p50 and p95, cold and warm;
  - the dashboard during the run.
- **Real cost:** Cost Explorer by `proyecto` and `componente` the next day (with Manuel's OK). Fill the v3 rows of
  `resultados/cotizacion.md` with the error in %. If the error exceeds ±20%, fix the model, not the number.
- **The prod quotation, updated:** lab and prod monthly quotations with the optimizations, at the three client volumes of
  activity 6.
- **Deliverable:** `resultados/optimizado.md`, `resultados/optimizado_detalle.jsonl` (same schema as week 19's, plus
  route and cache fields) and the updated `cotizacion.md`.
- **AIP-C01:** D4, D5.
- **Time:** ~2.5 h. **Cost:** about a dollar or less, estimated and capped.

### 10. CI, README and criterion 20
- **`eval-semana-20` workflow (no AWS, $0):**
  - the unit tests (router rules, cache points, EMF schema, dashboard widgets against emitted metrics, alarm
    definitions, batch input schema, throttling values);
  - synth and nag of the new constructs;
  - the quotation model v3 tests;
  - no skipped tests.
- **`semana-20/README.md`:**
  - the baseline, and each optimization with its measured saving and its effect on success;
  - the routing decision;
  - batch: where it fits;
  - capacity and the provisioned-throughput break-even;
  - the dashboard and the alarms;
  - traces;
  - quotation v3 with its error;
  - what is lab-only.
- **Root README:** criterion 20 with links to evidence. The cost cross-cutting criterion updated with the v3 error.
  The Phase 5 table updated.
- **`resultados/aip_c01.md`:** D4 by concept, each with its lab evidence.
- **Hand-off to week 21, a short list:**
  - the router and the cache as attack surface;
  - the traces for following an attack;
  - throttling in place;
  - the open findings still carried from week 19 (H3, H5, H7, H8, H12, H14 and the H13 residual case), and H2 and
    H10 if activity 6 did not close them.
- **Teardown evidence:** the final inventory and the Cost Explorer total for the week.
- **AIP-C01:** D4, D5.
- **Time:** ~1.5 h. **Cost:** $0.

## Summary

| | |
|---|---|
| Estimated total time | ~21 h, plus the week 19 regression fix if it is open |
| Estimated cost | A few dollars in total: model tokens for the measured runs (activities 2, 3, 4, 5, 9), the stack hours while up, and small CloudWatch charges. Activity 1 replaces this with measured prices. Each paid run is estimated, authorized, capped in code, and checked in Cost Explorer |
| Cloud | AWS `us-east-1`, the week 19 stacks plus small additions (profiles, metrics, dashboard, alarms, tracing), tagged `proyecto` and `componente`, ephemeral except what costs $0 at rest |
| Risks | **The baseline:** the week 19 regression (9/20) makes every comparison weak until it is fixed. **Caching:** the cacheable prefix may be under the model's minimum, and caching may not pay for a 6-step loop with the TTL chosen (measured offline first). **Routing:** a cheaper model can be silently wrong (silently-wrong rate reported), and the routing candidates may lack quota (requested in preparation). **Prompt Routing:** may have no router with usable models (documented, not built). **Batch:** the minimum record count may exceed the real need (documented padding). **CloudWatch:** custom metrics and dashboards are priced per item (dimension list fixed). **X-Ray:** context lost across the async hop (tested offline). **Cost Explorer:** lag (read the next day), and tags that apply only from activation (activated in preparation) |

## Log

- 2026-11-22: plan created, to be handed to Claude CLI. It builds on week 19 (activities 1 to 9 merged; activity 10
  in progress). The baseline table is from `semana-19/resultados/eval_aws_detalle.jsonl`.
- 2026-11-23: week 19 closed (criterion 19 met except the mini eval, 9/20, and KMS at rest, partial). Preparation PR:
  this plan committed, with five corrections against what week 19 left:
  1. `modelo.invocar` did not exist: the preparation adds it (`semana-19/agente/modelo.py`) as a thin seam over the
     Converse adapter, with no change in behavior;
  2. the `proyecto` tag was only on the base and datos stacks: every stack now carries `proyecto`, `perfil` and
     `componente`;
  3. H2 and H10, decided for week 20, are added to activity 6;
  4. the budget `semana19` was removed by the week 19 teardown, and is recreated with the control stack;
  5. Cost Anomaly Detection is checked in activity 1, not assumed on. The hand-off to week 21 adds the H13 residual
     case.
- 2026-11-23: activity 1 ($0). The baseline table matches the file, but it is computed over the 22 rows, warm-ups
  included: "19 of 20" with a cost is 19 of 22, and 17 of the 20 main tasks; the latency maximum is the cold warm-up.
  Week 20 compares against the 20 main tasks (`resultados/linea_base.md`, section 2). The regression gate is open, and
  its re-run waits for Manuel's OK. Haiku 4.5 caches only from 4,096 tokens per cache point, more than the system prompt
  and the tools (about 2,800), so activity 3 puts the cache point at the end of the history.
- 2026-11-23: Manuel approved the corrected run: no `cachePoint`, a per-task ceiling of 0.12 USD and 100,000 tokens
  (`PRESUPUESTO_TAREA=techo_semana20`, a config value), its own cap of 2.50 USD, no prompt change for c02 or c06-en
  (they go to activity 4), about 1.05 USD expected. `linea_base/corrida.py` runs it. The week 19 README said
  `desplegar.sh` deploys computo; it does not, and the README now gives the computo command.
- 2026-11-23: **corrected run: 16/20**, 0 tasks cut by the budget, 1.008147 USD of model (cap 2.50). Under week 10's
  rule it is still a regression (0.8 in each language). The four failures (c02 in both languages, r05 in both) are
  model quality. Manuel accepted the run as week 20's baseline, stated as not passing; activity 4 escalates those
  cases. The deploy needed #327 (`iam:TagRole` for ia, broken by #322's tags). Week 20 keeps the 0.12 USD and 100,000
  token ceiling as its cap until activity 9 calibrates one on repeated runs.
- 2026-11-23: the two missing prices, read at $0 from the Price List (`precios.py`, 157 rows, all of them added). Nova 2 Lite is 0.33 / 2.75 USD per 1M; its usage type is `Nova2.0Lite`. A CloudWatch dashboard is 3.00 USD per month beyond the 3 free, a global price with no region.
- 2026-11-23: one Cost Explorer call (`ListCostAllocationTags`, 0.01 USD, Manuel's OK). `proyecto` is Active; `componente` is not listed yet, so Manuel activates it once Billing shows it, before activity 2 (`resultados/etiquetas_costo.json`).

- 2026-11-23: activity 2, code ($0). The three application inference profiles are in the ia stack, tagged with their
  component. The judge's copies Nova Pro, its week 19 model, not Haiku 4.5. `MODELO_ID` stays the copied system
  profile: the profile's ARN holds the account, so the stack passes it to the Lambda (`MODELO`), and
  `USAR_PERFIL_DE_APLICACION` in `ia/config.py` is the off switch. The EMF metrics ride on the agent span's line: 8
  metrics with dimensions model and route. Language is out, because the agent never receives it. The small run
  (`atribucion/corrida.py`, 4 tasks, cap 0.40 USD, about 0.30 USD with the stacks) waits for Manuel's OK and for
  `componente` to be active (`resultados/atribucion.md`).
- 2026-11-23: two items of week 19's hand-off had no activity (Manuel's decision):
  - the local Haiku 4.5 baseline goes to activity 4, as R0;
  - the prod window stays out of week 20. Prod is still only synthesized and quoted from the model (activity 9), as
    the default decisions say, and its per-hour figure stays unmeasured. Deploying prod would be its own session, with
    its own estimate and OK.
- 2026-11-24: activity 2, the run. `componente` and `perfil` were activated in Billing. The deploy needed #335: the
  profile description had a comma, which CloudFormation's pattern rejects, and the bootstrap echo printed the account.
  The run: 4/4 tasks answered, 0.0985182 USD from the spans and the same from EMF, against the 0.40 cap. The teardown
  ended in `"quedan": "nada"`. Cost Explorer by `componente` the next day closes the activity
  (`resultados/atribucion.md` §4).
- 2026-11-24: activity 1, the last item. Manuel checked Cost Anomaly Detection in the console: a monitor is on, and
  no anomaly is flagged (`resultados/linea_base.md` §4.9). Activity 8 uses it and does not create another one.
- 2026-11-25: activity 2 closed. One Cost Explorer call (`GetCostAndUsage` for 2026-11-24, 0.01 USD, Manuel's OK):
  `componente=agente` is 0.0985182 USD, the same as the spans and EMF. The day's total for `proyecto=semana19` is
  0.1802167 USD, the rest being the stacks' hours (`resultados/atribucion.md` §4).
- 2026-11-25: activity 3, offline part ($0).
  - The fixed prefix is 2,664 tokens (2,898 at the upper bound), under Haiku 4.5's 4,096: a point on the system prompt
    or the tools caches nothing.
  - Design (ADR 0014): the point goes at the end of the history from the second call on, plus the previous call's
    position, with a 5-minute TTL, off by default (`CACHE_PROMPT`). The budget, the span cost and EMF count the
    cache tokens at their prices, and one chat span per call records them.
  - Prediction, committed before the run: 45.0% saving if every call reads (0.511 USD for the 20 tasks), 3.9% at a
    1/3 hit rate, −16.7% if none does; break-even at 0.27 (`resultados/cache.md`).
  - The run waits for Manuel's OK.
- 2026-11-26: activity 3, the live run (Manuel's OK to the estimate of 0.73 to 1.34 USD).
  - Before paying: a review of #356 found no bug in the cache code; the risk was a stale agent package. #358 makes
    the run check the deployed zip against the repository's 6 cache files, require `CACHE_TTL` absent, and null the
    per-call columns of a task whose chat spans mixed with another's. The package was rebuilt before the deploy.
  - Deploy from scratch (the control template staged in a temporary bucket, deleted after), then computo with
    `CACHE_PROMPT=historial` (`cdk diff`: 64 resources to create).
  - **20 tasks: 0.505822 USD against the corrected run's 0.927825 (−45.5%)**, p95 −52.5%; 55 of 55 possible reads hit;
    17/20 (16/20 before); 0.547294 USD for the 22 tasks, cap 1.50. Caching works through the application inference
    profile and with the Guardrail, which the docs did not say.
  - Quotation v3's central scenario was off by −0.9% on the total: v3 stands. No latency gain at these prefix sizes.
  - Week 10's rule: still a regression (en 0.8, total 0.85), within the noise of the corrected run.
  - Teardown and the next day's Cost Explorer call close the activity (`resultados/cache.md` §6).
- 2026-11-27: activity 3 closed.
  - Teardown of 2026-11-26: the read-only inventory ends in `"quedan": "nada"`; 4,003 s.
  - Cost Explorer for 2026-11-26: `componente=agente` is 0.54729378 USD, the spans' 0.547294; cache reads and writes
    are their own usage types under the profile's tag. The day's total is 0.6805408 USD.
  - Real against authorized: 0.69 USD (with this call's 0.01) against 0.73 to 1.34.
- 2026-11-27 to 2026-11-29: activity 4, model routing (`resultados/ruteo.md`).
  - R0, Haiku 4.5 on week 17's local harness: 16/20, 0.829645 USD. The model's effect is c02 and c06; the port's is
    r05.
  - R1, the in-house router (ADR 0015): the design and the prediction were committed before the run. The first live
    attempt failed (Nova refuses a cache point beside a tool result, 0.041952 USD) and was fixed. The second: 16/20,
    no regression against the cache run, 0.885288 USD (+75%), 12 tasks ending on Sonnet 4.6. Both deploys were torn
    down to `"quedan": "nada"`.
  - R2, Intelligent Prompt Routing: no router with a usable Claude model, so it is documented and not built ($0).
  - R3, free models through OmniRoute on the Mac: free-mix 18/20, auto/best-free 19/20, $0, one model per run and no
    cascade. A reference, not a deployed path.
  - **Decision: Haiku 4.5 alone with the cache. The router is rejected and `RUTEO` stays `off`.** Quotation v3 does not
    change. Model spend for the activity: 1.758904 USD.
- 2026-11-29: activity 5, step 1 (inventory and design, $0).
  - The 6 `legado` views have 26 columns, and the loader's `legado.sql` is the same file. The deployed schema adds
    `artnot` (30). Week 16's audit has 46, with `prvcto` and `movinv`, and only those two hold personal data (5
    columns). `ocpcab` has no rows in seed 42.
  - Manuel's decisions: option (c) for the batch minimum, the audit's 46 columns in Spanish and English plus 9 table
    records (101, no padding); base without its interface endpoints during the wait (0.002740 USD per hour against
    0.022740).
  - ADR 0016: the job runs in `semana19-eval`'s bucket under `lote/`, with a role of its own. The boundary and the
    control stack do not change. The application inference profile is accepted by the API's pattern (D), and the live
    job confirms it; the `us.` profile is the fallback.
- 2026-11-29: activity 5, steps 2 and 3 ($0).
  - #388: `RolLote` in `semana19-eval`, base without its interface endpoints (`SIN_ENDPOINTS_DE_INTERFAZ=1`),
    `desplegar.sh --solo-lote`, inventory and cleanup of batch inference jobs; one IAM5 suppression, recorded.
  - #389: the runners and their offline tests. The cap's upper bound was wrong: characters / 4 under-counts the
    measured 2.70 to 3.57 characters per token. It now divides by 2.0, with a test.
  - #390: the prediction, committed before the runs: 0.469674 USD expected, 0.867882 at the bound. Manuel's OK.
- 2026-11-29: activity 5, step 4, the runs (`resultados/batch.md` §4).
  - The `--solo-lote` deploy took 346 s; the control stack was recreated, since the week before ended with `--todo`.
  - **On demand: 101 of 101 valid, 0 failures, 0 retries, 0.210676 USD**, median latency 1.75 s. All 101 answers
    came in a code fence. The input was 3.64 characters per token, outside activity 3's range.
  - **Batch: `CreateModelInvocationJob` refused** ("Your account is not authorized to perform this action. Please
    create a support case"). The input was deleted, no job exists, and the quotas are AWS's defaults.
  - Teardown with `--todo`; the inventory ended in `"quedan": "nada"`.
  - #391: an answer gave a placeholder address as a format example, so stored outputs write email shapes with `(at)`.
- 2026-11-30: activity 5, step 5 (`resultados/batch.md` §5).
  - #392: ten deterministic rules, merged before any answer was read for quality.
  - #393: **98 of 101 pass.** The 3 failures are `pii` on supplier contact columns: the model carried the table's
    personal-data risk down to the column.
  - #394, #395: the week 19 judge (Nova Pro, an evaluation job) on 30 records, Manuel's OK at a 0.34 USD cap.
    **Correctness 1.00; Faithfulness 0.89, none below 0.75.** It found 2 of the 3 rule failures. Deployed and torn
    down again to `"quedan": "nada"`.
  - Manuel sent the support case to AWS (Account and billing).
- 2026-11-30: activity 5, step 6 ($0). `batch_detalle.jsonl` and the enriched dictionary for review
  (`resultados/diccionario_enriquecido/`, not loaded without Manuel's OK). The quote:
  - on demand is −18.6% against the prediction, so the model stands;
  - per record, 0.002086 USD on demand and 0.001043 in batch (S) (`semana-19/resultados/cotizacion.md`).

  Also `batch.md` §6 (where batch fits) and §7, and AIP-C01 D1 and D4.
  - **Open:** the batch inference job, the record-by-record comparison, and the one Cost Explorer call. They wait for
    AWS's answer.
- 2026-11-30: activity 5, a second batch try after the case was sent: refused the same way, no job, no charge for
  inference. Torn down to `"quedan": "nada"` (`resultados/batch.md` §4.3). #398: `hechos.py` builds its SQL with
  quoted identifiers (sec-mode SAST).
- 2026-12-04: activity 4, the open cost item: one Cost Explorer call (`ruteo/costo_infra.py`, Manuel's OK) for
  2026-11-28 and 11-29 UTC. R1's infrastructure 0.420532 USD; R1's model 0.929259 USD, equal to its spans. R0's
  model spend is untagged and stays the spans' figure. Activity 4 in AWS: 2.179436 USD (`resultados/ruteo.md` §6).
  The one-call ledger moved to `costo_semana.llamada_registrada`, shared by both scripts.
- 2026-12-05: activity 5 closed under plan B. AWS refused batch inference for the account (case 179643742900770,
  2026-12-05), so the batch job, its metrics and the record-by-record comparison are not measured; the batch line
  stays quoted. Cost Explorer's one call (`lote/cost_explorer.py`, 2026-11-30 UTC): model 0.210676 USD, equal to the
  on-demand tokens at the Price List price; infrastructure 0.001601 USD; the judge's usage is not under the tag (N).
  `resultados/batch.md` §3, §4.3 and §7; `cotizacion.md`.
- 2026-12-05: activity 5, item 11: Manuel's review of the enriched dictionary (`diccionario_enriquecido/revision.json`),
  every recommendation taken: 6 entries corrected, 6 kept. `publicar.py` validates the review whole and applies it
  (`final`), keeping the model's answers. The review found an error no check flagged: `exidet`'s composite key. Still
  not loaded into the Knowledge Base.
- 2026-12-02: activity 6, steps 1 to 6 ($0 in AWS but read-only calls).
  - #411: quotas read (`cuotas.json`), the math (`capacidad/limites.py`), ADR 0017 and ADR 0018. Reading the code
    found that the week 13 loop's 180 s limit sat above the agent's 120 s timeout, and that a throttled asynchronous
    event waits up to 6 hours whatever `retry_attempts` says.
  - #413 (H1, H4): throttling per route, the agent's concurrency 2 → 4, event age 60 s, the on-failure destination,
    the loop's deadline and the `GET` safety net.
  - #414 (H2): `describir_esquema` retrieves the KB's meanings through `ApplyGuardrail`.
  - #416 (H10, H14): the base key on every resource that takes it; the bootstrap with its own key.
  - #415: provisioned throughput priced; on demand wins at the three volumes; nothing bought.
- 2026-12-04: activity 6, live attempt 1 (Manuel's OK: about 0.19 USD expected, 0.44 bound, then a 0.68 USD cap for
  both attempts). #417 built the live tool, simulation by default. Stack computo failed: its execution policy did not
  cover the approval role's fixed name from #416. Fixed in #418, with a test that crosses every named role with the
  execution policies. Everything torn down; the next deploy was paused that night and torn down too.
- 2026-12-05: activity 6, live attempt 2.
  - H1: 12 at once, 5 admitted, 7 × 429, 0 tokens.
  - H4: a forced timeout ended `error`/`timeout` at 130.89 s.
  - H2: 2 of 2 tasks exact, 0.0799997 USD.
  - The evidence phase failed twice against the live stacks and was fixed in #422: the read-only operator cannot
    decrypt the agent's environment, and CloudWatch publishes the guardrail's operation counts without its ARN. The
    guardrail checked 6 passages.
  - Torn down, inventory `"nada"`. Results in #424 and #425.
  - #426: a read-only `cifrado` phase reads H10 and H14 from CloudTrail's creation events and the deployed templates:
    33 of 33 resources on their key.
  - `verificar_desplegado.py`, which the plan names for the H2 and H10 re-check, was not re-run: the stacks were
    already down.
  - The real cost waits for the one Cost Explorer call (`resultados/capacidad.md` §8).
  - Manuel accepted the CloudTrail read in place of `verificar_desplegado.py`, rather than a new deploy.
  - The validation table per bullet and per finding is `resultados/capacidad.md` §9.
- 2026-12-06: activity 6 closed.
  - Real cost from Cost Explorer: 0.918169 USD against the 0.68 USD cap (+35%); credits cover it.
  - The first call missed 2026-12-04, so Manuel approved a second one (`vivo.py costo --desde`).
  - 13 bullets ✅, 1 ✅ by decision, 2 ❌ (time and cost); the five findings ✅.
- 2026-12-06: activity 7, step 1 ($0).
  - Read-only checks: Transaction Search is already `ACTIVE` (1% indexed, since 2026-10-09), `aws/spans` exists
    outside the IaC, Bedrock model invocation logging is off, and no stack is up.
  - The HTTP API has no X-Ray tracing, so the trace starts at the questions Lambda.
  - ADR 0019: the agent exports its locked spans as OTLP/JSON, signed with botocore's SigV4, with no layer and no
    new dependency. The trace context crosses the asynchronous hop inside the event (`traza`).
- 2026-12-06 to 2026-12-07: activity 7, the live run (Manuel's OK: about 0.35 USD, a hard cap of 0.50 in code, the
  indexing at 100% for the run).
  - The stack was up from 16:06 GDL. The proposal ran (44.27 s, 9,731 tokens, 0.013564 USD). The whole-run cap
    refused the other three questions: 0.5016 USD projected, over 0.5, mostly the stack's hours.
  - The trace reached `aws/spans` and was read back with `StartTraceRetrieval` in OTEL form. Two gaps were patched
    during the run and committed with tests in #434: W3C trace IDs, and `Init/…` cold start spans.
  - The gateway passes on the Root but publishes no span; Step Functions gets the header but sends no segment.
  - The indexing went back to 1%. The teardown stopped after `datos` when the admin session expired; rerun, it ended
    at 00:11 GDL, and the read-only inventory ends in `"quedan": "nada"`.
  - Results: `resultados/trazas.md`, with the redacted trace as JSON and as an SVG (`trazas/svg.py`).
- 2026-12-07: activity 7, the console and the cost window.
  - The console's generative AI observability view showed the question's trace (26 spans, 9,731 tokens, the Lambda
    platform's segments and a trajectory) but no cost; its Agents tab lists AgentCore agents only. Kept, at no
    charge of its own.
  - #436: the one Cost Explorer call is refused until the run's last UTC day is complete. Manuel gave the OK; it
    runs from 18:00 GDL on 2026-12-07.
- 2026-12-07: activity 7, the cost (closed). The one Cost Explorer call (2026-12-08 05:16 UTC, Manuel asked for it
  right away): 0.488353 USD of usage on 2026-12-06 and 2026-12-07, all covered by credits; 0.468353 without Cost
  Explorer's own line, +33.8% over the 0.35 estimate and under the 0.50 cap. The model, 0.013564, is the same as the
  spans; X-Ray 0.000000, so the traces were within the free tier. Bullet 9 is ⚠️: not cents (`trazas.md` §8).
- 2026-12-07: activity 8, the design.
  - ADR 0020 puts the dashboard, the four alarms and the SNS topic in `semana19-control`, which the administrator
    deploys with no execution policy. Every metric is known by name before the other stacks exist.
  - Narrower than the plan, with reasons: no CloudWatch metric carries the budget's forecast, so it stays in the
    budget's email; the API's 429s are a `4xx` with no `ApiId` in the control stack, so they stay on the dashboard.
  - The tokens alarm has a static threshold: anomaly detection would take the alarms past 10 alarm metrics and trains
    on up to two weeks of data.
- 2026-12-07 to 2026-12-08: activity 8, code and the live test (Manuel's OK: 0.018 USD expected, cap 0.10).
  - #439 to #441: the per-task limits in `perillas`, the dashboard and the alarms as data, the firing tool, and the
    resources in `semana19-control`; ValidatePolicy covers the new key and topic policies (0 findings).
  - Read-only checks: the account had no alarm, dashboard or anomaly detector; `AWS/Billing` has no metric.
  - Deployed 06:38 UTC (`--solo-control`, template staged in a temporary bucket). The firing test at 06:50 UTC: the
    four alarms went to ALARM and came back to OK (the hourly one at 07:51), 8 notifications, 0 failed, 8 emails.
    CloudWatch does send `aws:SourceArn` and `aws:SourceAccount` to a topic on a customer managed key.
  - Finding: the dashboard's `SEARCH`es returned 14 `ModelId` and 6 `ApiId` series; #443 limits them to 3 and 1.
  - Torn down at 07:57 UTC to `"quedan": "nada"`. Cost ≤ 0.006 USD, computed from the Price List; no Cost Explorer
    call. Results: `resultados/tablero.md`.
- 2026-12-08: activity 8, closed. AIP-C01 D4 +3 and D5 +2 concepts. Two fixes from the live run: the no-email check
  reads a PNG's metadata, not its pixels (#445), and `--solo-control` synthesizes without the agent package (#446).
  Validation per bullet in `tablero.md` §7: 17 ✅, 2 ⚠️ (the budget's forecast; the image is not from a run), 1 ❌
  (time).
- 2026-12-08: activity 9, step 1: ADR 0021. The synthesized `lab` stack has 3 interface endpoints, 3 customer managed
  keys and a Secrets Manager secret, against the model's 2, 2 and none: v4 fixes the per-hour lines before the run.
  The Secrets Manager price waits for the next `aws login` (A1).
- 2026-12-08: activity 9, step 2: v4 (#449); the prod synth follows ADR 0003 and ADR 0006 (#450); the Secrets Manager
  price read (0.40 USD per secret-month, BJ3PQ9BYGU6P632F); the prediction versioned before the run
  (`optimizado_prediccion.json`): 0.510544 USD for the 20 tasks (v3 optimistic), 0.053808 USD per hour for lab (v4).
  Manuel chose option (c) for the budget's forecast: a CloudWatch custom widget backed by a Lambda.
- 2026-12-08: activity 9, steps 3 and 4: the forecast widget (#452), the run's script (#453) and the dashboard images
  (#454). The estimate for the OK: central 0.74 USD, high 1.49, model cap 1.50 USD and 2,200,000 tokens in code.
  Manuel gave the OK to deploy, and a separate one for the run.
- 2026-12-09: activity 9, the live run.
  - The first deploy rolled `semana19-control` back: a role was created before its permissions boundary existed (a
    built ARN, not a `Ref`, so no implicit dependency). #455 makes every role in control wait for the policy, with a
    test. The rollback left nothing behind.
  - Deployed 14:40 to 14:59 GDL, computo at 15:34. The run 15:35 to 15:45 (21:35 to 21:45 UTC): 16/20, 0.546109 USD
    for the 22 tasks. The dashboard drawn at 15:40 and after the last task (0.001 USD). The tokens alarm went to ALARM
    at 15:41 and back to OK at 15:49 (c02-en, 97,690 tokens), as ADR 0021 §6 predicted; the other three stayed OK.
  - Torn down by 16:57 GDL (`--todo`); the read-only inventory: `"quedan": "nada"`, checked again on 2026-12-10.
- 2026-12-10: activity 9, closed. Cost Explorer's one call: 0.546109 USD for `componente=agente`, the spans' figure;
  0.652595 USD for the project, against 0.74 estimated. KMS requests per query measured from CloudTrail (120 at most,
  free tier). v3 −4.0% per query and v4 −3.0% per hour: both stand. Results: `resultados/optimizado.md`. Validation
  per bullet in its §9: 12 ✅, 1 ⚠️ (no task started cold), 1 ❌ (time). Activity 8's bullet 17 is closed by the
  run's images (now 18 ✅, 1 ⚠️, 1 ❌); the forecast widget was never loaded, so bullet 8 stays ⚠️. AIP-C01 D4 +3 and
  D5 +2 concepts.
- 2026-12-10: activity 10, CI (#457). Every test the plan lists already existed; most are week 19's, so
  `eval-semana-20` now runs 14 of week 19's test files, and a new `iac` job runs 8 stack test files and synthesizes
  every stack in lab and prod with cdk-nag at 0 non-compliant (lab 128 and prod 126 suppressed rules, each with its
  reason; the constructs week 20 added carry 3, all approved before). Both week workflows now run on any change to a
  file their tests read: ADR 0020 alone had skipped the tests that read it (#439), and #456's results had skipped
  `eval-semana-20`. `semana-20/tests/test_ci.py` holds the plan's list and the rule.
- 2026-12-10: activity 10, activity 9's bullet 7 (#458). The two cold warm-ups of activities 3 and 9 came out
  "unknown" because their agent REPORT lines were read before CloudWatch Logs indexed them; `arranque_con_espera`
  reads again while the questions function's lines are there and the agent's are not. For the next live run.
- 2026-12-10: activity 10, the week's README (#459), AIP-C01 by concept with the gaps after week 20 (#460), and the
  week's cost with the final inventory (#461). One Cost Explorer call (Manuel's OK): 6.015572 USD of usage from
  2026-11-24 to 2026-12-10, a paid AWS Support plan of 27.389282 USD (a finding for Manuel: it bills monthly), credits
  −33.404854, net 0; activity 1's 1.008147 USD of model ran on 2026-11-23, inside week 19's call. Inventory:
  `"quedan": "nada"`. The threat model lists H1 to H14; there is no H15, and the router has no row yet.
- 2026-12-10: **week 20 closed.**
  - **Criterion 20: met except the batch inference job** (AWS refused it; batch measured on demand, plan B). The
    dashboard and the budget alarm are tested; the budget's forecast widget is not verified. Caching measured
    (−45.5%), routing measured and rejected (+75%), week 10's rule applied to each.
  - **Criterion 19:** KMS at rest closed in week 20 (H10, H14); the mini eval stays a regression (16/20).
  - **Cross-cutting cost:** within ±20% at every check (v3 −0.9% and −4.0% per query, v4 −3.0% per hour).
  - **Cross-cutting security:** met, with open findings: H1, H2, H4, H10 and H14 fixed; H3, H5, H7, H8, H12 and
    H13's residual go to week 21; H6 and H11 accepted for the lab.
  - **The week's cost:** 7.023719 USD of usage gross (6.015572 in week 20's call and 1.008147 of model for activity 1;
    that day's stack hours are in week 19's call), plus
    27.389282 USD of Support, 0 net with credits.
  - Week 21 (security and red teaming) is next.
