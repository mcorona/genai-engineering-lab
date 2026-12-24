# ADR 0024: LegacyBridge on Google Cloud, the second cloud

Week 22, activity 3. The second-cloud design the plan asks for: what is ported and what is not, the services, the
diagram ([`semana-22/arquitectura/diagrama.mmd`](../../../semana-22/arquitectura/diagrama.mmd)), the security parity
([`paridad_seguridad.md`](../../../semana-22/resultados/paridad_seguridad.md)) and a first cost quotation. The facts
about prices, regions and quota are in [`linea_base.md`](../../../semana-22/resultados/linea_base.md) and the
[matrix](../../../semana-22/resultados/matriz.md), read on 2026-12-22 and 2026-12-23.

**Marks:**
- **R:** a fact of this repository, or a check run on the Mac on 2026-12-23.
- **D:** documentation read on 2026-12-22 or 2026-12-23, with its link in [Sources](#sources).
- **N:** stated by no source read.
- **M:** a price measured from a provider's pricing API; no Google Cloud price is M here: they are all D.
This activity cost **$0** (R): no cloud resource was created and no model was called.

## Context

- **The plan's default (R, [`Fas5Sema22.md`](../../../semana-22/Fas5Sema22.md)).** The second cloud is Google Cloud;
  Azure stays a paper column. The minimal port covers the asynchronous query flow, the hand-written loop with its
  budgets and the deterministic layer, the read-only SQL tool over PostgreSQL (seed 42, `legado` views), secrets,
  keys, logs and traces, and a budget with alerts. It does not port the approval workflow, the gateway with Cedar, the
  Knowledge Base, the prompt cache or the router. Terraform is the only IaC tool; deploy and teardown simulate by
  default and act with `--si`; the read-only inventory ends at "nada"; each billing query needs Manuel's OK.
- **What weeks 19 to 21 built on AWS (R).** An HTTP API with a Cognito JWT authorizer in front of a questions Lambda
  outside the VPC; the state store is DynamoDB (CMK, TTL 7 days, owner hash). The questions Lambda invokes the agent
  Lambda asynchronously: timeout 120 s, no retries, 60 s maximum event age, the loop's deadline at 98 s, an on-failure
  destination that stores `error` with `reason` `timeout`, `crash` or `vencida`, and a safety net in `GET` at 210 s.
  The agent calls Bedrock Converse on Claude Haiku 4.5 (the `us.` profile) with Guardrail v3; week 20's optimized run
  used the prompt cache in `historial` mode. The tools Lambda sits in an isolated VPC and reads RDS PostgreSQL as
  `copilot_ro` with IAM authentication. CloudWatch Logs and X-Ray carry spans and metrics; an SNS topic carries four
  alarms; a budget in USD 50 has a freeze action. The Knowledge Base is wired on the request path; the router is off;
  the gateway is proposal-only (ADR 0023); the approval workflow is a Step Functions state machine with a task token.
- **What activity 1 found on Google Cloud (R).** The week 12 project is active and billed in MXN; its service accounts
  and budget were deleted on 2026-10-29; no organization policy applies (the project has no organization). Claude
  Haiku 4.5 and 5.5 are enabled in Model Garden, but the three quota increase requests for Haiku 4.5 in `us-east5` were
  denied automatically on 2026-12-23 with a granted value of 0, and the Basic support plan cannot open a technical
  quota case. Gemini 3.5 Flash answers HTTP 200 on the `global` and `us` multi-region endpoints and HTTP 404 in
  `us-east5` and `us-central1`. `us-east5` has no Model Armor, Cloud Tasks or API Gateway; all three exist in
  `us-central1`.
- **The comparison changes the cloud and the model (R, decision of 2026-12-23).** While Claude has no quota, activity 6
  uses Gemini 3.5 Flash on the `us` multi-region endpoint for the main comparison against AWS. The comparison then
  changes two things at once: Claude Haiku 4.5 on Bedrock against Gemini 3.5 Flash on Google Cloud. The `us`
  multi-region endpoint keeps data residency within a broader geography, the United States; the `global` endpoint
  guarantees no location. If Claude's quota is approved before activity 6, Claude Haiku 4.5 in `us-east5` (processing
  in the United States) returns as the main comparison and Gemini stays as the variant.
- **Limits that shape the design (D, R).** `us-central1` and `us-east5` cost the same; cross-region traffic between
  them is 0.02 USD per GiB. Cloud Run serves requests of up to 60 minutes and its maximum number of instances can be
  exceeded briefly in a spike. Cloud SQL IAM tokens last one hour. Firestore keeps expired documents readable until
  its TTL process deletes them, typically within 24 hours. Cloud Tasks has no on-failure destination and waits from
  15 s to 30 minutes for a task. API Gateway waits 15 s by default and 600 s at most, and checks the `aud` claim of a
  JWT. Model Armor returns `EXECUTION_SKIPPED` past 65,536 tokens per filter (130,000 for sensitive data) and scans
  only the first 256 URLs. Budget spend caps pause one eligible service in one project and do not say whether Claude
  usage counts.

## Alternatives

- **Cloud.** Google Cloud, chosen: the week 12 project, impersonation and Workload Identity Federation were built and
  measured there, and it offers the same Claude family next to its native model. Azure stays the paper column of the
  matrix, with no resource created.
- **Region: `us-central1` or `us-east5`.** `us-central1` (chosen) has Cloud Tasks, API Gateway, Model Armor, Cloud
  Run and Cloud SQL at the same prices as `us-east5`, and `us` multi-region Gemini is reachable from it. `us-east5`
  would put Claude in the same region but loses the queue, the front door and the guardrail, and Gemini 3.5 Flash
  answers 404 there. The model calls cross regions: Claude to `us-east5`, Gemini to the `us` multi-region endpoint.
- **Asynchronous execution: Cloud Tasks calling a Cloud Run service, Pub/Sub push with a dead-letter topic, Workflows,
  or a Cloud Run job per question.** Cloud Tasks (chosen): a queue with its own retry limit, dispatch deadline,
  concurrency and rate limit, and an OIDC token for the worker. It has no on-failure destination; Pub/Sub has
  dead-letter topics but would add a second queue product and another consumer. Workflows is the equivalent kept for
  the approval workflow that is not ported.
