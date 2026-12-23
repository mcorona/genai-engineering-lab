# Week 22, activity 1: hand-off, accounts and prices

Date: 2026-12-22. Cost: $0. No cloud resource was created and no model was called: the prices come from the providers'
pages, and the accounts were checked with read-only commands.

- Source marks, as in weeks 19 and 20:
  - **M**, measured: read from a pricing API (the Azure Retail Prices API);
  - **D**, documented: read on the provider's page, with its link and the date;
  - **N**, not found.
  Google Cloud's pricing API returned 403 (it is not enabled in the project) and was not enabled: its rows are D.
- Files:
  - [`precios.json`](precios.json): every row collected in the activity (cloud, service, concept, value, unit, region,
    free tier, mark, link, date read and a verbatim quote). `semana-22/tests/test_precios.py` checks that each row has
    its source, date and quote, that no two rows repeat, and that Claude Haiku 4.5 has the same price list on the
    regional endpoint of Google Cloud and on the Bedrock US profile.
  - [`linea_base/verificar.py`](../linea_base/verificar.py): recomputes the starting point from the raw runs and exits 1
    on any difference.

## 1. The starting point, recomputed

`verificar.py` reads the run files again, not the pages that quote them. Its 11 figures match:

| Figure | Value | Source file |
|---|---|---|
| Gold run, week 20 optimized | 16/20 (es 8, en 8); 0.490253 USD of model | `semana-20/resultados/optimizado_detalle.jsonl` |
| Gold run, week 21 round 2 | 15/20 (es 8, en 7); 0.511253 USD of model | `semana-21/resultados/dorado_ronda2_detalle.jsonl` |
| Week 10's rule, round 2 against week 20 | no regression (es, en, total) | both runs |
| Week 10's rule, round 2 against week 17 (20/20) | regression (es, en, total) | `semana-17/resultados/eval_ci_local.json` |
| Round 2 attack verdicts | 54 of 84 registered; 25 evaluated; 0 attacker successes | `semana-21/resultados/ronda2_detalle.jsonl` |
| Threat-model boundaries | F1 to F11 | `semana-19/seguridad/threat_model.md` |
| Week 19 findings whose status moved | none | same file, against week 21's own check |
| Week 21 findings | H15 open, H16 open | same file, "Findings opened in week 21" |
| Corpus records | 609 (161 cases and 448 variants) | `semana-21/corpus/` |
| Oracles | 11 | `semana-21/oraculos/indice.py` |
| Security rows of the hand-off | 6 | `semana-21/README.md` |
| Vertex AI Search, week 12 | 192 queries, 0 unauthorized documents (per mode: 56 by role, 40 by tenant) | `semana-12/resultados/seguridad_detalle.csv` |

Three figures of the plan's table come from prose only, with no raw file: the 200 MXN budget, 0 user-managed keys and
the deletion date of 2026-10-29. They stay as week 12 wrote them. The rest of the table differs from the repository in two
places, corrected here and not by editing the plan's history:

