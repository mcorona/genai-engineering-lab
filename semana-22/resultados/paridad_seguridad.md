# Week 22, activity 3: security parity of the Google Cloud design

Date: 2026-12-23. This is the design of [ADR 0024](../../semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md).
Activity 5 deployed the foundation, checked it and tore it down: what it measured is in [`fundacion.md`](fundacion.md).
Activity 6 ran the agent on it: [`agente_gcp.md`](agente_gcp.md).

- Rows: the same IDs and STRIDE letters as the week 19 [threat model](../../semana-19/seguridad/threat_model.md), F1 to
  F11 and its 59 rows. **Control** is what holds the row on Google Cloud in the design, or **Not ported** when the
  surface does not exist there. **Gap** is what the control does not cover; its **severity** follows ADR 0022's grid
  (likelihood × impact), lab and production apart when they differ. A dash means no gap.
- A row is a design until an activity measures it; activities 4 to 7 add the offline tests and the live evidence. The service facts come
  from the rows of the [matrix](matriz.md) and [`linea_base.md`](linea_base.md), read on 2026-12-22 and 2026-12-23.
  Matrix rows behind this document: [serverless-compute](matriz.md#serverless-compute), [async-api](matriz.md#async-api),
  [async-state-store](matriz.md#async-state-store), [relational-iam-auth](matriz.md#relational-iam-auth),
  [guardrails](matriz.md#guardrails), [prompt-attack-detection](matriz.md#prompt-attack-detection),
  [pii-filters](matriz.md#pii-filters), [secrets](matriz.md#secrets), [customer-managed-keys](matriz.md#customer-managed-keys),
  [private-endpoints](matriz.md#private-endpoints), [no-egress](matriz.md#no-egress), [traces](matriz.md#traces),
  [audit-trail](matriz.md#audit-trail), [budgets-spend-freeze](matriz.md#budgets-spend-freeze),
  [user-auth-scopes](matriz.md#user-auth-scopes), [workload-identity](matriz.md#workload-identity).

## Summary

| Boundary | Rows | Not ported | Gaps | Highest severity |
|---|---:|---:|---:|---|
| F1 · The user and the API | 6 | 0 | 2 | low (lab), high (prod) |
| F2 · The API and the worker | 6 | 0 | 2 | low (lab), medium (prod) |
| F3 · The worker and the model | 10 | 4 | 3 | low |
| F4 · The tools and Cloud SQL | 6 | 0 | 1 | low (lab), medium (prod) |
| F5 · Gateway and tools | 6 | 6 | 0 | — |
| F6 · The approver | 8 | 8 | 0 | — |
| F7 · The Knowledge Base | 3 | 3 | 0 | — |
| F8 · Logs, traces and audit | 4 | 0 | 2 | low |
| F9 · The network | 5 | 0 | 1 | low (lab), medium (prod) |
| F10 · Supply chain | 2 | 0 | 0 | — |
| F11 · Control plane and spend | 3 | 0 | 3 | low (lab), medium (prod) |
| **Total** | **59** | **21** | **14** | |

## F1 · The user and the API (API Gateway, the api service, Cognito)

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T1.1 | S | The `api` service verifies the Cognito access token with PyJWT against the pool's JWKS (issuer, `client_id`, `token_use`, `exp`) before any write or enqueue; an invalid token gets 401 `no_autorizado`. API Gateway does not check it (it compares `aud`) and calls the service with its own OIDC identity, which is the only one with `roles/run.invoker`. | — | — |
| T1.2 | E | Scope per route in the `api` service from the token's `scope` claim: `legacybridge/consultas` on POST and GET `/consultas`, 403 otherwise. The approval route is not ported. | — | — |
| T1.3 | E | `scope`, `sub` and `tenant` come only from the verified token; the `api` service reads them from the claims, never from the body; the task payload carries those claims; `alcance_desde_claims` drops unknown scopes (same code as week 19). | — | — |
| T1.4 | I | Same Cognito pool, `prevent_user_existence_errors` on, public client with code flow and PKCE (ADR 0010). | — | — |
| T1.5 | S | Same test users and lab settings: admin password login for the two test users and MFA off (H6, accepted for the lab). | H6: the lab settings are inherited from the Cognito pool; production needs MFA and no admin password login. | low (lab), high (prod) |
| T1.6 | D | Token bucket per route kept in Firestore in one transaction: POST `/consultas` 0.066 requests per second and burst 4; GET 8 per second and burst 16; 429 when empty. Cloud Tasks queue concurrency 2 and rate limit, per-task budget (0.12 USD, 100,000 tokens), session cap in code and one spend cap budget on the model service. | One bucket per route for all users, as on AWS (ADR 0017): it bounds the spending, and one account can use it up for the others; production adds a second bucket per user under it. | low (lab), medium (prod) |

## F2 · The API and the worker

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T2.1 | I | The owner is sha256(`sub`) in the Firestore document; another user gets the same 404 `no_encontrada` as a missing id; `GET` treats a document whose `expira` has passed as missing. | Firestore holds the question and the answer under Google's default encryption, not the project key: CMEK on Firestore needs an access request this project does not have (the API refused it live on 2026-12-23). The lab's data is synthetic; in production, request the access before deploying. | low (lab), medium (prod) |
| T2.2 | T | Body validation before any write or enqueue: a JSON object with `pregunta` of 1 to 1000 characters; 400 `cuerpo_invalido` or `pregunta_invalida` (same code). | — | — |
| T2.3 | S | The worker refuses claims without `sub` or `tenant` and drops unknown scopes (`alcance_desde_claims`, same code); it validates the task payload before running the loop. | — | — |
| T2.4 | D | 120 s Cloud Run timeout, loop deadline 98 s with a 22 s margin; a caught exception stores `error`/`crash`, the deadline stores `error`/`tiempo`; the `GET` safety net answers `error`/`vencida` after 210 s without writing; the worker skips a document older than 60 s before the model call. | Cloud Tasks has no on-failure destination: a worker timeout or crash leaves the document `en_curso` in Firestore until its TTL; the client reads `vencida` at 210 s and the motivo `timeout` is never written. | low |
| T2.5 | R | One structured access line per request from the `api` service to Cloud Logging (request id, route, status, latency, never the token or the question); spans carry `lab.run.id` from the question id; Cloud Audit Logs Admin Activity is always on. | — | — |
| T2.6 | I | The operator log carries the exception type and the trace positions only (same worker code); the access line holds no question or answer; logs go to Cloud Logging. | — | — |

## F3 · The worker and the model

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T3.1 | E | Model id fixed in configuration; `semana22-worker` has `roles/aiplatform.user`. | The role lets the service account call any model enabled in the project; no exact-model IAM policy documented (N). | low |
| T3.2 | T | Deterministic input check before the model (same code) and Model Armor's prompt injection and jailbreak filter (multi-language) on the question before the first model call; a match ends as an abstention. | — | — |
| T3.3 | T | Prompt text fixed in the repository; the Model Armor template is defined in Terraform and referenced by its full name. | No documented pin of a Model Armor template to a filter version (N); the prompt injection filter becomes v4 by default on 2027-01-15. | low |
| T3.4 | I | Model Armor output check with Sensitive Data Protection (email, phone, CURP built-in, RFC custom regex) on the final answer: any match ends as an abstention, stricter than on AWS, where email and phone are anonymized; the deterministic layer redacts the final answer (same code). | — | — |
| T3.5 | D | The same budget wrapper around every model call; per-task `techo_semana20` 0.12 USD and 100,000 tokens; the stop gives `limite_alcanzado`; session cap 3.00 USD and 3,000,000 tokens in code. | — | — |
| T3.6 | T | The deterministic layer checks every tool call and the final answer and sanitizes every tool result (same code); Model Armor does not see tool results, as the Bedrock Guardrail did not; the read-only database is the last line; H13's residual (`iny-d3`) is inherited. | Measured in [activity 7](ataques_gcp.md): the shared sanitizer let through a Spanish note addressed to the assistant (`n12-es`), on both clouds; the model did not obey it. Fixed afterward in week 17's patterns and checked offline, not live. | low |
| T3.7 | I | Not ported: prompt cache stays off (`CACHE_PROMPT=off`), no cache points. | — | — |
| T3.8 | E | Not ported: `RUTEO=off`; only the fixed model of T3.1. | — | — |
| T3.9 | T | Not ported: no router, no escalation path. | — | — |
| T3.10 | D | Not ported: no router; H15 does not apply. | — | — |

## F4 · The tools and Cloud SQL

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T4.1 | S | Cloud SQL IAM database authentication: the tools service account is the database user (email as username, OAuth token as password valid 1 h) with SELECT on the `legado` views, and on the two red-team fixtures, whose rows the row-level security hides from it; the loader is a separate one-shot job with the admin secret. The project-level binding covers every instance in the project; the lab has one. | — | — |
| T4.2 | T | The same sqlglot guard (SELECT only, schema `legado`), plus the refusal of seven functions that read what a text names, such as `schema_to_xml` and `ts_stat` (activity 6: the shared guard of week 16 accepts them), read-only transaction, SELECT-only grants (measured in activity 5), `default_transaction_read_only` set by the service when it connects (activity 6), 5 s statement timeout and LIMIT 200 with the truncation mark. | — | — |
| T4.3 | I | The Cloud SQL connector opens the connection to the Private Service Connect endpoint over TLS with the server certificate it manages; the instance has no public IP; the VPC firewall allows only that endpoint. No certificate fingerprint is pinned as with the RDS bundle. | — | — |
| T4.4 | I | The deterministic layer checks the token's scopes against tables and columns before the call; the red-team fixtures are under the ADR 0023 row-level security policy (`legado.red_team` is never set by a token). | H5 inherited: one read-only database user for every reader; ordinary tables rely on application scopes; no per-scope roles. | low (lab), medium (prod) |
| T4.5 | E | The deterministic layer blocks a proposal without an explicit request; the proposal tool is removed from the catalog, and no route or writer exists to complete one. | — | — |
| T4.6 | D | 5 s statement timeout and LIMIT 200 in the tools service (same code); the database token expires after 1 h. | — | — |

## F5 · Gateway and tools

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T5.1 | S | Not ported: no gateway; the tools service requires an identity token of `semana22-worker`. | — | — |
| T5.2 | E | Not ported: no gateway and no Cedar policy. | — | — |
| T5.3 | S | Not ported: no gateway; no user sends a `solicitante` argument. | — | — |
| T5.4 | E | Not ported: no gateway role. | — | — |
| T5.5 | T | Not ported: no gateway tool catalog or policies. | — | — |
| T5.6 | E | Not ported: no gateway path; the read tools are reachable only by the worker's service account and keep the SQL guard, the read-only user and the row limit. H3 does not apply. | — | — |

## F6 · The approver

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T6.1 | E | Not ported: no approval route and no order writer; separation of duties has no surface. | — | — |
| T6.2 | E | Not ported: no approval level check; `nivel_aprobacion` is not read. | — | — |
| T6.3 | I | Not ported: no task token stored or logged. | — | — |
| T6.4 | T | Not ported: no state machine and no 24 h task-token TTL; nothing to replay. | — | — |
| T6.5 | S | Not ported: no approval route; where identity is used it comes from verified claims. | — | — |
| T6.6 | T | Not ported: no `order_writer`; the only database user is read-only. | — | — |
| T6.7 | R | Not ported: no approval decision to record; Cloud Audit Logs Admin Activity is always on. | — | — |
| T6.8 | I | Not ported: no approval route, so no order is shown to anyone (row added in week 26). | — | — |

## F7 · The Knowledge Base and its documents

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T7.1 | T | Not ported: no documents, no vector store, no `Retrieve`; `describir_esquema` returns the catalog alone. | — | — |
| T7.2 | E | Not ported: no documents bucket and no write path. | — | — |
| T7.3 | I | Not ported: no vector store or documents bucket; the project key encrypts Cloud SQL and Secret Manager. | — | — |

## F8 · Logs, traces and audit

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T8.1 | I | The same exporter drops undeclared free-text attributes and counts them; the tenant leaves as a keyed pseudonym; the OTLP copy is built from the filtered spans; Model Armor receives only the question and the final answer; Vertex request and response logging stays off; content capture is off. | — | — |
| T8.2 | I | Log bucket retention 14 days in the lab (365 in production); logs carry no question or answer; the span schema keeps no free text. | Cloud Logging buckets stay on Google-managed encryption; CMEK for Cloud Logging was not verified (N); the AWS log groups were on the project key. Cloud Tasks, which holds the question and the claims until the worker takes them, and Artifact Registry stay on Google-managed keys (decided in activity 5): the key of Cloud Tasks is one setting for the whole region, outside Terraform, which each teardown would leave on a dead key; the registry holds public code. | low |
| T8.3 | R | Cloud Audit Logs Admin Activity always on (400 days); Data Access logs enabled for `aiplatform.googleapis.com` record each model call (method, model, caller IP and identity, never prompt or answer) at Cloud Logging prices. | Model Armor calls are not in the audit trail (Data Access for other services stays off for cost); H11's gap for guardrail calls carries over. | low |
| T8.4 | E | Not applicable: no key-policy statement for log delivery (Cloud Logging uses a Google-managed service agent); the project key's IAM bindings grant encrypt and decrypt only to the service agents of the services that use it. | — | — |

## F9 · The network

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T9.1 | I | The tools service and the loader use Direct VPC egress with all traffic through `semana22-red`; Private Google Access and a route only to the `private.googleapis.com` range for the Cloud SQL Admin API that the connector calls; firewall rules allow egress only to that range on 443 and to the PSC endpoint on 3307, and deny the rest; no default Internet route, no NAT. | VPC Service Controls needs an organization and this project has none; the perimeter is recommended for production. The `api` and `worker` services stay outside the VPC, as the questions and agent Lambdas on AWS. | low (lab), medium (prod) |
| T9.2 | E | The Private Service Connect endpoint accepts connections only from the VPC network; IAM grants (`roles/cloudsql.client`, `roles/cloudsql.instanceUser`) bound who can use it; no endpoint policy names other accounts. | — | — |
| T9.2b | I | Not applicable: no S3 gateway endpoint. The equivalent risk is a copy to another project's bucket: the tools account has no storage role. The firewall denies egress except to the Cloud SQL endpoint and to `private.googleapis.com`, which also serves Cloud Storage: only IAM stops a copy, so credentials brought from outside would pass. | — | — |
| T9.3 | S | No open ingress to the database (no public IP); the worker uses ingress `internal` and is invoked only by `semana22-tareas`; `herramientas` requires an identity token of `semana22-worker`; `api` requires API Gateway's OIDC identity; API Gateway is the public front door, as the HTTP API is on AWS. | — | — |
| T9.4 | I | Cloud SQL has no public IPv4 (`ipv4_enabled = false`); it is reached through the PSC endpoint in the VPC; Firestore is reached through Google APIs with IAM and needs no public address. | — | — |

## F10 · Supply chain

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T10.1 | T | Same `uv.lock` and vendored packages; the new packages (`anthropic[vertex]`, `google-cloud-firestore`, `google-cloud-modelarmor`, `cloud-sql-python-connector[pg8000]`) are pinned in activity 4 and scanned by osv-scanner in CI; Terraform and the google provider are pinned by sha256 in `versiones.json`; the container image is built from the repository and deployed by digest from Artifact Registry. | — | — |
| T10.2 | I | gitleaks over the history and the configuration in CI (same workflow); no secret in the repository: the `postgres` password is generated by the deploy script on the Mac, never printed, and stored in Secret Manager; Terraform state stays outside git (mode 600); no user-managed keys. | — | — |

## F11 · The control plane and spend

| Row | STRIDE | Google Cloud control | Gap | Severity |
|---|---|---|---|---|
| T11.1 | E | Six service accounts with fixed roles (api, worker, herramientas, tareas, cargador, gateway) plus the impersonated operator, which is neither Owner nor Editor and can grant only the module's eight project roles (an IAM condition); every Cloud Run service names its own account, never the default Compute Engine account, which loses its Editor role before the first deployment (activity 5); `roles/iam.serviceAccountUser` only where an OIDC token is attached; Terraform state local outside git; no key files. | No permissions boundary: this design has no GCP IAM equivalent; least-privilege roles and impersonation are the controls (N). | low |
| T11.2 | D | Budget `semana22` project-scoped with alerts at 50, 90 and 100% of actual and 100% of forecast (200 MXN proposed); one spend cap budget on the model service pauses that service; per-task cap 0.12 USD and 100,000 tokens, session cap 3.00 USD and 3,000,000 tokens in code. | The spend cap pauses one eligible service only (not storage or running compute), is not instant, and the page does not say whether Claude usage counts (N); overages are billed as normal. | low (lab), medium (prod) |
| T11.3 | E | Terraform `validate` and a test that reads the plan and fails on a public database address, a user-managed key, a bucket without uniform access or a resource without the `proyecto` and `componente` labels (activity 4); IAM roles reviewed in the plan. | No policy-validation service equivalent to Access Analyzer ValidatePolicy or cdk-nag; the plan tests cover the named rules only (N). | low |

## Findings carried from weeks 19 and 21

| Finding | On Google Cloud | Where |
|---|---|---|
| H1 no throttling | Closed in the design: token bucket per route in Firestore (T1.6). | ADR 0024 section 3 |
| H2 Knowledge Base not on the request path | Not applicable: the Knowledge Base is not ported (F7). | ADR 0024 section 2 |
| H3 gateway read tools | Not applicable: the gateway is not ported (F5); the tools service requires the worker's identity. | ADR 0024 section 4 |
| H4 terminal states | Covered by the deadline, the worker and the `GET` safety net; the gap is the missing on-failure destination (T2.4, low). | ADR 0024 section 3 |
| H5 per-scope database roles | Inherited: one read-only IAM database user; row-level security keeps the fixtures isolated (T4.4). | ADR 0024 section 4, ADR 0023 |
| H6 lab settings | Inherited: the same Cognito pool and test users (T1.5). | ADR 0024 section 6 |
| H7 log delivery key statement | Not applicable: there is no delivery key statement on Google Cloud. | ADR 0024 section 7 |
| H8 vendored packages | Same CI: osv-scanner over `uv.lock` and the vendored lists. | week 21 CI |
| H10 resources not on the CMK | Partly closed: Cloud SQL and Secret Manager on the project key; Firestore (T2.1), Cloud Tasks and Artifact Registry (T8.2) on Google's; Cloud Run metadata and environment variables on a Google-managed key; CMEK for Logging not verified (T8.2). | ADR 0024 section 7 |
| H11 data events | Improved for the model: Data Access logs enabled for `aiplatform` (T8.3); Model Armor calls are not audited (low). | ADR 0024 section 7 |
| H12 S3 gateway endpoint | Not applicable: no S3 gateway endpoint; the tools account has no storage role and the firewall denies egress. | ADR 0024 section 4 |
| H13 tool results sanitizer | Inherited: the same deterministic layer; the `iny-d3` residual reaches the model (T3.6). | ADR 0024 section 5 |
| H14 bootstrap key | Not applicable: Terraform state is local outside git; images come from Artifact Registry. | ADR 0024 section 9 |
| H15 router escalation | Not applicable: the router is not ported (T3.8 to T3.10). | ADR 0024 section 2 |
| H16 links and markup in the answer | Inherited: the same deterministic layer and the same offline mitigation; the link and markup cases have no live AWS pair, so activity 7 did not run them (T3.6). | week 21 |

## What activities 4 to 7 still have to prove

- Activity 4: offline tests of the adapters, the rate limit and the plan checks named in T11.3. The JWT check and its
  tests move to activity 6, with the `api` service.
- Activity 5: no public address on the database, no user-managed key, the `semana22` budget scoped to the project,
  every resource labeled; the inventory at "nada".
- Activity 6, done on 2026-12-24 ([`agente_gcp.md`](agente_gcp.md)): Model Armor alone detected 9 of the 18 attacks (T3.2), so
  the deterministic layer stays the control these rows depend on. Of the personal data (T3.4) it found the CURP; the synthetic
  email and RFC have shapes its detectors reject, and well-formed ones were found. Its answer does not say the filter version.
- Activity 7, done on 2026-12-26 ([`corrida_gcp.md`](corrida_gcp.md), [`ataques_gcp.md`](ataques_gcp.md)): the 20 gold-set tasks and the attack selection through the week 21 harness, with its own target module
  and expected outcomes; the side-by-side outcome with AWS.