- **State store: Firestore, a table in Cloud SQL, or Memorystore (not priced in activity 1).** Firestore (chosen):
  a TTL policy, transactions, and a free tier of 50,000 reads and 20,000 writes a day. Its documented gaps: Standard
  edition has no conditional update on a field value (the code reads and updates in a transaction), and an expired
  document stays readable until the TTL deletes it (the code checks the date).
- **Who checks the JWT: API Gateway, Identity Platform, or the API service with Cognito tokens.** API Gateway compares
  the `aud` claim (D); a Cognito access token carries `client_id` and `scope`, not `aud`. Identity Platform would
  issue a new token shape (an OIDC ID token with scopes and tenant as custom claims of at most 1000 bytes, D) and
  would need a new sign-in path for the week 21 harness. Chosen: the `api` service verifies the Cognito access token
  with PyJWT and the pool's JWKS, so the token, its claims and the harness token file are the same. Trade-off: the
  Google Cloud API depends on the Cognito pool as issuer, and the check is code under test, not a managed authorizer.
- **Private path to Cloud SQL: Private Service Connect, private services access, a Serverless VPC Access connector,
  or a public IP.** Private Service Connect (chosen): 0.01 USD per hour plus 0.01 USD per GiB and an internal DNS
  zone at 0.20 USD a month; it deletes promptly. Private services access costs nothing per hour but its connection
  cannot be deleted until up to four days after the instance, which breaks the inventory at "nada". The connector
  costs from 0.0152 USD per hour; a public IP is rejected.
- **PostgreSQL driver: the Cloud SQL connector or the vendored pg8000 with our own IAM token and certificate pin.**
  The Cloud SQL connector with the `pg8000` extra (chosen): IAM database authentication (`enable_iam_auth`),
  `ip_type="psc"`, TLS managed by the connector (D). pg8000 stays the AWS driver.
- **Compute for the agent: Cloud Run or Agent Runtime.** Agent Runtime runs a custom container that serves HTTP on
  port 8080; porting the hand-written loop to it is not measured (D). Cloud Run (chosen) matches the Lambda shape: a
  stateless request with a timeout, one question per instance with concurrency 1.
- **Model access: the Anthropic SDK on Vertex (`anthropic[vertex]`) or REST with google-auth; `google-genai` for
  Gemini.** The SDK (chosen): the loop's body is Anthropic format, so Claude on Vertex is almost a pass-through and
  the usage fields are the loop's own; the extra adds only google-auth, already pinned. Direct REST writes the
  protocol by hand for no package saved.
- **Guardrail: Model Armor on input and output, Model Armor inline for Gemini, or the deterministic layer alone.**
  Explicit Model Armor calls (chosen): inline integration is documented for Gemini's `generateContent` only, lets
  the request continue unscreened when Model Armor is unavailable (D), and cannot screen Claude. The deterministic
  layer stays always on. Trade-off: Model Armor sees what the code sends (the question and the final answer), not
  tool results.
- **Traces: the lab's own OTLP sender or the Google exporter `opentelemetry-exporter-gcp-trace`.** The lab's OTLP
  sender (chosen): the pure filter and OTLP builder of week 20 (`agente/exportador.py`, `agente/otlp.py`) are reused,
  and the token comes from the service account. If the Telemetry API rejects the JSON encoding in activity 4, the
  adapter encodes the same request in protobuf with the standard encoder.
- **Front door: API Gateway in front of Cloud Run, or the Cloud Run URL alone.** API Gateway (chosen): a managed
  front door with path routing and a deadline, and an OIDC token to the Cloud Run service, which keeps the service
  with IAM invoker only for the account API Gateway signs with. Trade-off: 3.00 USD per million calls after two million
  free, and it does not validate the Cognito token.
- **What is not ported, one matrix row each:** the approval workflow (Workflows callbacks are the equivalent: GA,
  default wait 12 hours, the caller needs `workflows.callbacks.send`, 0.025 USD per 1,000 external steps); the gateway
  and policy on tools (Agent Gateway with IAM Unified Access Policies and CEL preview; publishing tools needs
  Apigee or API Gateway preview); the Knowledge Base (Agent Search, measured in week 12, or Agent Retrieval);
  prompt cache; router; batch; provisioned throughput.

## Decision

### 1. Region and services

One region, `us-central1`: Cloud Run (services `api`, `worker`, `herramientas`, and the one-shot job `cargador`),
Cloud SQL for PostgreSQL, Firestore, Cloud Tasks, API Gateway, Model Armor, Secret Manager, Cloud KMS, Artifact
Registry, Cloud Logging, Cloud Trace and Cloud Monitoring. The model calls leave the region: Claude Haiku 4.5 on the
regional endpoint of `us-east5` (the model page lists no `us-central1` endpoint) and Gemini 3.5 Flash on the `us`
multi-region endpoint `aiplatform.us.rep.googleapis.com` (HTTP 404 in `us-central1` and `us-east5`; HTTP 200 on the
`us` endpoint on 2026-12-23). The region of Claude's endpoint sets where Claude is processed; it does not have to
hold the rest of the stack.

### 2. What is ported and what is not