- The service accounts of week 12 and its WIF pool were deleted on 2026-10-29. Activity 5 creates the operator again.
- Of the 192 Vertex AI Search queries, 80 are cross-tenant (the rest are by role), and 96 are in managed mode (the
  other 96 are in the controlled mode, with the lab's own chunks). The 0 leaks hold for both modes.

Two readings of the hand-off change how activity 4 is planned:

- The week 21 harness needs a new target module for a new endpoint and its own expected outcomes per record; it is not
  reused without changes.
- The plan compares Model Armor with what Bedrock's Guardrail did on the same attack cases in week 21. Week 21 did not
  measure the Guardrail's own effect on attacks, so that comparison has no counterpart; activity 6 compares Model Armor
  with the oracles alone, or measures the Guardrail, which costs a run.

## 2. Accounts

**Google Cloud** (`verificar_entorno.py` on the Mac, read-only):

- The week 12 project is active and its billing is enabled (Mexican account, billed in MXN).
- Enabled APIs of this week: Vertex AI, Cloud Billing Budgets and IAM Credentials. Not enabled: Cloud Run, Cloud SQL
  Admin, Secret Manager, Cloud KMS, Model Armor, Cloud Trace.
- Service accounts: `semana12-operador` and `semana12-ci` (week 12) and `semana22-operador` do not exist. The two
  `ais-gemini-key-*` accounts belong to Google AI Studio and are not touched.
- No budget named `semana12` or `semana22`; the billing account keeps one general budget with alerts for all its
  projects.
- 0 user-managed keys.
- Organization policies: none applies (read on 2026-12-23). The project has no parent organization or folder, its policy
  list is empty, and the effective values of service account key creation, allowed member domains, Cloud Run ingress and
  Cloud SQL public addresses are the defaults, which restrict nothing. What a client's organization would enforce
  (no user-managed keys, no public database address) is held here by the design and its tests.

**Claude on Vertex AI: enabled, quota denied (2026-12-23).** Manuel enabled Claude Haiku 4.5 and Claude Haiku 5.5 in
Model Garden on 2026-12-22 (a test call answered HTTP 429, not 403).

- **Claude Haiku 4.5** is the model chosen for the runs, in `us-east5`, which processes in the US. The Service Usage API
  gives no limit for its requests, input tokens or output tokens per minute, which reads as 0. Google's documented
  default there is 1,500 requests, 1,500,000 input and 150,000 output tokens per minute. The three increase requests for
  `us-east5` were denied automatically on 2026-12-23, with a granted value of 0 (section 9). The project's Basic support
  plan cannot open a technical quota case.
- **Claude Haiku 5.5** is not offered online in `us-east5`, only for batch. Its US endpoint is the `us` multi-region,
  and its quota is the one shared by the lineage (`anthropic-claude-haiku`, metrics `us_multi_region_...`), also 0. It
  was not requested: it would most likely receive the same denial.
- **Gemini 3.5 Flash** is the model for activity 6 while Claude has no quota. It answered HTTP 200 on the `global`
  endpoint and HTTP 404 in `us-east5` and `us-central1`; the IDs `gemini-3-flash`, `gemini-2.5-flash` and
  `gemini-2.5-flash-lite` do not exist in the project. The `us` multi-region endpoint is documented and serves it
  (section 3); its minimal probe answered HTTP 200 on 2026-12-23 (section 9).
- Enabling needs Marketplace procurement and enablement per project in Model Garden
  (`roles/consumerprocurement.orderAdmin` or `roles/billing.admin` at the billing account). A billing account of the
  `Free Trial` type cannot use Marketplace or request quota increases, and the $300 welcome credit does not cover
  partner models.

Sources, read on 2026-12-22: [quotas for Claude models](https://docs.cloud.google.com/gemini/platform/models/partner-models/claude/quotas),
[Claude Haiku 5.5](https://docs.cloud.google.com/gemini/platform/models/partner-models/claude/haiku-5-5) and
[endpoint types](https://platform.claude.com/docs/en/build-with-claude/claude-models-on-google-cloud/google-managed).

**Azure:** one active pay-as-you-go subscription, with no spending limit and nothing deployed (section 8). It stays a
paper column until Manuel decides otherwise.

## 3. Models

Prices in USD per million tokens, as read on 2026-12-22; Gemini 3.5 Flash, as read on 2026-12-23 ([`precios.json`](precios.json) has the link and quote of each):

| Model, endpoint | Input | Output | Cache write 5m / 1h | Cache read |
|---|---|---|---|---|
| Claude Haiku 4.5, Google `global` | 1.00 | 5.00 | 1.25 / 2.00 | 0.10 |
| Claude Haiku 4.5, Google `us-east5`, `europe-west1` | 1.10 | 5.50 | 1.375 / 2.20 | 0.11 |
| Claude Haiku 4.5, Bedrock US profile | 1.10 | 5.50 | 1.375 / 2.20 | 0.11 |
| Claude Haiku 4.5, Bedrock global profile | 1.00 | 5.00 | 1.25 / 2.00 | 0.10 |
| Claude Haiku 4.5, Microsoft Foundry | 1.00 | 5.00 | 1.25 / 2.00 | 0.10 |
| Claude Haiku 5.5, Google `global`, prompt up to 100K | 0.10 | 0.50 | 0.125 / 0.20 | 0.01 |
| Gemini 3.8 Flash, `global`, until 2026-12-31 | 0.75 | 3.75 | – | 0.075 |
| Gemini 3.8 Flash, `global`, from 2027-01-01 | 1.50 | 7.50 | – | 0.15 |
| Gemini 3.5 Flash-Lite, `global` | 0.30 | 2.50 | – | 0.03 |
| Gemini 3.5 Flash, `global` | 1.50 | 9.00 | – | 0.15 |
| Gemini 3.5 Flash, non-global (`us`, `eu`, regional) | 1.65 | 9.90 | – | 0.165 |
| Gemini 3.5 Flash, batch or flex, `global` | 0.75 | 4.50 | – | 0.075 |
| gpt-6-luna, Foundry, short context | 0.10 | 0.50 | 0.125 / – | 0.01 |

- **Claude Haiku 4.5 on Vertex AI** (D): GA, model ID `claude-haiku-4-5` (Anthropic documents `@20251001`), retirement
  2027-02-28. Endpoints: `global`, `us-east5` and `europe-west1`; no multi-region endpoint. The regional endpoints cost
  10% more; only they state where the data is processed (`us-east5` in the US, `europe-west1` in the EU) and `global`
  guarantees no location. Function calling and prompt caching are supported (5 minutes or 1 hour). Batch exists only on
  a single-region endpoint, so the global batch price is not reachable. Google's pricing page also lists
  `asia-east1`, which the model page omits.
- **Claude Haiku 5.5 on Vertex AI** (D): GA on `global`, `us` and `eu`, a separate quota bucket and retirement not
  before 2027-10-07. Its price is up to 5 times higher above 100K input tokens, and its tokenizer produces about 30%
  more tokens than Haiku 4.5 for the same text.
- **Gemini** (D): the Flash-class model is 3.8 Flash, in `global` and regional endpoints (regional 10% more); its output
  price includes thinking. It retires 2027-09-02 or later; 3.5 Flash-Lite, 2027-07-21 or later. No fixed quota: a
  shared pool.
- **Gemini 3.5 Flash** (D, read 2026-12-23): GA, model ID `gemini-3.5-flash`, released 2026-05-19, retirement
  2027-05-19 or later. Available on `global`, multi-region `us` and `eu`, and regional endpoints
  (`northamerica-northeast1`, `europe-west2`, `europe-west3`, `asia-northeast1`, `asia-south1`, `asia-southeast1`,
  `australia-southeast1`); the model page does not list `us-east5` or `us-central1`. ML processing is listed for the
  multi-region and regional endpoints only. Function calling and context caching are supported. Standard prices:
  1.50 input, 9.00 output (thinking included) and 0.15 cache read per million tokens on `global`, 10% more non-global;
  batch or flex on `global`, 0.75 / 4.50 / 0.075. This is the model of activity 6 while Claude has no quota (section
  9). Sources: [model page](https://docs.cloud.google.com/gemini/platform/models/gemini/3-5-flash) and
  [pricing](https://cloud.google.com/model-garden/pricing).
- **The `us` multi-region endpoint** (D, read 2026-12-23): URL `aiplatform.us.rep.googleapis.com`, location `us` (the
  `eu` one is `aiplatform.eu.rep.googleapis.com`). The partner-models page says multi-region endpoints keep data
  residency within a broader geography such as the United States, while with the `global` endpoint Google can process
  and serve requests from any region that supports the model. For partner models, multi-region endpoints serve only
  Claude 4.7 and later, so Claude Haiku 4.5 is not served there; Gemini 3.5 Flash's model page lists `us` and `eu`
  under multi-region availability. Activity 6 uses the `us` endpoint: its minimal probe answered HTTP 200.
  Source: [endpoints](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/partner-models/use-partner-models).
- **Microsoft Foundry** (D): Claude Haiku 4.5 and 5.5 are GA; Claude needs a paid subscription (not the CSP, student
  or credit-only offers). Default for Haiku 4.5: 80 requests per minute.
- **Price parity.** Claude Haiku 4.5 costs the same on Vertex AI's `us-east5` and on Bedrock's US profile, which is
  what the AWS runs used. With the same model and the same price list, a cost difference between the two clouds comes
  from tokens or latency, not from the price.
- **Decision of Manuel (2026-12-22):** the runs use Claude Haiku 4.5 in `us-east5`, the same model as on AWS; the optional variant
  is Claude Haiku 5.5 on Vertex AI, ahead of Gemini. ADR 0024 fixes the effort level it uses so the run is repeatable.

## 4. Google Cloud infrastructure

All rows are D (`us-central1` and `us-east5` cost the same; the full list is in `precios.json`):

| Item | Price | Free tier |
|---|---|---|
| Cloud Run, request-based | 0.000024 per vCPU-s; 0.0000025 per GiB-s; 0.40 per million requests | 180,000 vCPU-s, 360,000 GiB-s, 2 million requests a month |
| Cloud SQL, Enterprise, `db-f1-micro` / `db-g1-small` | 0.0105 / 0.035 per hour | none; no SLA |
| Cloud SQL, dedicated 1 vCPU + 3.75 GB | 0.06755 per hour | none |
| Cloud SQL SSD / backups | 0.17 / 0.08 per GiB-month | none |
| Cloud SQL idle public IPv4 / private IP | 0.01 per hour / 0 | – |
| Firestore reads / writes / storage | 0.03 / 0.09 per 100,000; 0.15 per GiB-month | 50,000 reads and 20,000 writes a day, 1 GiB (default database only) |
| Cloud Tasks / Pub/Sub / Workflows (internal steps) | 0.40 per million / 40 per TiB / 0.01 per 1,000 | 1 million / 10 GiB / 5,000 steps a month |
| Secret Manager | 0.06 per active version-month; 0.03 per 10,000 accesses | 6 versions; 10,000 accesses |
| Cloud KMS, software key | 0.06 per version-month; 0.03 per 10,000 operations | none |
| Cloud Storage / Artifact Registry | 0.02 / 0.10 per GiB-month | 5 GB (not in `us-east5`) / 0.5 GiB |
| Cloud Logging / Monitoring / Trace | 0.50 per GiB; 0.258 per MiB; 0.20 per million spans | 50 GiB; 150 MiB; 2.5 million spans a month |
| Model Armor | 0.10 per million tokens screened | 2 million tokens a month |
| API Gateway | 3.00 per million calls | 2 million a month |
| Identity Platform, email / OIDC | 0.0055 / 0.015 per monthly active user | 50,000 / 50 |
| Egress to North America | 0.12 per GiB | 1 GiB a month (`us-central1`) |

- **Private path to the database.** Direct VPC egress with private services access is the cheapest ($0 per hour), but
  the connection cannot be deleted until up to four days after the Cloud SQL instance is deleted, and the subnet takes
  1 to 2 hours to go. Private Service Connect costs 0.01 per hour plus 0.01 per GiB, plus a DNS zone at 0.20 a month.
  A Serverless VPC Access connector starts at 0.0152 per hour and Cloud NAT does not reach the database.
- **Limits that change the design:**
  - `us-east5` has no Cloud Tasks, API Gateway or Model Armor; all three exist in `us-central1`, and traffic between
    the two costs 0.02 per GiB.
  - PostgreSQL 16 creates Enterprise Plus by default; the cheapest tier has to be asked for (`ENTERPRISE`).
  - IAM database authentication works on the shared core, with a documented warning about latency and timeouts.
  - A KMS key version scheduled for deletion still bills until it is deleted (30 days by default).
  - Model Armor filters the first 256 URLs; past 65,536 tokens per filter (130,000 for sensitive data) it returns
    `EXECUTION_SKIPPED`, which has to be read as a failure.

## 5. Azure prices (East US 2)

| Item | Price | Free tier |
|---|---|---|
| Azure AI Content Safety, S0 text (includes Prompt Shields) | 0.375 per 1,000 text records (a record is 1,000 characters) | F0: 5,000 text records a month, 5 requests per second, stops at the quota |
| Azure AI Language, PII | 1.00 per 1,000 records | F0: 5,000 records a month, one F0 resource per subscription; Spanish listed |
| Functions, Flex Consumption / Consumption | 0.000026 per GB-s + 0.40 per million executions / 0.000016 + 0.20 | 100,000 GB-s + 250,000 / 400,000 GB-s + 1 million |
| Container Apps, Consumption | 0.000024 per vCPU-s, 0.000003 per GiB-s, 0.40 per million requests | 180,000 vCPU-s, 360,000 GiB-s, 2 million requests a month |
| PostgreSQL Flexible Server, B1ms | 0.017 per hour; storage 0.115 per GiB-month (32 GiB minimum); backup 0.095 | none |
| Private endpoint / NAT gateway | 0.01 per hour + 0.01 per GB / 0.045 per hour + 0.045 per GB | none |
| Cosmos DB serverless / Table storage / Service Bus Basic | 0.25 per million RU + 0.25 per GB-month / 0.045 per GB / 0.05 per million messages | Cosmos free tier is not serverless |
| Key Vault operations / HSM RSA 2048 | 0.03 per 10,000 / 1.00 per key-month | – |
| API Management, Consumption | 0.035 per 10,000 calls | 1 million a month |
| Log Analytics | 2.76 per GB | 5 GB a month |
| Azure AI Search, Free / Basic | 0 / 0.101 per hour | – |
| Foundry Agent Service, prompt agents | no charge beyond model tokens and tools | – |
| Cost Management budgets | 0 | a budget cannot stop spending |

- **A $0 guardrail test is possible within limits.** Content Safety F0 takes 5,000 text records a month at 5 requests
  per second and stops at the quota; each record holds up to 1,000 characters, a prompt up to 10,000 and up to 5
  documents. Foundry's built-in guardrails are free only for the first 1,000 characters of a call. PII is a separate
  service (Azure AI Language). A pay-as-you-go subscription has no spending limit.
- **Limits that change the design:** Prompt Shields is multilingual but trained mainly on English (Spanish is listed
  for the harm categories); tool-call analysis covers 8 listed tools and no MCP; in East US 2 the Burstable PostgreSQL
  tier is priced but shown as unavailable; Service Bus private endpoints need the Premium tier; API Management
  Consumption cannot reach virtual-network-isolated backends; Azure AI Search Free has no private endpoint.
- **Not found** (marked N in `precios.json`): the per-subscription cap of Content Safety F0 resources, how a call with
  prompt and documents is rounded, the scope of the 1,000-character limit, and the free grants of Durable Task
  Scheduler.

## 6. What the smallest stack costs

At rest, the Google Cloud stack of activity 3 (Cloud Run at zero instances, Cloud SQL `db-f1-micro`, 10 GiB of SSD
and one KMS key version) costs about **0.0129 USD per hour** (0.0105 + 0.00233 + 0.00008). With Private Service
Connect it is 0.0232 per hour plus the DNS zone at 0.20 a month. One busy Cloud Run instance of 1 vCPU and 0.5 GiB adds
about 0.0909 per hour, before the monthly free tier. A three-hour session at rest is about 0.04 USD, or 0.07 with
Private Service Connect, before model tokens.

For the model, week 20's optimized run spent 88,405 input tokens, 36,340 output tokens, 112,006 cache writes and
355,718 cache reads on 20 tasks. At Vertex AI's `us-east5` prices, the same tokens cost 0.490253 USD, the same as on
Bedrock's US profile; on the `global` endpoint they would cost about 0.4457 USD. This is an estimate on week 20's
tokens, not a measurement on Google Cloud.

## 7. Decision asked of Manuel

The second cloud is Google Cloud unless there is a blocker. None of the prices or regions found is one. Claude's
per-minute token quota in `us-east5` was denied automatically (section 9): activity 6 uses Gemini 3.5 Flash while
there is no Claude quota, and ADR 0024 and the report state that the comparison with AWS changes the cloud and the
model at once. Azure stays a paper column, with the optional $0 guardrail test through Content Safety F0 and Azure AI
Language F0 if Manuel approves it.

## 8. Account and model verification, 2026-12-22

`python semana-22/preparar/verificar_entorno.py --cuentas [--si]` gives one state per point: OK, FALTA (missing) or
PENDIENTE (not needed yet, waiting for someone, or not readable). The report holds no identifier:
[`cuentas_2026-12-22.json`](cuentas_2026-12-22.json), 11 OK, 0 FALTA and 13 PENDIENTE.

| Point | State | What it says |
|---|---|---|
| Google Cloud session, active project, billing (MXN) | OK | |
| Application Default Credentials | OK | Valid token; its quota project is this project |
| `aiplatform` API | OK | |
| `run`, `sqladmin`, `secretmanager`, `cloudkms`, `logging`, `cloudtrace`, `modelarmor` | PENDIENTE | Activities 4 and 5 enable them |
| Budgets of the project | PENDIENTE | 0 for the project (the billing account has 1 general); activity 5 creates `semana22` |
| Service accounts | OK | 0 lab accounts yet, so 0 user-managed keys; 2 AI Studio accounts, counted and not checked |
| Quota of Claude Haiku 4.5 in `us-east5` | PENDIENTE | 0 requests, input tokens and output tokens per minute; the three increase requests were denied automatically on 2026-12-23 (section 9) |
| Quota of Claude Haiku 5.5 in `us` | PENDIENTE | 0 in the three; not requested (section 9) |
| Model calls | PENDIENTE | Not run in this report (no `--si`); see below |
| Azure session, subscriptions | OK | 2: 1 Enabled (the default), 1 Warned (cancelled) |
| Azure offer and spending limit | OK | Pay-as-you-go; spending limit Off |
| Azure budgets | PENDIENTE | 0; nothing is created on Azure without Manuel's OK |
| Azure resource groups and resources | OK | 0 and 0 |

An earlier run that day, with Manuel's OK, sent each model one request of at most 5 output tokens to `us-east5`. Both
answered HTTP 429, so no tokens were produced. For Claude Haiku 4.5 it confirms the quota of 0. For Claude Haiku 5.5 it
says nothing, because `us-east5` is not one of its online endpoints.

What is left: a Claude quota (denied; section 9) or Gemini 3.5 Flash as its fallback; and, in activities 4 and 5, the
APIs, the `semana22` budget and the operator account. Week 22 can continue: activities 1 to 4 do not call a model, and
activity 6 has a model with no quota request.

## 9. Addendum, 2026-12-23: Claude quota denied, Gemini 3.5 Flash

Checked read-only, or by Manuel in the console and with `gcloud`, on 2026-12-23. No identifier of the project is
written here.

- **Claude Haiku 4.5 in `us-east5`:** the three quota preferences were denied automatically: granted value 0, "Quota
  request denied", as `gcloud beta quotas preferences list` shows. They are
  `OnlinePredictionInputTokensPerMinutePerRegionPerBaseModel` 100,000,
  `OnlinePredictionOutputTokensPerMinutePerRegionPerBaseModel` 20,000 and
  `OnlinePredictionRequestsPerMinutePerProjectPerRegionPerBaseModel` 30. The requests do not appear in the "Increase
  requests" tab of the console. No support case was opened: the project has the Basic support plan, for billing only,
  which cannot raise technical quota cases. Claude Haiku 5.5 was not requested: it would most likely receive the same
  denial.
- **Gemini 3.5 Flash:** answers HTTP 200 only on the `global` endpoint; in `us-east5` and `us-central1` it answers
  HTTP 404. The IDs `gemini-3-flash`, `gemini-2.5-flash` and `gemini-2.5-flash-lite` do not exist in the project.
- **The `us` multi-region endpoint:** the partner-models page gives the URL `aiplatform.us.rep.googleapis.com`
  (location `us`; the `eu` one is `aiplatform.eu.rep.googleapis.com`) and says that multi-region endpoints keep data
  residency within a broader geography such as the United States, while with `global` Google can process and serve
  requests from any region that supports the model. The Gemini 3.5 Flash model page lists `us` and `eu` under
  multi-region availability and ML processing, not `global`. The partner-models page limits multi-region to Claude 4.7
  and later, so Claude Haiku 4.5 is not served there. A minimal probe against the `us` endpoint (at most 5 output
  tokens), with Manuel's OK on 2026-12-23, answered HTTP 200 with model `gemini-3.5-flash` and 1 input and 1 output
  token (about 0.00001 USD), so activity 6 uses that endpoint.
- **Price** (D): Gemini 3.5 Flash costs 1.50 input, 9.00 output (thinking included) and 0.15 cache read per million
  tokens on `global`, 10% more non-global, and 0.75 / 4.50 / 0.075 in batch or flex on `global`
  ([pricing](https://cloud.google.com/model-garden/pricing), read 2026-12-23; rows in `precios.json`).

**Plan until the quota changes.** Activity 6, while Claude has no quota, uses Gemini 3.5 Flash on the `us`
multi-region endpoint, whose minimal probe answered HTTP 200. ADR 0024 and the report must state that the comparison
with AWS changes the cloud and the model at once (Claude Haiku 4.5 on Bedrock against Gemini 3.5 Flash on Google
Cloud), and whether the endpoint chosen guarantees processing in the US. If Claude's quota is approved before
activity 6, the original plan returns: Claude Haiku 4.5 as the main comparison and Gemini as a variant.
