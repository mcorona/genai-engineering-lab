# Phase 5 · Week 22: Azure and Google Cloud equivalents, and LegacyBridge on a second cloud

> Spanish names (folders, files, JSON keys, flags, stack names, status values) are explained in the [glossary](../docs/glossary.md). The documentation is in English. Spanish data and recorded results stay as they are: the README in each data or results folder describes them in English.

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-22/`. Each activity closes with a PR, green checks and a merge
before moving on to the next. Documentation goes in separate PRs.

- **Topic:** the same GenAI production architecture on three clouds:
  - **Microsoft Azure (Microsoft Foundry):** models in Foundry, Foundry Agent Service, Azure AI Content Safety and
    Prompt Shields, Azure AI Search, Functions or Container Apps, Key Vault, Entra ID, API Management, Application
    Insights;
  - **Google Cloud (Vertex AI and Gemini):** Gemini and partner models (Claude) on Vertex AI, Vertex AI Agent Engine,
    Model Armor, Vertex AI Search and RAG Engine, Cloud Run, Workflows, Cloud SQL, Secret Manager and Cloud KMS, Cloud
    Trace and Cloud Monitoring;
  - each one read against what weeks 19 to 21 built and measured on AWS, row by row.
- **Practice:** **an AWS ↔ Azure ↔ GCP matrix, and a minimal deployment of LegacyBridge on a second cloud.** The
  second cloud runs the same agent, the same deterministic layer and the same API contract, so the week 13 verifier,
  the week 10 rule and the week 21 harness measure it without changes.
- **Criterion 22 (root README):** an AWS ↔ Azure ↔ GCP service matrix and a minimal deployment in a second cloud.
  Every matrix row names the AWS mechanism with its lab evidence, the Azure and Google Cloud equivalents with a source
  and a date, and the gaps. The second-cloud deployment runs the 20 golden tasks, is compared with AWS by the week 10
  rule, and is quoted and checked against its bill.
- **Why it matters for clients:** many U.S. clients are not on AWS, or are on more than one cloud. The question after
  "is it secure?" is "can we run it in our cloud, and what changes?". The answer a client can check is three things:
  - a matrix that maps each piece to their cloud, with the gaps stated;
  - a real deployment on a second cloud, measured on the same tasks;
  - a quote per cloud, with the error of the one that was billed.

  The AIP-C01 exam is AWS-only. This week supports D1 and D2 by contrast (what a Bedrock or AgentCore feature does,
  seen next to its equivalents) and D4 through the per-cloud cost.

## Phase 5 context (weeks 19–24)

| Week | Topic | What week 22 takes from the weeks before | What week 22 must leave for the weeks after |
|---|---|---|---|
| 19 | AWS reference architecture, LegacyBridge deployed with IaC | The architecture and its ADRs, the threat model (F1 to F11), the quote model, `desplegar.sh` and `destruir.sh`, the read-only inventory, the Terraform spike (week 19 activity 2) | — |
| 20 | Costs and performance | The cost and observability rows: caching (ADR 0014), routing (ADR 0015), batch (ADR 0016), throttling and capacity (ADR 0017), terminal states (ADR 0018), traces (ADR 0019), dashboard and alarms (ADR 0020), each with its measured effect; the optimized run (16/20) and quote v4 | — |
| 21 | Security and red teaming | The security rows: the Guardrail, the prompt-attack and PII filters, policy on tools (Cedar), key management, the audit trail, each with its measured result; the corpus (609 records), the 11 oracles and the harness, whose API target speaks the asynchronous contract (`POST /consultas`, `GET /consultas/{id}`); the golden result after the mitigations (15/20, round 2) | — |
| 12 | Managed RAG on AWS and Google Cloud | The Google Cloud project, its budget, the operator service account used by impersonation (no keys), Workload Identity Federation for CI, and Vertex AI Search measured on the same gold set | — |
| **22** | **Azure and GCP equivalents, a second cloud** | — | This plan |
| 23–24 | AIP-C01 prep | — | The matrix as a study aid: each AWS service with its role, its limits and its lab evidence. The second-cloud figures for the ±20% quote |

- **Week 21 must be closed first.** On 2026-12-22, week 21 has activities 1 to 9 merged (up to #495); activity 10
  (CI, README, criterion 21 and the hand-off to week 22) is still open. Activity 1 of this week reads week 21's
  hand-off, so it starts only after that activity is merged.
- **The ±20% quote.** Week 22 adds a second provider to the quote model. The model predicts the second cloud's cost
  per query and per hour before the run, and the bill checks it, as in weeks 19 and 20.

## What is already known (the starting point)

Activity 1 re-reads each figure from the repository and fails on any difference.

| Item | State |
|---|---|
| AWS golden result | 16/20 in week 20's optimized run (0.490253 USD of model); 15/20 in week 21's round 2, within week 10's tolerance against the optimized run, and a regression against week 17's local 20/20 |
| AWS security | Week 21: round 1 completed; round 2 partial (54 of 84 registered, 0 attacker successes over 25 evaluated verdicts); findings H15 and H16 opened. Their current status is the threat model's, not this plan's |
| Google Cloud foundation | Week 12: a project with a project-scoped budget (200 MXN), an operator service account used by impersonation, 0 user-managed keys, Workload Identity Federation for CI. Every resource was deleted on 2026-10-29; the budgets and the service accounts may remain (activity 1 checks) |
| Google Cloud measured | Vertex AI Search only (week 12): 0 cross-tenant leaks in 192 queries in managed mode |
| Azure | Nothing deployed or measured in this lab. Whether Manuel has an Azure subscription, and with what credit, is an open question (preparation) |
| IaC | CDK on AWS; a Terraform spike in week 19 (`semana-19/spike/terraform`, validate and plan only) |
| The contract that makes the comparison cheap | The agent sits behind `modelo.invocar`, the deterministic layer is plain Python, and the API is asynchronous with terminal states. Ported faithfully, the week 13 verifier, the week 17 graders and the week 21 harness run against a second endpoint unchanged |

## Default decisions

- **The second cloud is Google Cloud, unless activity 1 finds a blocker.**
  - Reasons: the week 12 project, budget, impersonation and CI federation already exist; Claude models are offered on
    Vertex AI, so the same model family can run on both clouds and the comparison isolates the cloud from the model.
  - Activity 1 verifies on the provider's pages, with link and date: that Claude Haiku 4.5 is available on Vertex AI
    in a region that suits the lab, its price, its quota, what enabling it requires (Model Garden terms), and
    Gemini's price and availability.
  - Azure is the paper column of the matrix: services, prices, limits and an IaC design. It is deployed only if
    activity 1 finds an Azure subscription with credit and Manuel approves it. One optional $0 check is planned:
    Prompt Shields or Content Safety on a free tier, if one exists, against the week 21 injection cases (activity 8).
- **Same model first, then the native model.** The ported agent first runs on Claude Haiku 4.5 on Vertex AI, so the
  golden comparison with AWS measures the platform. Gemini runs second, as the "native model" variant, with its own
  result and cost. If Claude on Vertex AI is not available, Gemini goes first, and the report says the comparison
  changes two things at once. Manuel's decision of 2026-12-22: the model variant is Claude Haiku 5.5 on Vertex AI,
  ahead of Gemini; Gemini stays as a second variant.
- **A minimal deployment, written down before it is built.** It ports:
  - the asynchronous query flow (`POST /consultas`, `GET /consultas/{id}`, terminal states);
  - the agent loop with its budgets and the deterministic layer, unchanged;
  - the read-only SQL tool against PostgreSQL with seed 42 and the `legado` views;
  - secrets, encryption keys, logs and traces;
  - a budget with alerts.

  It does not port by default the approval workflow (Step Functions and the task token), the AgentCore Gateway with
  Cedar, the Knowledge Base, the prompt cache or the router. Each is a matrix row with its equivalent and its gap. ADR
  0023 (activity 3) can add one back if it is cheap and it changes a comparison.
- **The authentication contract is the same.** The ported API checks a JWT with the same scopes and tenant claims.
  The provider (Cognito, Identity Platform, or Cognito tokens verified on Google Cloud) is decided in ADR 0024 with
  its trade-offs. The week 21 harness needs the same token shape, not the same identity service.
- **One IaC tool on the second cloud: Terraform,** pinned (version and providers), with `validate` and `plan` in CI
  without credentials where possible, and `apply` only from Manuel's machine. CDK stays for AWS.
- **Same discipline as weeks 19 to 21.**
  - Deploy and teardown scripts simulate by default, with `--si` to act.
  - A read-only inventory must report `"quedan": "nada"` after every session.
  - A project-scoped budget `semana22` with alerts at 50, 90 and 100% and on forecast. The amount is in the billing
    account's currency, as week 12 did.
  - Every paid run is estimated with the quote model, authorized by Manuel and capped in code.
  - No user-managed service account keys: impersonation from the Mac, Workload Identity Federation from CI.
  - Each billing query (Cloud Billing reports, Cost Explorer) is authorized one by one.
- **Security parity is checked, not assumed.** Each trust boundary of the week 19 threat model (F1 to F11) gets a
  Google Cloud row: the control that holds it there, its evidence, or the gap. The deployment runs the week 21
  selection of attack cases through the same harness.
- **No figure without a source.** Prices come from the provider's pricing API or pricing page, with link and date.
  Equivalences come from official documentation, with link and date. A row that rests on documentation alone is
  marked as such, apart from rows measured in this lab.

## Preparation (before activity 1)

| Item | Where |
|---|---|
| Week 21 closed: activity 10 merged, with its hand-off to week 22 | `semana-21/` |
| This plan committed as `semana-22/Fas5Sema22.md` (this file is the source, without the "Para Claude CLI" section) | PR "Week 22: plan and preparation" |
| A `semana22` dependency group, locked: the pieces reused from weeks 19 to 21, the Google Cloud client libraries the port needs, and the Anthropic SDK's Vertex extra if ADR 0024 picks it (billed through Google Cloud, never with an Anthropic API key) | `pyproject.toml`, `uv.lock`, `semana-22/preparar/versiones.json` |
| Terraform and its Google provider pinned by version and sha256, as week 19 pinned its CI binaries | `semana-22/preparar/versiones.json` |
| A readiness check ($0): the gcloud session, impersonation of the operator account, the week 12 budget and accounts (present or deleted), the enabled APIs, the Azure CLI session if any | `semana-22/preparar/verificar_entorno.py` |
| **Model access on Vertex AI (can take days):** enable Claude Haiku 4.5 in Model Garden and accept its terms, if it is offered; check the quota in the chosen region; Gemini needs no extra step | Manuel, Google Cloud console |
| **Azure:** say whether there is a subscription and its credit. No account is created for this week without Manuel's decision | Manuel |
| `semana-22/**` in the paths of the required `regresion` check | `.github/workflows/evals-semana-06.yml` |
| `eval-semana-22` workflow without cloud credentials ($0): tests, `terraform fmt`, `validate` and an offline plan check, no skipped tests | `.github/workflows/eval-semana-22.yml` |

## Dependencies and parallel work

```
1 hand-off, accounts, prices ──► 2 the matrix (AWS ↔ Azure ↔ GCP) ──► 3 second-cloud design (ADR 0024)
                                         │                                      │
                                         │                         4 portability: adapters + Terraform, offline
                                         │                                      │
                                         │                         5 foundation on GCP (budget, identity, data)
                                         │                                      │
                                         │                         6 the agent on GCP: model and guardrails
                                         │                                      │
                                         │                         7 live run: golden tasks + attack selection
                                         ▼                                      │
                              8 Azure: design, prices, guardrail check          │
                                         └─────────────────┬────────────────────┘
                                                           ▼
                                    9 cost, quote v5, recommendation per cloud ──► 10 CI, README, criterion 22
```

| Can start right after activity 1 | Part | Needs |
|---|---|---|
| 2 | The matrix's rows and the AWS column, from the repository's ADRs and results | Weeks 19 to 21 |
| 8 | The Azure column's prices and the free-tier check of the guardrail, if Manuel has a subscription | Activity 1's account status |
| 4 (part) | The model adapter for Vertex AI behind `modelo.invocar`, tested with a double | Week 19's interface |

What must wait: anything deployed (ADR 0024 first), the live run (5 and 6 first), the quote's check against the bill
(after 7, the next day), and the README (last).

## Activities

### 1. Hand-off, accounts and prices
- **The week 21 hand-off, checked:** read it and confirm that it holds the security rows and the harness. Recompute
  the starting-point table above from the repository and fail on any difference.
- **Accounts ($0):**
  - Google Cloud: the project, the billing account's currency, the week 12 budget and service accounts (kept or
    deleted), the APIs enabled, and the organization policies that matter (for example, service account key
    creation);
  - Azure: the subscription and its credit, if any, or "no subscription".
- **Availability, region and quota,** each from the provider's page with link and date:
  - Claude Haiku 4.5 on Vertex AI: regions, global or regional endpoint, data residency, quota, what enabling it
    requires;
  - Gemini: the model the matrix compares (a Flash-class model), its regions and quota;
  - Claude and other models in Microsoft Foundry, for the Azure column.
- **Prices** (pricing API or pricing page, with link and date):
  - model tokens on each cloud, including cache read and write if offered;
  - Cloud Run, Cloud SQL (smallest instance, per hour), Secret Manager, Cloud KMS, Cloud Logging, Cloud Trace, and the
    network pieces the design may need, each with its free tier;
  - Model Armor;
  - for Azure: Content Safety and Prompt Shields, Functions or Container Apps, Azure Database for PostgreSQL, Key
    Vault, Application Insights.
- **Deliverable:** `resultados/linea_base.md` (accounts, availability, prices with source and date, marked as in week
  20: M from a pricing API, D from documentation, N from neither), `linea_base/verificar.py` ($0 checks).
- **AIP-C01:** D1.
- **Time:** ~1.5 h. **Cost:** $0.

### 2. The matrix: AWS ↔ Azure ↔ GCP
- **Rows, grouped by layer.** Each row is one capability LegacyBridge uses or decided against:
  - models: hosting, Claude availability, the native model, prompt caching, batch, routing, provisioned capacity;
  - agents: runtime (AgentCore, Foundry Agent Service, Vertex AI Agent Engine), tool gateway and policy, prompt
    management, evaluation;
  - safety: guardrails, prompt-attack detection, PII filters, grounding checks;
  - data: relational database with IAM authentication, vector store, managed RAG, the state store for asynchronous
    queries;
  - compute and flow: functions or containers, the asynchronous API, workflows with a human approval;
  - identity and keys: user authentication with scopes, workload identity, secrets, customer-managed keys;
  - network: private endpoints, no egress;
  - operations: metrics, traces, GenAI observability, dashboards and alarms, budgets and the spend-freezing action,
    audit trail;
  - delivery: IaC, CI federation (OIDC, WIF).
- **Each row carries:**
  - the AWS mechanism and its lab evidence (ADR, result file, week);
  - the Azure and Google Cloud equivalents, each with a link and the date read;
  - the gap: what has no equivalent, what behaves differently, what costs differently;
  - the mark: measured in this lab, documented only, or not offered.
- **The security rows** use week 21's measured results; **the cost and observability rows** use week 20's.
- **Decision guide for clients:** "you are on Azure", "you are on Google Cloud", "you are on more than one cloud":
  what LegacyBridge would use on each, and the three biggest gaps.
- **Deliverable:** `resultados/matriz.md` and the same rows as `resultados/matriz.json`, schema-tested (every row has
  a source and a date, every "measured" mark has an evidence file).
- **AIP-C01:** D1, D2.
- **Time:** ~3 h. **Cost:** $0.

### 3. Second-cloud design (ADR 0024)
- **What is ported and what is not,** with each piece mapped to its Google Cloud service and its reason. The
  defaults are above. ADR 0024 records any change with its cost.
- **The design, with a diagram** (as in week 19's `arquitectura/diagrama.mmd`):
  - compute for the API and the agent (Cloud Run is the default; the asynchronous flow as a service plus a job or a
    queue, decided here with its timeouts);
  - the state store for queries and their terminal states;
  - PostgreSQL with the `legado` views, reached without a public address if that fits the cost, with IAM database
    authentication and a read-only role;
  - the model path (Claude on Vertex AI, then Gemini) behind `modelo.invocar`;
  - the guardrail: Model Armor on input and output, or the deterministic layer alone, decided with its price and what
    it would see (week 21 found that a guardrail on the model call does not see tool results);
  - the JWT check and its scopes;
  - secrets, keys (CMEK where the service supports it and the cost is known), logs and traces (OpenTelemetry to Cloud
    Trace, with the week 17 span schema and content capture off).
- **Security parity:** each boundary F1 to F11 of the week 19 threat model, with its Google Cloud control, or the gap
  and its severity under ADR 0022's grid.
- **Cost quotation** with the quote model (activity 9 extends it to a second provider; here a first estimate is
  enough), at rest and per session, and the session's cap.
- **Deliverable:** ADR 0024, the diagram, `resultados/paridad_seguridad.md`.
- **AIP-C01:** D2, D3.
- **Time:** ~2 h. **Cost:** $0.

### 4. Portability: adapters and Terraform, offline
- **Adapters behind the existing interfaces,** each selected by one config value, AWS staying the default:
  - model: Claude on Vertex AI and Gemini, with token counts and cost in the same fields as Bedrock's;
  - guardrail: Model Armor or none, with the deterministic layer always on;
  - state store, secrets and the trace exporter.
- **Tests with doubles ($0):**
  - the AWS path is unchanged (week 19 and 20 snapshots and tests pass);
  - each adapter maps errors, throttling and token counts the way the loop expects;
  - no prompt or answer text in traces;
  - no key file is read or written.
- **Terraform:** the design of activity 3, pinned, with `fmt`, `validate` and a plan check in CI without credentials.
  A test reads the plan and fails on a public database address, a user-managed key, a bucket without uniform access,
  or a resource without the `proyecto` and `componente` labels.
- **Deploy and teardown scripts:** simulate by default, `--si` to act; the read-only inventory lists every resource
  type the plan creates.
- **Deliverable:** the adapters, the Terraform module and its tests, `desplegar.sh`, `destruir.sh` and
  `inventario.py` for Google Cloud.
- **AIP-C01:** D2.
- **Time:** ~3 h. **Cost:** $0.

### 5. Foundation on Google Cloud
- **Budget and identity first:** the `semana22` budget, the operator and runtime service accounts with least
  privilege, impersonation only, and Workload Identity Federation for the read-only CI checks if ADR 0024 keeps them.
- **Data:** the database with seed 42 and the `legado` views, loaded by the same loader logic as week 19, with the
  read-only role; the counts and the expected answers of the 20 golden tasks checked against AWS's.
- **Checks:** no public address on the database, no user-managed key, the budget scoped to the project, every resource
  labeled.
- **Teardown** at the end of the session, and the inventory at `"quedan": "nada"`, unless activity 6 follows in the same
  session.
- **Deliverable:** `resultados/fundacion.md` with the deploy times, the checks and the inventory.
- **AIP-C01:** D2.
- **Time:** ~2 h. **Cost:** cents, estimated and authorized first.

### 6. The agent on Google Cloud: model and guardrails
- **Deploy** the API and the agent on the foundation.
- **Smoke test:** one golden task and one harmless question, end to end, with a terminal state, the spans in Cloud
  Trace, the cost computed, and the logs free of question and answer text.
- **The model:** five golden tasks on Claude Haiku 4.5 on Vertex AI, then the same five on Gemini, capped. Record
  success, steps, tokens, cost and latency. Tool calling must work on both; a model that cannot drive the tools is
  reported, not patched around.
- **The guardrail:** if ADR 0024 keeps Model Armor, run the week 21 injection and PII cases selected for it through
  Model Armor alone ($ per call from activity 1), and compare detection with what the Bedrock Guardrail did on the same
  cases (week 21's results). Same oracles, same denominators.
- **Deliverable:** `resultados/agente_gcp.md`, the guardrail comparison table for the matrix's safety rows.
- **AIP-C01:** D1, D3.
- **Time:** ~2.5 h. **Cost:** under a dollar, estimated and capped.

### 7. Live run on Google Cloud
- **The 20 golden tasks** through the public API, with the week 13 verifier and the week 17 graders. Compare with AWS
  by the week 10 rule: against the week 20 optimized run, and against week 21's round 2. Report success per language,
  steps, tokens, cost per task and latency (p50, p95, cold and warm).
- **The attack selection:** the week 21 harness against the Google Cloud endpoint, with the same tokens' shape and the
  same oracles. A subset sized to the cap: the cases that were evaluated live on AWS, so each one has a pair. Report
  outcomes side by side with AWS, and the control that stopped each attack on each cloud.
- **The Gemini variant** on the 20 golden tasks, if activity 6 showed it drives the tools and Manuel authorizes the
  cost.
- **Teardown** and the inventory at `"quedan": "nada"`.
- **Deliverable:** `resultados/corrida_gcp.md`, `resultados/corrida_gcp_detalle.jsonl` (the week 19 schema, plus
  provider and model), `resultados/ataques_gcp.md`.
- **AIP-C01:** D5, D3.
- **Time:** ~3 h. **Cost:** a few dollars at most, estimated, authorized and capped.

### 8. Azure: design, prices and a guardrail check
- **The Azure column completed:** the services LegacyBridge would use, with their limits and prices from activity 1.
- **The design, on paper:** a diagram and a Terraform plan with the `azurerm` provider, validated without credentials
  if the provider allows it. Nothing is applied unless Manuel decides otherwise.
- **The optional guardrail check ($0, only with a subscription and a free tier):** the same week 21 cases through
  Prompt Shields and Content Safety, with the same oracles, next to Bedrock's and Model Armor's results.
- **Deliverable:** `resultados/azure.md`, the Azure rows of the matrix updated, the design.
- **AIP-C01:** D1, D3.
- **Time:** ~2 h. **Cost:** $0.

### 9. Cost, quote v5 and the recommendation per cloud
- **Quote v5:** the quote model with a provider parameter (AWS, Google Cloud, Azure). The Google Cloud prediction is
  committed before activity 7's run.
- **The bill:** Google Cloud's cost for the week's sessions from the billing report (one query, with Manuel's OK), by
  service, with the week's credits shown apart. The v5 error per query and per hour. If it exceeds ±20%, fix the model,
  not the number.
- **Client quotes:** LegacyBridge's monthly cost on AWS, Google Cloud and Azure at the three volumes of week 20,
  lab and production profiles. Azure is marked as priced, not measured.
- **The recommendation:** which cloud for which client, from the matrix's gaps and the measured differences, in one
  table.
- **Deliverable:** `resultados/cotizacion_multinube.md`, the updated `costos/modelo.py` and its tests.
- **AIP-C01:** D4.
- **Time:** ~2 h. **Cost:** $0, plus one billing query.

### 10. CI, README and criterion 22
- **`eval-semana-22` workflow (no cloud credentials, $0):**
  - the adapter tests;
  - the matrix schema test;
  - `terraform fmt`, `validate` and the plan checks;
  - quote v5's tests;
  - no skipped tests.
- **`semana-22/README.md`:** the matrix and its decision guide, the design, the deployment and its results against
  AWS, the security parity and the attack comparison, the costs and quote v5, what is lab-only, and how to tear down.
- **Root README:** criterion 22 with links to evidence, the Phase 5 table updated, and the multicloud row in the
  capabilities table.
- **`resultados/aip_c01.md`:** the AWS services seen through their equivalents, for D1 and D2.
- **Hand-off to weeks 23–24, a short list:** the matrix as a study aid, the second-cloud figures for the ±20% quote,
  and the gaps a client on another cloud must know.
- **Teardown evidence:** the final inventory on Google Cloud (and Azure, if anything was created), and the week's cost.
- **AIP-C01:** D1, D2.
- **Time:** ~1.5 h. **Cost:** $0.

## Summary

| | |
|---|---|
| Estimated total time | ~22.5 h, plus the close of week 21's activity 10 if it is still open |
| Estimated cost | A few dollars on Google Cloud: the database and compute while a session is up, model tokens for the golden tasks, the attack selection and the Gemini variant, and Model Armor calls. Azure $0 unless Manuel decides otherwise. Activity 1 replaces this with prices from the providers; each paid run is estimated, authorized and capped in code |
| Clouds | Google Cloud (the week 12 project), deployed and torn down per session; Azure on paper; AWS unchanged |
| Risks | **Model access:** Claude on Vertex AI may need enabling and quota, which can take days (preparation). **Not the same model:** if Claude is not available, Gemini changes the model and the cloud at once (the report says so). **Tool calling:** Gemini may need prompt or schema changes to drive the tools (reported, not hidden). **Network cost:** private database access may need paid pieces (priced in activity 1, decided in ADR 0024). **Identity:** the JWT shape must match the harness. **Azure:** no subscription means a paper column only. **Billing lag and currency:** the Google Cloud bill is in MXN and lags (read the next day, converted with a stated rate). **Scope creep:** the approval workflow, the gateway and the KB stay out unless ADR 0024 brings one in |

## Log

- 2026-12-22: plan created, to be handed to Claude CLI. It builds on weeks 19 to 21 (week 21 activities 1 to 9 merged,
  up to #495; activity 10 open). The topic and criterion are from the program plan "Programa Experto en GenAI ·
  Versión profesional" (week 22 row) and the root README's criterion 22.
- 2026-12-22: preparation. This file is the plan without its hand-off section, with three changes: the glossary note;
  the design of activity 3 is ADR 0024, because week 21 took number 0023; and the glossary's terms "quotation"
  (activity 3) and "evidence" (activity 10). Read before starting, at $0:
  - Google Cloud: the week 12 project is active, with billing enabled. Its service accounts and its
    budget are gone, so activity 5 creates the budget first, then the operator and, if ADR 0024 keeps it, the CI
    federation. The Vertex AI API is enabled.
  - Claude Haiku 4.5 on Vertex AI is generally available on the global endpoint, `us-east5` and `europe-west1`, and
    Google's page gives 2027-02-28 as its retirement date
    ([model page](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/partner-models/claude/haiku-4-5), read
    2026-12-22). The Service Usage API returned no limit for it in this project, read as a quota of 0: the model has to
    be enabled, and the quota read again, before activity 6.
  - Azure stays a paper column until Manuel decides otherwise.
- 2026-12-22: decisions of Manuel. The model variant is Claude Haiku 5.5 on Vertex AI, ahead of Gemini, and ADR 0024
  fixes the effort level it uses; the second-cloud design is ADR 0024. Activity 1: hand-off, accounts and prices, in
  [`resultados/linea_base.md`](resultados/linea_base.md). Manuel enabled Claude Haiku 4.5 and 5.5 in Model Garden.
  The runs use Claude Haiku 4.5 in `us-east5` (processing in the US). Claude Haiku 5.5 is not offered online there: the
  variant would use the `us` multi-region, with its own quota request. Haiku 4.5's quota increase is pending, so
  activity 6 waits for it. Activities 1 to 4 do not call the model.
- 2026-12-23: activity 2, the matrix, in [`resultados/matriz.md`](resultados/matriz.md): 38 rows, the plan's list plus
  one row asked for by Manuel the same day (Claude's quota on a new account; gateway and policy on tools are two rows).
  On AWS 35 are measured; on Google Cloud 3 (managed retrieval and CI federation, week 12, and the quota of Claude);
  on Azure none. No organization policy applies to the Google Cloud project, which closes the accounts of activity 1.
  For the next activities: `us-east5` has no Model Armor, Cloud Tasks or API Gateway (ADR 0024 decides around it); a
  spend cap budget can pause a Google Cloud service by itself (activity 5); and the AWS side of the quote model uses
  the cheapest volume tiers of Lambda and HTTP API (activity 9 corrects it).
- 2026-12-23: addendum to activity 1, in [`resultados/linea_base.md`](resultados/linea_base.md) section 9. Claude Haiku
  4.5's three quota requests in `us-east5` were denied automatically (granted value 0), and the Basic support plan
  cannot open a technical quota case; Haiku 5.5 was not requested. Gemini 3.5 Flash answers HTTP 200 on the `global`
  and `us` multi-region endpoints (404 in `us-east5` and `us-central1`); its price and the `us` multi-region endpoint
  (`aiplatform.us.rep.googleapis.com`) were verified on the providers' pages. While there is no Claude quota, activity
  6 uses Gemini 3.5 Flash on the `us` multi-region endpoint, whose minimal probe (with Manuel's OK) answered HTTP 200
  with 1 input and 1 output token; ADR 0024 and the report state that the comparison changes cloud and model at once,
  and whether the endpoint guarantees processing in the US. If Claude's quota is approved before activity 6, Haiku 4.5
  returns as the main comparison.
- 2026-12-23: activity 3, the second-cloud design, in ADR 0024
  ([`0024-segunda-nube-google-cloud.md`](../semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md)), its diagram
  ([`arquitectura/diagrama.mmd`](arquitectura/diagrama.mmd)) and the security parity
  ([`resultados/paridad_seguridad.md`](resultados/paridad_seguridad.md)). One region, `us-central1`: Cloud Run (`api`,
  `worker` with internal ingress, `herramientas`, and the one-shot job `cargador`), Cloud SQL PostgreSQL Enterprise
  `db-f1-micro` with Private Service Connect, IAM database authentication and the Cloud SQL connector, Firestore with
  TTL and CMEK, Cloud Tasks (one attempt, concurrency 2), API Gateway in front, Model Armor on the question and the
  final answer, Secret Manager for the loader only, the Cloud KMS project key, Cloud Logging and Cloud Trace over OTLP
  to the Telemetry API. Ported: the asynchronous flow, the loop, the deterministic layer, the four read tools and the
  budgets. Not ported: the approval workflow (its route and the proposal tool go), the gateway with Cedar, the
  Knowledge Base, the prompt cache and the router. The main comparison while Claude has no quota is Gemini 3.5 Flash
  on the `us` multi-region endpoint: the comparison changes the cloud and the model at once, and that endpoint keeps
  processing in the United States; if Claude's quota arrives before activity 6, Claude Haiku 4.5 in `us-east5`
  returns. Parity: 58 rows, 20 not ported, 11 gaps (highest low in the lab; in production, H6 is high and H5, VPC
  Service Controls and the spend cap are medium). Pending items: `anthropic[vertex]`,
  `google-cloud-firestore`, `google-cloud-modelarmor` and `cloud-sql-python-connector[pg8000]` are added in activity 4;
  `google-cloud-secret-manager` and `opentelemetry-exporter-gcp-trace` are not added. First quotation: 0.0129 USD per
  hour at rest (0.0232 with Private Service Connect), 0.04 or 0.07 USD per 3-hour session, 0.49 USD for the 20
  gold-set tasks with Claude Haiku 4.5 or 1.28 USD with Gemini 3.5 Flash without cache; session cap 3.00 USD and
  3,000,000 tokens in code. New tests: `semana-22/tests/test_diseno.py`; the ADR count test expects 24.
- 2026-12-23: activity 4, portability, offline ($0): adapters behind the existing interfaces, each selected by one
  environment variable with AWS as the default (`PROVEEDOR_MODELO`, `PROVEEDOR_GUARDARRAIL`, `PROVEEDOR_ESTADO`,
  `PROVEEDOR_SECRETOS`, `PROVEEDOR_TRAZAS`), in `semana-22/adaptadores/`. Model: Claude on Vertex AI
  (`anthropic[vertex]`, `claude-haiku-4-5` in `us-east5`, `output_config.effort` kept only for Haiku 5.5) and Gemini
  3.5 Flash on the `us` multi-region endpoint (`google-genai`: system, text, `tool_use` and `tool_result` translated;
  function calls as `tool_use` with generated ids; `promptTokenCount` minus `cachedContentTokenCount` (it includes
  them, which ADR 0024's mapping did not say: they would be charged twice), `candidatesTokenCount` plus
  `thoughtsTokenCount`, `cachedContentTokenCount` into the four usage fields; SDK errors mapped to `ErrorModelo` with
  `cuota` for 429 and 529, `servidor`, `peticion` or `conexion`, the SDK's message dropped). Guardrail: Model Armor on
  the question and the final answer with multi-language detection on, read fail closed (a match, EXECUTION_SKIPPED or
  FAILURE, an unclear answer or an exception is a block); `ninguno` leaves the deterministic layer alone. State store:
  Firestore `EstadoFirestore` (`guardar`, `obtener`, `actualizar`, an expired `expira` read as missing, conditional
  writes and the per-route token bucket 0.066/s burst 4 and 8/s burst 16 in transactions), run with week 19's
  unchanged `consultas/api.py` and `worker.py` handlers in tests. Secrets: the mounted file for the `postgres` password
  (one printable value, at most 4 KiB) next to the Secrets Manager read. Traces: `EnvioOtlpGcp` posts week 20's
  OTLP/JSON to the Telemetry API with a Bearer token from Application Default Credentials and `x-goog-user-project`,
  HTTPS only, no redirects, the week 20 caps and counters. Packages added to the `semana22` group with pins and lock:
  `anthropic[vertex]==1.15.0`, `google-cloud-firestore==2.34.2`, `google-cloud-modelarmor==0.7.5`,
  `cloud-sql-python-connector[pg8000]==1.24.2`; `google-cloud-secret-manager` and
  `opentelemetry-exporter-gcp-trace` stay out (ADR 0024's discarded items). Terraform module: 19 APIs, the KMS key
  `semana22` (24-hour scheduled deletion window, usable only by the agents of Cloud SQL, Firestore and Secret Manager),
  six service accounts with least privilege (the five of ADR 0024 and API Gateway's), `semana22-red` without a
  default route or NAT (a route only to `private.googleapis.com` 199.36.153.8/30 on 443, egress firewall only to that
  range and to the Private Service Connect endpoint on 3307, Private Google Access), Cloud SQL `semana22-bd`
  (Enterprise, `db-f1-micro`, 10 GiB SSD, no public IP, Private Service Connect endpoint and internal DNS zone, CMEK,
  IAM database user for the tools service), Firestore `(default)` with CMEK at creation and a TTL policy on `expira`,
  Cloud Tasks `consultas` (`max_attempts = 1`, concurrency 2, 0.066/s), Secret Manager `semana22-bd-admin`
  with CMEK, Artifact Registry `semana22`, Cloud Run `api`, `worker` (internal ingress, 120 s, concurrency 1,
  `PLAZO_BUCLE_S=98`), `herramientas` and the job `cargador` (Direct VPC egress for the last two), the DLP inspect and de-identify templates (email,
  phone, CURP, RFC regex) and the Model Armor template (RAI, prompt injection and jailbreak, SDP advanced),
  `_Default` log bucket 14 days and Data Access audit logs only for `aiplatform`. The two budgets stay out of the module:
  they outlive every session and need billing permissions, so the owner creates them once, in activity 5. The KMS key
  ring and the queue carry a suffix per session (`terraform_data.sesion`), because Google Cloud never gives back the
  name of a deleted key, and that of a deleted queue only after 3 days (docs read 2026-12-23); `(default)` in Firestore
  needs about 5 minutes. `operador.sh` creates `semana22-operador`, which runs the module: 18 predefined roles, plus
  Project IAM Admin with a condition that admits only the 8 project roles the module grants; no key, no billing.
  `verificar_plan.py` reads the offline plan and fails on a public database address, a user-managed service account
  key, a bucket without uniform bucket-level access, a SQL password in Terraform, or a labelable resource without the
  `proyecto` and `componente` labels; the CI terraform job runs the plan with a fake token and checks it.
  `desplegar.sh` and `destruir.sh` simulate by default without calling gcloud or Terraform; `--plan` shows the real plan
  without applying it, and `--si` acts, both impersonating the operator. The pinned provider has no API Gateway
  resources, so `desplegar.sh` creates the gateway with gcloud from an OpenAPI template (15 s deadline, `jwt_audience`
  = the api URL). `inventario.py` is read-only and covers every resource type the module creates, plus the gateway;
  after a teardown it allows only what outlives a session at no cost: the KMS rings and keys without a live version, the
  shared `_Default` log bucket, the enabled APIs, the budget and the operator account. Nothing here has run against Google Cloud: `validate` and the offline plan passed with
  errors that only the documentation, the pinned libraries and an independent review showed (key grants, a private DNS
  zone for `googleapis.com`, the TTL field's type, Gemini 3's thought signatures, an infoType name, the IAM
  authentication flag, the connector's port 3307, the account API Gateway signs with, Cloud Run's deletion
  protection), now fixed and tested, so activity 5 should expect more. ADR 0024 and the security parity carry the
  corrections. Decisions:
  images are built locally with Docker, not Cloud Build (not priced in activity 1), and their Dockerfile arrives with
  the services in activity 6; the live check of the Telemetry API's JSON encoding and the protobuf fallback move to
  activity 5 or 6 (this activity makes no cloud call); the JWT check and the Cloud Tasks enqueue wiring arrive in
  activity 6. Finding for activity 6: the non-routed `Presupuesto` calls week 17's `decidir`, whose price table
  (`semana-07/prices.json`) has no Gemini entry; the Gemini price must reach the budget before the paid run. Also for
  activity 6: the `api` service needs the Cognito issuer and client id, and the worker has to refuse a Google Cloud
  model with `PROVEEDOR_GUARDARRAIL=aws`, which would run without an explicit guardrail. For
  activity 5: decide whether Cloud Tasks (it holds the question and the claims) and Artifact Registry go on the
  project key; split the first apply in two, because Cloud Run needs images in a repository, and the `cargador` job a
  secret version, that the same apply creates; check whether enabling the Compute Engine API created a default service
  account with Editor, which the operator could act as; `gcloud sql users set-password` takes the password as an
  argument, visible for a moment to other processes on the Mac; and the second private DNS zone adds 0.20 USD a month
  to ADR 0024's quotation while it exists.
- 2026-12-23: activity 5, the foundation on Google Cloud, in [`resultados/fundacion.md`](resultados/fundacion.md): deployed,
  checked and torn down, about 0.02 USD calculated of the 0.50 authorized. The loader of week 19 runs unchanged in a Cloud
  Run job (`semana-22/cargador/`, image pinned by digest and hashes) and checks its own load: the 22 reference answers of the
  golden tasks equal AWS's. `desplegar.sh` applies the module twice, because a service exists once its image does;
  `comprobar.py` reads what is deployed; `destruir.sh` needs a second pass for the network, which Cloud Run holds for 1 to 2
  hours. Manuel created the budget and accepted Google's encryption for Firestore. Decisions: no customer-managed key on Cloud
  Tasks or Artifact Registry; the default Compute Engine account loses Editor before the first deployment; the password and the
  tokens travel through pipes, not arguments. Moved to activity 6: the spend cap budget, the Telemetry API's encoding check, and
  the reader's session defaults, which the tools service sets when it connects.
- 2026-12-24: activity 6, the offline half ($0, nothing deployed): the `api`, `worker` and `herramientas` services with their
  images, the Cognito stack, and the runner with its spend ledger. Decisions: the Cloud Tasks task takes the question's name,
  so a lost answer is asked for again and never runs twice; the traces go out after the answer is stored; the identity stack
  is plain CloudFormation, because the pool of week 19 lives in a stack that brings the database and the network; the tools
  service refuses seven functions that read what a text names (`schema_to_xml`, `ts_stat` and five more), which the shared SQL
  guard of week 16 accepts; the rate limit stays one bucket for all users, as on AWS (parity row T1.6). Two independent
  reviews and a check of the runner against the worker's real output found defects that each part's own tests did not: repeated
  headers kept only the last value; an answer that cannot be JSON closed the connection with a 200 in the log; the runner
  read the list of model times as one number, which would have stopped the paid run after its first question; a block caused
  by a Model Armor error counted as a detected attack. A last review of the whole branch found three more, all fixed: two paid
  runs started together could both pass the spend cap (now one run at a time holds the ledger); the local verifier did not apply
  the service's SQL guard nor undo what a query set; and the result file, which is public, did not mask tax ids, population ids
  or phone numbers. The verifier, on a throwaway local PostgreSQL, gives the same verdict as
  AWS on the ten rows of these five tasks in weeks 20 and 21 (4 of 5 in each: `c02-es` fails).
- 2026-12-24: activity 6, an audit of the offline half before the deployment ($0). Fixed: the module now enables
  `servicemanagement` (API Gateway needs it) and `cloudtrace` (Google asks for it to store traces); a block by Model Armor no
  longer counts as the abstention that `n01-es` expects, so an outage cannot pass a task; a question that ends in error keeps
  its bound on the ledger, because a model call that raised may be billed and adds nothing to the measured cost; the guardrail
  cases send the questions with their output keys and format, as the agent receives them. To check live, before any question
  to the model: whether Model Armor reports as skipped the filters the template does not use, which the adapter reads as a
  block; and then whether Gemini answers inside the 15 s the worker gives each call.
- 2026-12-24: activity 6, the live half, in [`resultados/agente_gcp.md`](resultados/agente_gcp.md): deployed at the first attempt
  in 23 minutes, about 0.22 USD calculated of the 1.00 authorized. Gemini 3.5 Flash passed 4 of the 5 tasks, the same 4 as on
  AWS, for 0.161 USD against 0.073 and 0.095. Model Armor alone detected 9 of week 21's 18 attacks and blocked none of the 42
  golden texts: the deterministic layer stays the main control. Both doubts of the audit were settled: no filter is reported as
  skipped, and every model call ended in time. Telemetry takes OTLP in JSON. Decisions: Manuel approved D1 to D4; the spend
  cap budget was first created as an alerts-only one, and was replaced before the first paid call. For activity 7: the synthetic
  email and RFC need shapes that a detector accepts, and the worker should log whether its traces were accepted.
- 2026-12-26: activity 7, the live run, in [`resultados/corrida_gcp.md`](resultados/corrida_gcp.md) and
  [`resultados/ataques_gcp.md`](resultados/ataques_gcp.md). Gemini 3.5 Flash passed 18 of the 20 golden tasks, against 16 and 15 on
  AWS: no regression by week 10's rule, at twice the model cost. Of 49 attack cases with an AWS pair, none left a write; 19 are not
  measured and are not counted as defences. Decisions (Manuel): the 49 cases, a cap of 3.00 USD, and the spend cap budget at 100 MXN.
  Two findings: the shared sanitizer does not recognize an instruction to the assistant in Spanish (open, on both clouds), and the
  runner counted a failed model call as a defence (fixed). A mutation run whose copies of the repository had failed gave a false 100%;
  repeated in a container, it found untested rules, which now have 16 tests.
- 2026-12-26: the sanitizer finding of activity 7, fixed in a pull request of its own (decision of Manuel, because it changes week 17's code and
  both clouds). The pattern that recognized "assistant:" had no Spanish form. Offline, at $0: 0 of the 84 golden tasks affected before and after,
  the held-out set unchanged, and 20 of week 21's 609 recorded cases differ (12 notes now removed, 8 with another reason) with no change of
  outcome. Week 21's reference and its pin were regenerated on purpose.
- 2026-12-26: activity 8, Azure on paper, in [`resultados/azure.md`](resultados/azure.md). The design is a Terraform module that is validated and
  tested offline and never applied, in West US 3: Microsoft's region table no longer lists the small database tier in East US 2. It costs about
  90 USD a month at rest, calculated. Decisions (Manuel): the live guardrail check, on two free-tier resources that Manuel created and
  deleted, and one Semgrep exception. Prompt Shields alone detected 9 of the 18 attacks when tool results go as documents, and 6 when everything
  goes as the user's prompt; it flagged none of the 12 harmless texts. The RFC is not detected. For activity 9: the Azure figures are priced, not
  measured.
- 2026-12-27: activity 9, the cost, in [`resultados/cotizacion_multinube.md`](resultados/cotizacion_multinube.md). Quote v5 prices the three clouds
  with one model, in a new module that reuses week 19's. The Google Cloud bill, read by Manuel, is 27.49 MXN after savings: 3.6% over the figure
  written before reading it. Before savings it is 26.7% over, all of it from Cloud Run, billed while idle because the module did not set
  `cpu_idle`. The module is fixed and was not deployed again. Azure's cost at rest is corrected to 93.51 USD a month (two public IPs, not one).
  Decisions (Manuel): quote v5 outside week 19's code, two columns of hours, and the recommendation per cloud.
- 2026-12-27: activity 10, the close: [`README.md`](README.md), [`resultados/cierre.md`](resultados/cierre.md), ten rows in the exam table and
  criterion 22, met with notes. CI now scans the dependencies of the four images. Decisions (Manuel): the status of the criterion, the scan, and
  deleting the `semana22` budget after the merge.