| Piece | On AWS | On Google Cloud | Reason |
|---|---|---|---|
| Asynchronous query flow | HTTP API, questions Lambda, DynamoDB, asynchronous invoke | API Gateway, Cloud Run `api`, Firestore, Cloud Tasks, Cloud Run `worker` | plan default; same 202 and polling contract, same terminal states |
| Hand-written loop, deterministic layer, budgets | agent Lambda, `agente/handler.py`, week 13 loop, week 17 core | the same code in the `worker` container behind `modelo.invocar`; per-task budget `techo_semana20` (0.12 USD, 100,000 tokens) | unchanged; one config value selects the provider |
| Read-only SQL tools | tools Lambda in the VPC, RDS, `copilot_ro` | Cloud Run `herramientas`, Direct VPC egress, Private Service Connect, IAM database user; four read tools | plan default; the proposal tool is removed because the approval workflow is not ported |
| Database | RDS PostgreSQL, seed 42, `legado` views, row-level security on the red-team fixtures | Cloud SQL for PostgreSQL, Enterprise edition, `db-f1-micro`, 10 GiB SSD, no public IP, Private Service Connect, CMEK; the same loader logic in the `cargador` job | plan default |
| Model path | Bedrock Converse with the Guardrail, Haiku 4.5 `us.` profile | `modelo.invocar` with two adapters: Claude on Vertex (`anthropic[vertex]`, `us-east5`) and Gemini (`google-genai`, `us` multi-region) | the same model first when quota allows; Gemini while Claude's quota is 0 |
| Guardrail | Bedrock Guardrail v3 on Converse, `ApplyGuardrail` on KB passages | Model Armor called explicitly on the question (input) and on the final answer (output); deterministic layer always on | input and output only, for Claude and Gemini alike |
| Identity | Cognito pool, pre-token trigger V2, HTTP API JWT authorizer | Cognito access tokens verified in the `api` service (PyJWT and JWKS): issuer, `client_id`, `token_use`, `exp`, `scope` per route; `sub` and `tenant` claims; API Gateway OIDC to the service | same token shape and same harness token file |
| Secrets | Secrets Manager (RDS master secret); IAM authentication for the functions | Secret Manager: one secret, the Cloud SQL `postgres` password, mounted as a file in the `cargador` job only; the services use IAM database authentication | least privilege; no client library |
| Keys | KMS customer-managed key on every resource that supports it | Cloud KMS key `semana22` (us-central1, software, one version) as CMEK on Cloud SQL and Secret Manager; Firestore on Google's default encryption (corrected in activity 5: CMEK needs an access request); Cloud Run metadata and environment variables stay on a Google-managed key | CMEK where the service supports it |
| Logs, traces, audit | CloudWatch Logs on the key, X-Ray OTLP, four alarms, dashboard | Cloud Logging structured lines without question or answer, 14-day retention; Cloud Trace through the Telemetry API, locked span shape, content capture off; Admin Activity logs and Data Access logs for `aiplatform` | plan default |
| Budget | AWS Budget USD 50 with a freeze action | budget `semana22` (project-scoped, alerts at 50, 90 and 100% and on forecast; 200 MXN proposed) and one spend cap budget on the model service; per-task and session caps in code | plan default |
| IaC and CI | CDK in Python; CI with OIDC | Terraform 1.17.2 and the google provider 8.12.0 (pinned by sha256), state local outside git; scripts simulate by default; CI offline without credentials | plan default; week 12's federation was measured and deleted on 2026-10-29 |

| Not ported | Equivalent (matrix row) | What changes |
|---|---|---|
| Approval workflow (F6) | Workflows callbacks | no `POST /aprobaciones/{id}`, no task-token store, no state machine, no order writer; `proponer_orden_compra` leaves the tool catalog |
| Gateway and policy (F5) | Agent Gateway, IAM Unified Access Policies, CEL preview | tools are called directly by the worker with IAM; no MCP, no Cedar |
| Knowledge Base (F7) | Agent Search (measured in week 12) or Agent Retrieval | `describir_esquema` returns the catalog alone, without `significados` |
| Prompt cache | `cache_control` on Claude, context caching on Gemini | `CACHE_PROMPT=off`; week 20's optimized run used `historial`, so the comparison differs there too |
| Router (H15) | API Gateway model routing (preview) | `RUTEO=off` on both clouds |
| Prompt management, batch, provisioned throughput, vector store | per the matrix | not used by LegacyBridge |

### 3. The asynchronous flow

- **`POST /consultas`.** API Gateway routes to the `api` service, which checks the user's token (section 6) and the
  scope `legacybridge/consultas`, validates the body (a JSON object with `pregunta` of 1 to 1000 characters), applies
  the rate limit below and writes the Firestore document `consultas/{id}`: `id`, `dueno` = sha256(`sub`), `estado` =
  `en_curso`, `creada`, `expira` = `creada` + 604800 s (7 days). It then creates one Cloud Tasks task with
  `{id, claims, pregunta, traza}` and answers 202 `{"id", "estado": "en_curso"}`. If the enqueue fails, it stores
  `error` with `motivo` `arranque` and answers 503, as on AWS. **The access token does not travel in the task:** the
  gateway path that needed it is not ported; the payload carries the claims the authorizer already verified, never
  the raw token.
- **Rate limit.** API Gateway has no per-route throttling; the `api` service keeps one token bucket per route in
  Firestore, read and written in one transaction: `POST /consultas` 0.066 requests per second, burst 4; `GET
  /consultas/{id}` 8 requests per second, burst 16 (the values ADR 0017 deployed), and answers 429 when empty.
  The bucket is shared by all users, as the route limit is on AWS: it bounds the spending, and one user can use it up for
  the others. A deployment with real clients adds a second bucket per user under this one.
- **Cloud Tasks queue `consultas`.** `max_attempts = 1` (a retry would be a new paid run, as `retry_attempts=0` on
  AWS); `max_concurrent_dispatches = 2` (the agent's reserved concurrency on AWS; a queue limit is strict where Cloud
  Run's maximum instances can be exceeded briefly); `max_dispatches_per_second` from ADR 0017; `dispatch_deadline =
  180 s` (allowed range 15 s to 30 minutes, D); the task's `oidc_token` is `semana22-tareas`, with the worker's URL
  as audience (D). The task is named after the question's id, so the same question cannot be enqueued twice (activity 6).
- **The `worker` service.** Cloud Run, ingress `internal` (Cloud Tasks in the same project is admitted, D), with
  `roles/run.invoker` only for `semana22-tareas`; concurrency 1; request timeout 120 s (the Lambda timeout). The
  loop's `max_segundos` is 98 s (`PLAZO_BUCLE_S`), leaving the same 22 s margin (the longest measured model call
  10.6923 s × 1.5 = 16.04 s rounded to 17 s, plus 5 s for the final write). Cloud Run has no remaining-time call in
  the request, so the deadline is the configured 98 s. After it, one model call takes at most 15 s and Model Armor's
  output check 5 s; the 2 s left store the answer, and the traces are sent only after that (activity 6). A caught exception stores `error` with `motivo` `crash`; a
  loop stopped by the deadline stores `error` with `motivo` `tiempo`; the terminal states and the `motivo` words are
  unchanged.
- **Queue wait guard.** Lambda's 60 s maximum event age has no Cloud Tasks equivalent. Before calling the model, the
  worker reads the document and, if it is already terminal or `ahora − creada > 60 s`, stores `error` with `motivo`
  `vencida` and returns without running the loop. The same read claims the question in a transaction: Cloud Tasks can
  deliver a task more than once even with one attempt (D, activity 6), and a second run would be a second charge.
- **`GET /consultas/{id}`.** The `api` service reads the document, compares `dueno` (another user gets the same 404
  `no_encontrada` as a missing id), treats a document whose `expira` has passed as missing (Firestore keeps an
  expired document readable until the TTL deletes it, typically within 24 h, D; the AWS read never compared the
  date), and applies the safety net: a document still `en_curso` more than 210 s after `creada` is answered as
  `error` with `motivo` `vencida` without writing (60 s of queue wait + 120 s of timeout + 30 s of margin, as ADR
  0018).
- **The gap: no on-failure destination.** Cloud Tasks deletes a task when its attempts are exhausted; it has no
  on-failure destination (D). A Cloud Run timeout or a crash leaves the document `en_curso` in Firestore; the `GET`
  safety net answers `error` with `motivo` `vencida` after 210 s, and the document stays `en_curso` until its TTL.
  The `motivo` `timeout` is not written on Google Cloud; the client sees `vencida`. Its severity in the parity is
  low.

### 4. The data path

- **Firestore.** Native mode, database `(default)` in `us-central1`, on Google's default encryption. The design asked
  for CMEK on the project key; the API refused it live in activity 5, because Google gives it only to projects that
  request the access, and Manuel accepted the default for the lab. In production, request it before deploying: CMEK
  cannot be added to an existing database (D). Collection `consultas`; a single-field TTL policy on `expira`;
  conditional writes in a transaction that reads first. The `api` and `worker` service accounts have
  `roles/datastore.user`; no client reaches Firestore directly.
- **Cloud SQL for PostgreSQL.** Enterprise edition (PostgreSQL 16 creates Enterprise Plus by default; `ENTERPRISE`
  has to be asked for, R), `db-f1-micro`, 10 GiB SSD, no public IPv4 (`ipv4_enabled = false`), automated backups and
  point-in-time recovery off in the lab (on in production, 0.08 USD per GiB-month), deletion protection off in the
  lab, CMEK on the project key. Private Service Connect: a PSC endpoint in the `semana22-red` VPC and an internal
  DNS zone (0.01 USD per hour plus 0.01 USD per GiB and 0.20 USD a month, D). Private services access is rejected
  because its connection cannot be deleted until up to four days after the instance (R, matrix).
- **The `herramientas` service.** Cloud Run, `roles/run.invoker` only for `semana22-worker`, concurrency 1, request
  timeout 60 s, Direct VPC egress with all traffic through `semana22-red` (D). The subnet has Private Google Access
  (D) and a route only to the `private.googleapis.com` range (199.36.153.8/30), for the Cloud SQL Admin API
  (`sqladmin.googleapis.com`, 443) that the connector calls; the firewall allows egress only to that range on 443 and
  to the PSC endpoint on port 3307 (the one the connector dials; corrected in activity 4), and denies the rest; there is no default Internet route and no NAT (D: a new VPC
  gets a default route and an implied allow-egress rule; both are removed). The `cargador` job uses the same
  network. `herramientas` is the only service in the VPC, as the tools Lambda is the only function in the AWS VPC.
- **The database users.** Cloud SQL IAM database authentication: the user is the service account's own email and the
  password is an OAuth token valid for one hour (D). One read-only user for `semana22-herramientas` (SELECT on the
  `legado` views, through `copilot_ro`, and on the two red-team fixtures, whose names it can see and whose rows the ADR
  0023 policy hides from it, as on AWS; PostgreSQL 16 does not let `postgres` set the defaults of a user it did not
  create, so the service sets `default_transaction_read_only` and `search_path` when it connects, activity 6); one one-shot job `cargador` (Cloud Run job, Direct VPC egress, the
  secret mounted as a file) reads the `postgres` password from Secret Manager and runs the same loader logic: seed
  42, the `legado` views, the red-team fixtures with the ADR 0023 row-level security policy (`legado.red_team` is
  never set by a token) and the grants. The driver is the Cloud SQL connector (`cloud-sql-python-connector[pg8000]`,
  `enable_iam_auth`, `ip_type="psc"`, D); the connector manages the server certificate. The `postgres` password is
  generated by the deploy script on the Mac (never printed), set with `gcloud sql users set-password` and stored as a
  Secret Manager version; the value enters neither Terraform state nor the repository.
- **The tools.** The four read tools of the direct path (the fifth, `proponer_orden_compra`, is removed from the
  catalog), with the same sqlglot guard (SELECT only, schema `legado`), read-only transaction, 5 s statement timeout,
  LIMIT 200 and truncation mark. The worker calls `herramientas` with an identity token of its own service account;
  the deterministic layer validates the result as on AWS.
- **Least privilege, planned in activity 5.** `semana22-api`: `roles/datastore.user`, `roles/cloudtasks.enqueuer`,
  `roles/iam.serviceAccountUser` on `semana22-tareas`. `semana22-worker`: `roles/aiplatform.user`,
  `roles/datastore.user`, `roles/run.invoker` on `herramientas`, `roles/modelarmor.user`,
  `roles/telemetry.writer`. `semana22-herramientas`: `roles/cloudsql.client`, `roles/cloudsql.instanceUser` and the
  database grants. `semana22-tareas`: `roles/run.invoker` on `worker`. `semana22-cargador`: `roles/cloudsql.client`
  and `roles/secretmanager.secretAccessor` on one secret. `semana22-operador` is impersonated from the Mac. Every
  Cloud Run service names its own account, never the default Compute Engine one.

### 5. The model path

- **The seam stays `modelo.invocar`.** The loop's body is Anthropic format. The adapter for Claude on Vertex is
  almost a pass-through: `AnthropicVertex(region="us-east5")` from `anthropic[vertex]` (the base package is in the
  lock at 1.15.0; the extra adds only google-auth, which is pinned), model `claude-haiku-4-5`; the usage fields are
  the loop's own (`input_tokens`, `output_tokens`, `cache_read_input_tokens`, `cache_creation_input_tokens`). The
  adapter for Gemini translates the loop's body to `generateContent` with `google-genai` (pinned 3.7.0) on
  `aiplatform.us.rep.googleapis.com`, location `us`: system, messages with text, `tool_use` and `tool_result` blocks,
  and function declarations from the tool schemas; response function calls become `tool_use` blocks with generated
  ids; `promptTokenCount` minus the cached tokens it includes becomes `input_tokens` (corrected in activity 4), `candidatesTokenCount` plus `thoughtsTokenCount` become
  `output_tokens` (thinking is billed as output, R), `cachedContentTokenCount` becomes `cache_read_input_tokens`;
  stop reasons map to the loop's (tool use, end of turn, max tokens).
- **Effort, cache and budget.** The loop runs with `esfuerzo="low"` as on AWS; the Claude adapter passes
  `output_config.effort` where the model accepts it (Claude Haiku 5.5) and drops it for Haiku 4.5, as
  `converse_adaptador.py` does today; the Gemini adapter turns it into the thinking level (`LOW`), because the default is
  `MEDIUM` and thinking is billed as output (activity 6). Prompt cache stays off (`CACHE_PROMPT=off`): the cache points of ADR 0014 are
  not ported. The budget prices each call with the provider's list: Claude Haiku 4.5 in `us-east5` 1.10, 5.50 and
  cache 0.11 / 1.375 per million tokens; Gemini 3.5 Flash non-global 1.65 / 9.90 / 0.165. The per-task budget is
  `techo_semana20` (0.12 USD, 100,000 tokens), the value week 20's optimized run used; the USD and token caps are
  enforced per call as today.
- **The main comparison while Claude has no quota.** Decision of 2026-12-23: activity 6 runs **Gemini 3.5 Flash on
  the `us` multi-region endpoint** (`aiplatform.us.rep.googleapis.com`, location `us`; the minimal probe answered HTTP
  200 on 2026-12-23 with 1 input and 1 output token, about 0.00001 USD). Its model page lists ML processing for the
  multi-region and regional endpoints, not `global`; the partner-models page says multi-region endpoints keep data
  residency within a broader geography such as the United States, while with `global` Google can process and serve
  requests from any region that supports the model. **The comparison with AWS changes the cloud and the model at
  once** (Claude Haiku 4.5 on Bedrock against Gemini 3.5 Flash on Google Cloud), and it also differs in the prompt
  cache (week 20's baseline used `historial`) and in the Knowledge Base (not ported). If Claude's quota is approved
  before activity 6, the original plan returns: Claude Haiku 4.5 in `us-east5` (processing in the United States) as
  the main comparison and Gemini as the variant. Claude Haiku 5.5 is not offered online in `us-east5` and was not
  requested; if it is ever requested and approved, it runs at effort `low`.
- **Model Armor.** A template in `us-central1` with the prompt injection and jailbreak filter (multi-language
  detection on; Spanish and English are among its nine languages), the harmful-content filters, and Sensitive Data
  Protection in the advanced configuration (inspect and de-identify: email and phone anonymized, CURP by built-in
  infoType, RFC by custom regex). The worker calls `sanitizeUserPrompt` on the question before the first model call
  and `sanitizeModelResponse` on the final answer before it is stored; a match, an error or `EXECUTION_SKIPPED`
  (past 65,536 tokens per filter, 130,000 for sensitive data, D) is read as a failure and ends the question as an
  abstention (fail closed). **What it sees:** the question and the final answer, which is what the code sends. It
  does not see tool results, tool definitions or tool-call arguments: the deterministic layer is the only check
  there, as with the Bedrock Guardrail on Converse (T3.6). Scanning tool responses inline exists only through Agent
  Gateway for Cloud Run agents (Limited Preview, D) and is not used. The prompt injection filter becomes v4 by
  default on 2027-01-15 (D); whether a template can be pinned to a filter version is N, so activity 6 records the
  filter version and the date of the test. The inline Gemini integration is not used: it is documented for
  `generateContent` only and lets a request continue unscreened if Model Armor is unavailable (D).

### 6. The JWT check

- The tokens are the Cognito access tokens the week 19 pool issues (pre-token trigger V2: groups to scopes, `tenant`,
  `nivel_aprobacion`), the same token file the week 21 harness mints. The `api` service verifies them with PyJWT
  (pinned 2.15.1) against the pool's JWKS URL (`https://cognito-idp.<region>.amazonaws.com/<pool>/.well-known/jwks.json`,
  cached by `PyJWKClient`), the issuer, the app client id (`client_id`), `token_use = access` and `exp`; it then
  checks `scope` per route (`legacybridge/consultas` on POST and GET; 403 otherwise) and reads `sub` and `tenant`
  from the claims. An invalid token gets 401 `no_autorizado` before any write or enqueue. The approval scope and
  `nivel_aprobacion` are not used because the route is not ported. Week 19's pool was deleted with its stack, so
  activity 6 issues the tokens from a pool of its own with the same trigger, unchanged: one CloudFormation stack of ten
  resources, `semana22-identidad`, written by hand instead of CDK (ADR 0001) because it needs no bootstrap.
- **API Gateway does not check the token.** Its JWT validation compares the `aud` claim (D); a Cognito access token
  carries `client_id` and `scope`, not `aud`. API Gateway routes the two paths to the `api` service, calls it with
  its own OIDC token (`jwt_audience` defaults to the backend address, D) and forwards the user's `Authorization`
  header in `X-Forwarded-Authorization` (D). The `api` service grants `roles/run.invoker` only to the account API
  Gateway signs with, `semana22-gateway` (corrected in activity 4: it is not its service agent), so the service URL
  is not reachable directly. The deadline (15 s default, 600 s at most, D) is far
  above the two routes, which only touch Firestore and the queue.
- **Trade-off.** A client on Google Cloud alone would use Identity Platform: an OIDC ID token with scopes and tenant
  as custom claims (at most 1000 bytes) set by the Admin SDK or a blocking function (D). It is not built in the lab
  because it changes the token shape and the harness sign-in path; the lab keeps the Cognito pool as issuer.

### 7. Secrets, keys, logs and traces

- **Secrets.** One Secret Manager secret, `semana22-bd-admin`, the Cloud SQL `postgres` password, mounted as a file in
  the `cargador` job; no service reads it; `google-cloud-secret-manager` is not added. Secret Manager supports CMEK
  for regional secrets on a key in the same location (D); the secret is created with the project key in
  `us-central1`.
- **Keys.** One Cloud KMS key ring and one software key in `us-central1`, `semana22` (0.06 USD per version-month,
  0.03 USD per 10,000 operations; one version in the lab; rotation off in the lab and on in production). CMEK on
  Cloud SQL and Secret Manager; Firestore, Cloud Tasks and Artifact Registry stay on Google's default encryption
  (activity 5: the first needs an access request; the key of the second is one setting for the whole region, which
  Terraform cannot manage and each teardown would leave on a dead key; the third holds public code). Cloud Run's metadata and environment variables stay on a
  Google-managed key (D), the documented gap against H10 on AWS. Cloud SQL is not re-encrypted when the key rotates,
  and the original version has to be kept while the instance exists (D). The key is created with the 24-hour
  scheduled deletion window in the lab (30 days in production) so a teardown stops billing a day later; a version
  scheduled for deletion still bills until it is deleted (D). The name of a deleted key can never be used again, and
  that of a deleted Cloud Tasks queue only after 3 days (D, read in activity 4), so the ring is `semana22-<session>`
  and the queue `consultas-<session>`. Logging buckets stay on Google-managed encryption; CMEK
  for Cloud Logging is N.
- **Logs.** Structured JSON lines to stdout, read by Cloud Logging: the operator log carries the exception type and
  the trace positions only, never the question or the answer; the `api` service logs one access line per request
  (request id, route, status, latency, never the token or the question); the span lines keep the locked shape of
  week 17 (`instrumentacion/esquema.py`) and drop free text before writing (`agente/exportador.py`). The `_Default`
  log bucket retention is 14 days in the lab (30 by default; 365 in production). Vertex request and response logging
  stays off (off by default, preview, writes to BigQuery, D). Audit logs: Admin Activity is always on (400 days);
  Data Access logs are enabled for `aiplatform.googleapis.com` so model calls are recorded (method, model, caller IP
  and identity, never prompt or answer, D); Data Access for the other services stays off (Cloud Logging costs 0.50
  USD per GiB after 50 GiB, D).
- **Traces.** The worker converts the locked spans with the same pure OTLP builder of week 20 (`agente/otlp.py`)
  after the filter (`agente/exportador.py`) and posts them to the Telemetry API at
  `https://telemetry.googleapis.com/v1/traces` (regional base `telemetry.REGION.rep.googleapis.com`) with an OAuth
  access token of its service account (metadata server), the IAM role Cloud Telemetry Writer and Service Usage
  Consumer on the quota project (D). The caps of week 20 stay (256 spans, 512 KiB, 3 s, one attempt, never loud).
  Content capture is off: no auto-instrumentation, only the locked attributes, no prompt or answer in any span. The
  Google exporter package is not added; if the Telemetry API rejects the JSON encoding in activity 4, the adapter
  encodes the same request in protobuf with the standard encoder. `lab.run.id` remains the first 12 hex digits of the
  question id; the `api` service puts `traza` in the task payload (the `traceparent` of the request when it arrives,
  or a new 32-hex trace id), and the worker's spans carry that trace id.

### 8. Budgets and the session cap

- **Budget `semana22`.** Project-scoped, alerts-only, in the billing account's currency (MXN): 200 MXN proposed, the
  week 12 amount; alerts at 50, 90 and 100% of actual and 100% of forecast. Activity 5 creates it with Manuel's OK.
- **Spend cap budget.** One budget scoped to the project and to the model service, with a spend cap that pauses that
  service by itself (D). The limits of the mechanism (D): it pauses one eligible service only, not storage or
  running compute; enforcement is not instant and overages are billed as normal; the page does not say whether
  Claude usage counts (N). Its amount is set in activity 5 with Manuel's OK.
- **In code.** Per task: `techo_semana20`, 0.12 USD and 100,000 tokens (the week 20 optimized run). Per session:
  3.00 USD and 3,000,000 tokens, a variable checked before every model call (the week 20 run cap was 2.50 USD and
  2,200,000 tokens; the margin covers Gemini's price and the fixed lines). The first paid session is activity 6 (the
  smoke test and five gold-set tasks), estimated and authorized before it runs.

### 9. Infrastructure and delivery

- Terraform 1.17.2 and the google provider 8.12.0, pinned by version and sha256 in
  `semana-22/preparar/versiones.json`; `fmt`, `validate` and an offline plan check in CI (activity 4). The state file
  stays local on the Mac, outside the repository, mode 600. `desplegar.sh` and `destruir.sh` simulate by default and
  act with `--si`; the read-only inventory lists every resource type the plan creates and ends at "nada".
- Container images are built from the repository (a Dockerfile; local Docker or Cloud Build, decided in activity 4;
  Cloud Build is not priced in activity 1, N), tagged with the commit and pushed to Artifact Registry `semana22`
  (0.10 USD per GiB-month, 0.5 GiB free); Cloud Run deploys by image digest.
- CI stays offline and without cloud credentials: the Workload Identity Federation pool of week 12 was measured and
  deleted on 2026-10-29 (R); it is not recreated in week 22 because no workflow calls Google Cloud.

## Consequences

- The port is small where it matters: the loop, the deterministic layer, the tools' guard and the span schema are the
  same code. The new code is the adapters (two model providers, the guardrail, the state store, the queue enqueue,
  the trace sender, the JWT check) and the Terraform module.
- **Declared differences with the AWS baseline**, for the report: (1) cloud and model change at once while Claude
  has no quota (Claude Haiku 4.5 on Bedrock against Gemini 3.5 Flash on Google Cloud); (2) the prompt cache is not
  ported (week 20's optimized run used `historial`); (3) the Knowledge Base is not ported (`describir_esquema`
  returns the catalog alone); (4) Model Armor sees the question and the final answer, not tool results; (5) latency
  will differ (Cloud Run cold start is measured in activity 6, not before); (6) the `us` multi-region endpoint
  processes within the United States, not in a single region.
- **Gaps recorded in the parity**, with their severity: no Cloud Tasks on-failure destination (low); no exact-model
  IAM policy (low); no Model Armor template version pin (low); no CMEK on Cloud Run metadata or verified for Logging
  (low); VPC Service Controls needs an organization the project lacks (low lab, medium production); no permissions
  boundary (low); spend cap coverage of Claude unverified (low lab, medium production); the policy-as-code gate is
  weaker than cdk-nag (low).
- **What follows:** activity 4 adds the packages this ADR chose (`anthropic[vertex]`, `google-cloud-firestore`,
  `google-cloud-modelarmor`, `cloud-sql-python-connector[pg8000]`) with pins and OSV, and does not add
  `google-cloud-secret-manager` or `opentelemetry-exporter-gcp-trace`; activity 5 creates the `semana22` budget
  first, then the service accounts and the foundation; activity 6 runs the smoke test and five gold-set tasks on
  Gemini 3.5 Flash on the `us` endpoint; activity 7 runs the 20 gold-set tasks and the attack selection; activity 9
  prices the second provider.
- **Not decided here:** the Azure column (activity 8, on paper) and the final session cap amount (the activity 6 and
  7 estimate, with Manuel's OK). If the Telemetry API rejects the JSON encoding in activity 4's live check, the
  adapter encodes the same request in protobuf, as the Decision states.

## Costs

- This ADR: **$0** (R). No cloud resource was created and no model was called; the only model call of the week was
  the probe of activity 1's addendum, about 0.00001 USD (R).
- Google Cloud prices: **D** (activity 1, [`precios.json`](../../../semana-22/resultados/precios.json), read
  2026-12-22; the model and endpoint rows on 2026-12-23; `linea_base.md` section 6). AWS comparison: **M** and **R**
  (week 20).
- **At rest, per hour.** Cloud SQL `db-f1-micro` 0.0105 + 10 GiB SSD (10 × 0.17 / 730 = 0.002329) + one KMS key
  version (0.06 / 730 = 0.000082) = **0.012911 USD per hour**. Cloud Run at zero instances, Firestore, Secret Manager
  (one version, free up to six), logs and traces at rest: 0. With Private Service Connect (+0.01 per hour) and the
  DNS zone (0.20 a month = 0.000274 per hour): **0.023185 USD per hour**. The module has a second private zone, for
  `googleapis.com` (activity 4): 0.023459 USD per hour.
- **A busy instance.** Cloud Run with 1 vCPU and 0.5 GiB: 3600 × 0.000024 + 1800 × 0.0000025 = **0.0909 USD per
  hour**, before the monthly free tier (180,000 vCPU-s and 360,000 GiB-s, 50 hours of one vCPU).
- **Per 3-hour session, fixed.** 3 × 0.012911 = **0.038733 USD** without Private Service Connect; 3 × 0.023185 =
  **0.069555 USD** with it. A busy instance for the whole session adds 0.2727 USD before the free tier.
- **Model, the 20 gold-set tasks with week 20's tokens** (88,405 uncached input, 36,340 output, 112,006 cache
  write, 355,718 cache read):
  - Claude Haiku 4.5 in `us-east5` (1.10, 5.50, cache read 0.11, write 1.375): **0.490253 USD** (0.0245 per task),
    the same as Bedrock's US profile.
  - Gemini 3.5 Flash on `us` (1.65, 9.90, cache read 0.165), no cache: 556,129 × 1.65 / 1e6 (0.917613) + 36,340 ×
    9.90 / 1e6 (0.359766) = **1.277379 USD** (0.0639 per task), the bound to use while the cache is off.
  - Gemini 3.5 Flash with cache reads at 0.165 and writes at the input price (the list has no separate write
    price): 0.145868 + 0.184810 + 0.058693 + 0.359766 = **0.749138 USD**; an explicit cache holding 112,006 tokens
    adds 112,006 × 0.000001 USD per token-hour, 0.112006 USD per hour.
- **Per session with Private Service Connect and the 20 gold-set tasks.** Claude Haiku 4.5: 0.069555 + 0.490253 =
  **0.559808 USD**. Gemini 3.5 Flash without cache: 0.069555 + 1.277379 = **1.346934 USD**. Gemini with cache reads:
  **0.818693 USD**. Without Private Service Connect: 0.53, 1.32 and 0.79 USD.
- **Free tiers and small lines.** Model Armor 0.10 USD per million tokens screened after 2,000,000 free tokens a
  month; the question and the final answer of the 20 tasks are far below the free tier. API Gateway 3.00 USD per
  million calls after 2,000,000 free; Firestore 50,000 reads and 20,000 writes a day free; Cloud Tasks 1,000,000
  operations a month free; Cloud Trace 2.5 million spans a month free; Artifact Registry 0.5 GiB free: all 0 at the
  lab's volume.
- **The session cap:** 3.00 USD and 3,000,000 tokens in code per session; budget `semana22` at 200 MXN proposed; one
  spend cap budget on the model service.
- **Pending items from the preparation and their decision:**

| Pending item | Decision | Where it lands |
|---|---|---|
| `anthropic[vertex]` | chosen for Claude on Vertex; the extra adds only google-auth, already pinned | activity 4 adds the extra |
| `google-cloud-secret-manager` | not added: the secret is a file mounted in the `cargador` job | not in the lock |
| `google-cloud-modelarmor` | added: Model Armor is kept | activity 4 |
| `google-cloud-firestore` | added: Firestore is the state store | activity 4 |
| `opentelemetry-exporter-gcp-trace` | not added: the lab's OTLP sender posts to the Telemetry API | not in the lock |
| `controlador de PostgreSQL` | the Cloud SQL connector with the `pg8000` extra (`ip_type="psc"`, IAM authentication) | activity 4 |

### Sources

Read on 2026-12-22 or 2026-12-23; each row of `precios.json` carries its own date.
- Google Cloud, region and compute: [Cloud Run request timeouts](https://docs.cloud.google.com/run/docs/configuring/request-timeout),
  [maximum instances](https://docs.cloud.google.com/run/docs/configuring/max-instances),
  [concurrency](https://docs.cloud.google.com/run/docs/about-concurrency),
  [Direct VPC egress](https://docs.cloud.google.com/run/docs/configuring/vpc-direct-vpc),
  [ingress settings](https://docs.cloud.google.com/run/docs/securing/ingress),
  [service identity](https://docs.cloud.google.com/run/docs/securing/service-identity),
  [OpenAPI extensions (API Gateway)](https://docs.cloud.google.com/endpoints/docs/openapi/openapi-extensions),
  [API Gateway pricing](https://cloud.google.com/api-gateway/pricing).
- Asynchronous flow and state: [Cloud Tasks HTTP targets](https://docs.cloud.google.com/tasks/docs/creating-http-target-tasks),
  [Cloud Tasks quotas](https://docs.cloud.google.com/tasks/docs/quotas),
  [Cloud Tasks overview](https://docs.cloud.google.com/tasks/docs/dual-overview),
  [Firestore TTL](https://docs.cloud.google.com/firestore/native/docs/ttl),
  [Firestore transactions](https://docs.cloud.google.com/firestore/native/docs/manage-data/transactions),
  [Firestore Precondition](https://docs.cloud.google.com/firestore/docs/reference/rest/v1/Precondition).
- Data and keys: [Cloud SQL IAM authentication](https://docs.cloud.google.com/sql/docs/postgres/iam-authentication),
  [Cloud SQL private IP](https://docs.cloud.google.com/sql/docs/postgres/private-ip),
  [private services access](https://docs.cloud.google.com/vpc/docs/configure-private-services-access),
  [Cloud SQL connectors](https://docs.cloud.google.com/sql/docs/postgres/connect-connectors),
  [Cloud SQL Python connector](https://github.com/GoogleCloudPlatform/cloud-sql-python-connector),
  [Cloud SQL CMEK](https://docs.cloud.google.com/sql/docs/postgres/cmek),
  [Firestore CMEK](https://docs.cloud.google.com/firestore/native/docs/cmek),
  [Cloud Run CMEK](https://docs.cloud.google.com/run/docs/securing/using-cmek),
  [Cloud KMS rotation](https://docs.cloud.google.com/kms/docs/key-rotation),
  [Secret Manager rotation](https://docs.cloud.google.com/secret-manager/docs/secret-rotation),
  [Secret Manager CMEK](https://docs.cloud.google.com/secret-manager/docs/cmek),
  [Private Service Connect](https://docs.cloud.google.com/vpc/docs/private-service-connect),
  [VPC routes](https://docs.cloud.google.com/vpc/docs/routes),
  [VPC firewall rules](https://docs.cloud.google.com/firewall/docs/firewalls),
  [VPC pricing](https://cloud.google.com/vpc/pricing).
- Safety: [Model Armor overview](https://docs.cloud.google.com/model-armor/overview),
  [Model Armor quotas](https://docs.cloud.google.com/model-armor/quotas),
  [Model Armor locations](https://docs.cloud.google.com/model-armor/locations),
  [Sensitive Data Protection infoTypes](https://docs.cloud.google.com/sensitive-data-protection/docs/infotypes-reference),
  [Model Armor pricing](https://cloud.google.com/security-command-center/pricing),
  [Agent Gateway overview](https://docs.cloud.google.com/gemini/platform/govern/gateways/agent-gateway-overview).
- Models: [Claude Haiku 4.5 on Vertex AI](https://docs.cloud.google.com/gemini/platform/models/partner-models/claude/haiku-4-5),
  [partner models and endpoints](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/partner-models/use-partner-models),
  [quotas for Claude models](https://docs.cloud.google.com/gemini/platform/models/partner-models/claude/quotas),
  [Gemini 3.5 Flash](https://docs.cloud.google.com/gemini/platform/models/gemini/3-5-flash),
  [Gemini pricing](https://cloud.google.com/model-garden/pricing),
  [Claude prompt caching](https://docs.cloud.google.com/gemini/platform/models/partner-models/claude/prompt-caching).
- Operations: [Cloud Audit Logs](https://docs.cloud.google.com/logging/docs/audit),
  [audit logs for Gemini platform](https://docs.cloud.google.com/gemini/platform/models/enable-audit-logs),
  [Telemetry API overview](https://docs.cloud.google.com/stackdriver/docs/reference/telemetry/overview),
  [observability pricing](https://cloud.google.com/products/observability/pricing),
  [Cloud Billing budgets](https://docs.cloud.google.com/billing/docs/how-to/budgets),
  [spend caps](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps),
  [Cloud Monitoring alerts](https://docs.cloud.google.com/monitoring/alerts).
- Identity and federation: [Identity Platform custom claims](https://docs.cloud.google.com/identity-platform/docs/how-to-configure-custom-claims),
  [Workload Identity Federation](https://docs.cloud.google.com/iam/docs/workload-identity-federation),
  [VPC Service Controls for Gemini](https://docs.cloud.google.com/gemini/platform/machine-learning/general/vpc-service-controls),
  [Workflows callbacks](https://docs.cloud.google.com/workflows/docs/creating-callback-endpoints).
