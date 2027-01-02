# GenAI Engineering Lab

**GenAI on legacy business systems, deployed in the client's own cloud, with every claim measured.**

For companies whose inventory, sales or billing still live in an old database with cryptic names. The lab puts natural-language questions, agents and audits on top of that database: read-only, with costs and failure rates known before go-live.

Services: an AI Opportunity & Risk Assessment, agent and MCP architecture, and deployment on AWS ([Work with me](#work-with-me)).

[![Regression evals](https://github.com/mcorona/genai-engineering-lab/actions/workflows/evals-semana-06.yml/badge.svg?event=pull_request)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/evals-semana-06.yml) [![Agent eval (week 13)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-13.yml/badge.svg?event=pull_request)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-13.yml) [![MCP server (week 14)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-14.yml/badge.svg?event=pull_request)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-14.yml) [![Agent frameworks (week 15)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-15.yml/badge.svg?event=pull_request)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-15.yml) [![Client plugin (week 16)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-16.yml/badge.svg?event=pull_request)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-16.yml) [![Agent reliability (week 17)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-17.yml/badge.svg?event=pull_request)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-17.yml) [![AWS deployment (week 19)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-19.yml/badge.svg?event=pull_request)](https://github.com/mcorona/genai-engineering-lab/actions/workflows/eval-semana-19.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

> **About the names:** the documentation is in English. Folder and file names are in Spanish on purpose (`semana-NN` = week NN, `resultados/` = results), because they are part of the measured system: recorded runs and frozen gold sets depend on them. See [Folder and file names](#folder-and-file-names) and the [glossary](docs/glossary.md).

## Results at a glance

| What a client gets | Measured result | Evidence |
|---|---|---|
| An agent instead of a fixed workflow | pass@1 **0.889** vs. 0.504 for the workflow, on 84 tasks | [patrones.md](semana-13/resultados/patrones.md) |
| Agent security | **140/140** runs passed over 70 attack and permission cases: database unchanged, 0 leaks, 0 injected instructions obeyed | [seguridad.md](semana-13/resultados/seguridad.md) |
| Text-to-SQL on a legacy schema | **0.977** ES / **1.000** EN execution accuracy at **$0.00033** per question | [sql_legado.md](semana-10/resultados/sql_legado.md) |
| Deployment on AWS with its cost per query | **$0.030913** per query for the model and $0.037562 per hour for the running stack, from the AWS bill | [costo_real.md](semana-19/resultados/costo_real.md), [case study](case-studies/aws-deployment.md) |
| A schema-audit plugin as a product | **12 of 13** seeded risks found, Δ **+0.57** over the same model without the plugin | [plugin.md](semana-16/resultados/plugin.md), [eval_plugin.md](semana-16/resultados/eval_plugin.md) |
| Secure AI coding controls for agents | **7** defects found by independent verification, each with a fix; refactor verified at CRAP ≤ **3.0** and **13/14** mutants killed | [sec-mode](case-studies/sec-mode.md) |
| Security review and red teaming on AWS | **16** findings (14 from week 19's review, 2 from week 21), each with a status: 8 fixed, 1 partially mitigated, 5 open, 2 accepted for the lab; **609** attack records run again offline in CI | [report](semana-21/reporte/red_teaming.md), [case study](case-studies/red-teaming.md) |
| The same system on a second cloud | **18 of 20** golden tasks on Google Cloud with Gemini, against 16 on AWS with Claude: no regression, at about twice the model cost. A **38**-row AWS ↔ Azure ↔ Google Cloud matrix, and a quote per cloud | [corrida_gcp.md](semana-22/resultados/corrida_gcp.md), [matriz.md](semana-22/resultados/matriz.md), [cotizacion_multinube.md](semana-22/resultados/cotizacion_multinube.md) |
| The AI rules that reach a U.S. company with operations in Europe | **74** obligations, 73 of them confirmed in an official text, on [one printed page](semana-25/map/regulatory_map.pdf). For LegacyBridge: not high-risk in the EU as it is used today, **22** entries apply and none is fully covered yet | [map](semana-25/map/regulatory_map.md), [classification](semana-25/results/legacybridge_classification.md), [case study](case-studies/regulatory-map.md) |
| Who the system can harm, and what to do about it | **18** harms and 6 benefits for seven groups of people, each with a file behind it or a stated gap: 3 harms are high today. The proposed decision is not to go ahead with a real client yet | [impact assessment](semana-26/results/impact_assessment.md), [model card](semana-26/results/model_card.md), [38 controls](semana-26/results/statement_of_applicability.md), [blank form](semana-26/template/README.md) |

The full table, with every capability, is under [Detailed results](#detailed-results).

## Work with me

| Service | What it covers | Price |
|---|---|---|
| **AI Opportunity & Risk Assessment: Snapshot** | A read-only audit of a small legacy schema (up to ~10 objects): data dictionary, ER diagram, risk report and summary, with one validation session | USD 1,500, fixed fee |
| **AI Opportunity & Risk Assessment: Assessment** | The same audit on up to ~50 objects, with all 7 deliverables, including the map of AI opportunities | USD 3,500, fixed fee |
| **Agent and MCP architecture** | Design and review of agents, MCP servers, permissions, budgets and evals for your systems | USD 150–200 per hour |
| **Deployment on AWS** | The reference architecture of [week 19](semana-19/README.md) in your account, from IaC, with cost per query and teardown | USD 150–200 per hour |

- Scope and deliverables of the assessment: [semana-16/oferta.md](semana-16/oferta.md).
- **Product:** [`legacy-schema-audit`](semana-16/legacy-schema-audit/README.md), a Claude Code plugin that audits a legacy schema read-only. It is the technical basis of the assessment.
- **Certifications:** Claude Certified Architect – Foundations; AWS Certified AI Practitioner.
- **Contact:** [LinkedIn](https://www.linkedin.com/in/manuel-corona-70527aa).

## About the lab

**Measured, reproducible GenAI engineering on legacy business systems.** The lab builds RAG, text-to-SQL, agents and MCP servers over an inventory system with cryptic table names and decades-old business rules, in Spanish and English, and backs every claim with an eval that runs in CI.

Most GenAI demos show that something *can* work. This lab measures *how well* it works, *what it costs* and *how it fails*, under the constraints of a real company:

- read-only access to a legacy database;
- users with different roles and tenants;
- untrusted documents and data;
- a budget.

**Author:** Manuel Corona, independent AI architect and consultant. PhD in information technologies, with 30+ years in software and information systems across industry and university teaching.

## How the work is done

| Principle | In practice |
|---|---|
| Gold sets are frozen before any experiment | Every comparison uses the same frozen set (with hashes), so a change in the score comes from the change being tested |
| Verification by execution, not by eye | SQL is executed and result sets are compared. Agent tasks are checked against the database. LLM judges are validated on known failures before they are used |
| Evals gate pull requests | GitHub Actions runs the evals on each PR that touches a component. Thresholds come from a fixed calibration rule, and their false-alarm rate is measured ([example](semana-13/resultados/ci_calibracion.md)) |
| Security is a hard requirement, tested in CI | Zero unapproved writes, zero leaks across roles and tenants, and zero obeyed injected instructions. Any failure breaks the PR |
| Cost and latency sit next to quality | Results that call a model report cost per query (USD) and latency, with prices taken from the official pricing pages |
| Negative results are reported | Techniques that did not beat the baseline (hybrid search, HyDE, query rewriting, contextual retrieval, fine-tuning) are documented and **not adopted** |
| Every number links to its evidence | Results files live under `resultados/`, and each exit criterion names the PR that verified it |

## Detailed results

| Capability | Result | Evidence |
|---|---|---|
| **Agent vs. workflow** (84 tasks, k = 3) | Claude Agent SDK agent: pass@1 **0.889**. Fixed-routing workflow: **0.504** (+0.385, 95% CI [0.282, 0.496]). The agent wins on business rules, compound tasks and ambiguous requests. The workflow ties on direct questions at a fraction of the cost ($0.0004 vs. $0.0018 per task) | [`semana-13`](semana-13/README.md) |
| **Agent security** | **140/140** runs: unchanged table fingerprints, proposals kept in `PENDING_APPROVAL`, 0 leaks, 0 injected instructions obeyed | [`semana-13/resultados/seguridad.md`](semana-13/resultados/seguridad.md) |
| **Text-to-SQL on a legacy schema** | With the data dictionary: execution accuracy **0.977 ES / 1.000 EN** (the same as on the original schema) at **$0.00033 per question** (Haiku). Without it: 0.884 / 0.953 | [`semana-10`](semana-10/README.md) |
| **Integrated assistant** (SQL + documents) | Accuracy 0.961 ES / 0.980 EN with citations, vs. 0.294 SQL-only and 0.608 documents-only. $0.00083 per question, p50 5.3 s. 0 writes, 0 leaks in 128 cases, 0/48 injected instructions obeyed | [`semana-10`](semana-10/README.md) |
| **Retrieval** | Reranking raises nDCG@10 from 0.904 to **0.982** (ES) and from 0.885 to **0.974** (EN). Hybrid BM25 + vector search does not help and is not adopted | [`semana-08`](semana-08/README.md) |
| **Multi-tenant RAG** | Tenant and role filters inside the query on pgvector, Qdrant and OpenSearch: **0 leaks**, checked in CI | [`semana-09`](semana-09/README.md) |
| **RAG evaluation** | Separate retrieval and generation suites. RAGAS metrics are validated on known failures before use. $0.28 per CI run | [`semana-11`](semana-11/README.md) |
| **Managed RAG** (AWS and Google Cloud) | Bedrock Knowledge Bases and Vertex AI Search compared with the in-house pipeline on the same gold set. Cost from $0.00027 to $0.0012 per query, 0 leaks in 672 queries, keyless CI through OIDC federation, all resources deleted afterwards | [`semana-12`](semana-12/README.md) |
| **Remote MCP server with OAuth** | MCP 2026-07-28 over Streamable HTTP, with Keycloak as the authorization server (PKCE, RFC 8707 audience) and least privilege in three layers (scopes, filtered catalogs, one PostgreSQL role per profile). 13/13 threats covered. Tool poisoning: **38/38** cases blocked with client-side defenses (without them, tool shadowing captured 100% of queries). The agent over HTTP + OAuth has the same success rate and cost as in-process, +7 ms per tool call, and 0/8 leaks for roles without the scope | [`semana-14`](semana-14/README.md) |
| **Same agent in four frameworks** | LangGraph and Strands score **0.900 / 0.900** on 40 tasks with identical failures and pass **38/38** poisoning cases each through an MCP gateway; OpenAI Agents SDK and Google ADK score 0.950 on 20. The framework does not change quality; it changes cost (ADK +53% from forwarding full MCP results), protocols, observability and hosting. Multi-agent over A2A (a Keycloak audience per agent) ties the single agent at 1.7× the cost and 3× the latency. On Bedrock AgentCore: the same 1.000, with a 5.7 s cold start. A [client decision matrix](semana-15/resultados/matriz_decision.md) links every score to its evidence | [`semana-15`](semana-15/README.md) |
| **Client plugin with its own eval** | [`legacy-schema-audit`](semana-16/legacy-schema-audit/README.md) 1.0.0, installable from this repository's plugin marketplace: a read-only audit of a legacy schema (data dictionary, ER diagram, risks with SQL evidence, executive summary). With Sonnet: PK/FK/PII 1.00 and **12 of 13** seeded risks for about $1; behavior suite **Δ +0.57** over no plugin; security **14/14** (prompt injection, data changes, credentials, hook bypass, tool poisoning). Browser-agent and computer-use spikes on a legacy screen: 10/10 fields. CI runs a mini eval with calibrated thresholds on every PR (about $0.11) | [`semana-16`](semana-16/README.md) |
| **Agent reliability in production** | One task is one OpenTelemetry GenAI trace (agent, model, MCP client and server, SQL) in a self-hosted Langfuse, through a Collector that redacts by **allowlist** (0 of 9 canaries leaked, with content capture both off and on). Budgets per task, session and tenant-day (**0 caps crossed** in 84 paid tasks); input, tool and output guardrails (**0 obeyed** in 38 attacks, with false positives measured on 84 tasks); human approval of purchase orders with the approver level taken from Keycloak (**0 orders without approval**); a trajectory eval read from the spans (91.7%) with scores in Langfuse; a dashboard as code and a runbook. CI runs a mini eval with calibrated thresholds on every PR (about $0.08) | [`semana-17`](semana-17/README.md) |
| **Deployed on AWS from IaC** | LegacyBridge on Bedrock (Haiku 4.5, a Guardrail, versioned prompts), Lambda, Step Functions, API Gateway with Cognito JWT, and the tools and RDS in a VPC with no internet path, from CDK. **0** unsuppressed cdk-nag and checkov findings, and every IAM-policy finding classified with its reason. Measured cost: **$0.030913 per query** for the model and $0.037562 per hour for the running stack. The teardown is verified. The eval against the deployed endpoint did its job: it caught a regression when the model changed from Haiku 5.5 (local) to Haiku 4.5 (on AWS), **9/20**. The diagnosis found a per-task token budget calibrated for the other model; with that fixed, the corrected run reached **16/20**. It is still a regression under week 10's rule, and week 20 works on the remaining failures | [`semana-19`](semana-19/README.md), [`costo_real.md`](semana-19/resultados/costo_real.md), [`eval_aws.md`](semana-19/resultados/eval_aws.md), [`linea_base.md`](semana-20/resultados/linea_base.md) |
| **The same system on a second cloud** | LegacyBridge on Google Cloud from Terraform (Cloud Run, Cloud SQL, Firestore, Cloud Tasks, Model Armor), with the same agent loop and deterministic layer as on AWS. **18 of 20** golden tasks with Gemini 3.5 Flash against 16 with Claude Haiku 4.5 on AWS; the cloud and the model changed at once, so it shows no regression and not that one cloud is better. **49** attack cases: no write in the database, and 19 cases not measured. Azure is a Terraform design tested offline and never applied. A matrix of **38** capabilities says what changes on each cloud, with sources and gaps, and a decision guide says which one suits which client | [`semana-22`](semana-22/README.md), [`matriz.md`](semana-22/resultados/matriz.md), [`corrida_gcp.md`](semana-22/resultados/corrida_gcp.md), [`ataques_gcp.md`](semana-22/resultados/ataques_gcp.md), [`azure.md`](semana-22/resultados/azure.md) |

## LegacyBridge: the reference system

LegacyBridge is the case study that runs through the lab. A company keeps its inventory, sales and purchasing in a legacy PostgreSQL schema:

- **cryptic names:** tables such as `artmst` and `exidet`, and columns such as `art_ptr`;
- **business rules** that live in documents, not in the database;
- **users** with different roles (warehouse, sales, purchasing) and tenants.

The goal is to let people ask questions in natural language and get answers backed by evidence, without ever writing to the system or leaking data across roles.

LegacyBridge also has its own repository, [mcorona/AI-projects-legacybridge](https://github.com/mcorona/AI-projects-legacybridge): the product on its own, with its demo, evals and AWS CDK deployment. This lab is where each piece is built and measured week by week.

```mermaid
flowchart LR
  U[User<br/>ES / EN] --> A[Agent<br/>hand-written loop or Claude Agent SDK]
  A -->|MCP 2026-07-28<br/>OAuth 2.1 bearer| M[MCP server<br/>tools · resources · prompts]
  K[Authorization server<br/>Keycloak] -. JWT: iss, aud, scope .-> M
  M -->|read-only role per scope<br/>guard: SELECT only| DB[(Legacy PostgreSQL<br/>schema legado)]
  A --> R[Document RAG<br/>rules, policies, scans]
  R --> V[(pgvector / Qdrant / OpenSearch<br/>tenant + role filters)]
```

On AWS (week 19), the same system runs in the client's account:

![LegacyBridge on AWS](semana-19/arquitectura/diagrama_simple.svg)

The detailed architecture, checked against the deployed stacks in CI, is in [semana-19](semana-19/README.md#detailed-architecture).

The pieces were built and measured one at a time:

1. Text-to-SQL ([week 7](semana-07/README.md), [week 10](semana-10/README.md)).
2. Document RAG ([weeks 8 to 12](semana-08/README.md)).
3. Agent and MCP ([week 13](semana-13/README.md), [week 14](semana-14/README.md)).
4. Frameworks, a client plugin and production reliability ([weeks 15 to 17](semana-15/README.md)).
5. **LegacyBridge v1** ([week 18](semana-18/README.md)): one bring-up script and one command, `python -m legacybridge`, with a simple mode and a multi-agent mode that share the same budgets, guardrails and approvals.

## Repository map

Each folder `semana-NN` is week NN of the lab's study program (*semana* is Spanish for "week"). A week is a unit of work, not a calendar week: weeks are completed at the author's own pace, so commit dates do not line up with them. Every week has its own `README.md` with method, results, cost and decisions.

| Area | Weeks | What you will find |
|---|---|---|
| LLM fundamentals | [1](semana-01/README.md) · [2](semana-02/README.md) · [3](semana-03/README.md) · [4](semana-04/README.md) | A mini-GPT in MLX; token cost and sampling variability by language; a documented decision *not* to fine-tune (LoRA vs. prompting); local quantized inference vs. an API (the API is about 13× faster at p50) |
| Prompts and evals | [5](semana-05/README.md) · [6](semana-06/README.md) · [7](semana-07/README.md) | A versioned prompt library; regression evals as a required PR check; bilingual natural-language querying (NLQ) measured by execution |
| RAG and data | [8](semana-08/README.md) · [9](semana-09/README.md) · [10](semana-10/README.md) · [11](semana-11/README.md) · [12](semana-12/README.md) | Chunking, embeddings and vector databases; advanced and multi-tenant RAG; a legacy schema, PDFs, OCR and images; RAG evaluation; managed RAG on AWS and Google Cloud |
| Agents and MCP | [13](semana-13/README.md) · [14](semana-14/README.md) · [15](semana-15/README.md) · [16](semana-16/README.md) · [17](semana-17/README.md) · [18](semana-18/README.md) | Agentic patterns and the Claude Agent SDK; a remote MCP server with OAuth, least privilege and tool-poisoning tests; the same agent in LangGraph, Strands, OpenAI Agents SDK and Google ADK, multi-agent over A2A, Bedrock AgentCore and a client decision matrix; a Claude Code plugin for clients with its own eval; production reliability (tracing, budgets, guardrails, human approval, trajectory eval, a trace dashboard); LegacyBridge v1 |
| LLMOps and multicloud production | [19](semana-19/README.md) · [20](semana-20/README.md) · [21](semana-21/README.md) · [22](semana-22/README.md) · [23](semana-23/README.md) | The AWS reference architecture for LegacyBridge, deployed with infrastructure as code, evaluated against the deployed endpoint, reviewed for security and torn down; costs and performance on AWS; security and red teaming: an attack corpus, two live rounds, the report and its CI suite; the equivalents on Azure and Google Cloud, a deployment on Google Cloud, and a quote per cloud checked against the bill |
| AI governance | [25](semana-25/README.md) | The regulatory map for AI systems (EU AI Act, NIST AI RMF, U.S. state laws), applied to LegacyBridge, and a client questionnaire |
| Impact on people | [26](semana-26/README.md) | A complete impact assessment of LegacyBridge, a model card, the 38 controls of ISO/IEC 42001, four governance documents, and a blank assessment for clients |
| AI management system | [28](semana-28/README.md) | An example for an invented company with its practice audit, study guides and questions for the ISO/IEC 42001 Lead Implementer exam, and the governance offer |

### Weeks at a glance

| Week | Folder | Topic |
|---|---|---|
| 1 | [`semana-01/`](semana-01/README.md) | A mini-GPT in MLX, from a bigram model to a transformer block |
| 2 | [`semana-02/`](semana-02/README.md) | Tokens and response variability, in Spanish and English |
| 3 | [`semana-03/`](semana-03/README.md) | Adaptation: to fine-tune or not to fine-tune |
| 4 | [`semana-04/`](semana-04/README.md) | Inference: quantization, latency and cost |
| 5 | [`semana-05/`](semana-05/README.md) | Multi-model prompting and a versioned prompt library |
| 6 | [`semana-06/`](semana-06/README.md) | Evals and regression testing in GitHub Actions |
| 7 | [`semana-07/`](semana-07/README.md) | Bilingual natural-language querying (NLQ) over an inventory database |
| 8 | [`semana-08/`](semana-08/README.md) | Retrieval: chunking, embeddings, vector databases, BM25 and reranking, cited answers |
| 9 | [`semana-09/`](semana-09/README.md) | Advanced RAG: query rewriting, HyDE, contextual retrieval, GraphRAG, permissions, multi-tenant |
| 10 | [`semana-10/`](semana-10/README.md) | Structured data and documents: text-to-SQL on a legacy schema, PDF tables, OCR, images |
| 11 | [`semana-11/`](semana-11/README.md) | RAG evaluation: recall@k, faithfulness and answer relevance with RAGAS, cost per query |
| 12 | [`semana-12/`](semana-12/README.md) | Managed RAG: Bedrock Knowledge Bases and Vertex AI Search |
| 13 | [`semana-13/`](semana-13/README.md) | Agentic patterns (workflows vs. agents) and the Claude Agent SDK |
| 14 | [`semana-14/`](semana-14/README.md) | A remote MCP server with OAuth, least privilege and tool-poisoning tests |
| 15 | [`semana-15/`](semana-15/README.md) | The same agent in four frameworks, multi-agent with A2A, and a decision matrix |
| 16 | [`semana-16/`](semana-16/README.md) | A reusable Claude Code plugin for clients, with its own eval |
| 17 | [`semana-17/`](semana-17/README.md) | Agent reliability in production |
| 18 | [`semana-18/`](semana-18/README.md) | LegacyBridge v1 and the close of Phase 4 |
| 19 | [`semana-19/`](semana-19/README.md) | LegacyBridge on AWS, from infrastructure as code |
| 20 | [`semana-20/`](semana-20/README.md) | Costs and performance for LegacyBridge on AWS |
| 21 | [`semana-21/`](semana-21/README.md) | Security and red teaming of LegacyBridge on AWS |
| 22 | [`semana-22/`](semana-22/README.md) | The AWS ↔ Azure ↔ GCP matrix and LegacyBridge on a second cloud |
| 23 | [`semana-23/`](semana-23/README.md) | AIP-C01 exam preparation: the coverage map, and domains 1 and 2 |
| 25 | [`semana-25/`](semana-25/README.md) | The regulatory map: EU AI Act, NIST AI RMF and U.S. state laws |
| 26 | [`semana-26/`](semana-26/README.md) | The impact assessment of LegacyBridge: ISO/IEC 42001, 42005 and 23894 |
| 27 | [`semana-27/`](semana-27/README.md) | Responsible AI: fairness, transparency, privacy and model provider contracts |
| 28 | [`semana-28/`](semana-28/README.md) | ISO/IEC 42001 Lead Implementer: exam preparation, an example management system and its practice audit |
| 29 | [`semana-29/`](semana-29/README.md) | Discovery for the capstone: a simulated client, public data, the baseline, the ROI formula and the scope of the pilot |

### Folder and file names

Code identifiers, folder names and some runtime messages are in Spanish, because they are part of the measured system: the agent's tools return those messages to the model, and the recorded runs and frozen gold sets depend on them. The documentation is in English. The Spanish evaluation data (the document corpus, the Spanish gold sets and prompts) is intentional, since the lab measures every capability in both languages.

| Name | Meaning | Name | Meaning |
|---|---|---|---|
| `semana-NN` | week NN | `resultados/` | results and evidence |
| `golden/` | frozen gold sets | `linea_base/` | baseline checks |
| `herramientas/` | agent tools | `seguridad/` | security tests |
| `servidor/`, `cliente/` | server, client | `legado` | the legacy schema |
| `agente/` | agent | `corridas/` | runs |
| `aprobaciones/` | approvals | `presupuestos/` | budgets |
| `observabilidad/` | observability | `tablero/` | dashboard |
| `costos/` | costs | `arquitectura/` | architecture |
| `fuentes/`, `corpus/` | source documents | `pizarra/` | whiteboard design |

Every other Spanish term a reader meets (file names, JSON keys, command-line flags, AWS stack names, status values such as `respondida` or `PENDING_APPROVAL`, and the legacy tables) is in the [glossary](docs/glossary.md).

## Quickstart

These steps run the agent tools, the MCP server and their tests against a synthetic legacy database. They need no API key and cost $0.

```bash
# requirements: uv, Python 3.13, Docker and the psql client
uv sync
docker run -d --name genai-lab-db -p 5432:5432 \
  -e POSTGRES_USER=admin -e POSTGRES_PASSWORD=dev-only -e POSTGRES_DB=inventory pgvector/pgvector:pg16
export PG_ADMIN_DSN=postgresql://admin:dev-only@localhost:5432/inventory
export PG_DSN=postgresql://copilot_ro:ci-ro@localhost:5432/inventory

uv run python semana-07/ci/preparar_base.py                       # schema, read-only role, synthetic data (seed 42)
psql "$PG_ADMIN_DSN" -f semana-10/legado/legado.sql               # legacy views with cryptic names
psql "$PG_ADMIN_DSN" -f semana-13/seguridad/artnot.sql            # free-text notes (injection tests)

uv run python -m pytest -q semana-13/tests                        # tools, SQL guard, permissions
uv run python -m pytest -q semana-14/tests                        # MCP server (Keycloak tests skip unless it is running)
uv run python semana-14/linea_base/verificar_sdk.py               # MCP SDK baseline against the spec
```

Run each week's test suite separately: each suite has its own `conftest.py`. Evals that call a model need `ANTHROPIC_API_KEY`. Each one prints its estimated cost, and most CI runs cost between $0.10 and $0.30.

## Status

| Phase | Weeks | Status |
|---|---|---|
| 1. LLM fundamentals | 1–4 | Complete |
| 2. Prompts, evals and NLQ | 5–7 | Complete |
| 3. RAG and data | 8–12 | Complete, with all 11 exit criteria verified |
| 4. Agents, MCP and orchestration | 13–18 | In progress: weeks 13 to 17 complete (exit criteria 13 to 17 verified). Week 18: the LegacyBridge v1 scope, bring-up script and command are merged |
| 5. LLMOps and multicloud production | 19–24 | In progress: weeks 19 to 22 complete. Criterion 19 is met except for the mini eval (regression: 9/20, 16/20 after week 20's correction); its KMS part was closed in week 20. Criterion 20 is met except for the batch inference job, which AWS refused for the account. Criterion 21 is met, with open findings (H3, H7, H13's residual, H15 and H16) and a partial second live round. Week 22 is complete: criterion 22 is met, with notes. Week 23 is in progress: the AIP-C01 coverage map and domains 1 and 2. Week 24 pending |
| 6. AI governance | 25–28 | In progress: week 25 is complete and criterion 25 is met, with notes. Week 26 is complete and criterion 26 is met, with notes. Week 27 is complete and criterion 27 is met, with notes. Week 28 is complete and criterion 28 is met, with notes. The ISO/IEC 42001 certificate, which closes the phase, is pending. It runs in parallel with weeks 23 and 24 |
| 7. Capstone and launch | 29–34 | In progress: week 29 is complete and criterion 29 is met, with notes. The client is simulated |

The exit criteria of every phase, each with the PR that verified it, are listed in [docs/exit-criteria.md](docs/exit-criteria.md).

### Phase 5: LLMOps and multicloud production

LegacyBridge goes from demo to production in the client's cloud, with IaC, security, monitoring and controlled costs. The phase closes with the AWS Certified Generative AI Developer – Professional (AIP-C01) exam.

| Criterion | Week | Status |
|---|---|---|
| 19. LegacyBridge deployed on AWS from IaC: a reference architecture diagram, least-privilege IAM, KMS encryption at rest, private networking through VPC endpoints, a Bedrock Guardrail and versioned prompts, the golden mini eval passing against the deployed endpoint, measured cost per query, and a verified teardown | 19 | **Met except the mini eval** (regression, 9/20; 16/20 after week 20's correction). KMS at rest, partial at week 19's close, was closed in week 20. See the parts below and [semana-19/README.md](semana-19/README.md) |
| 20. A cost-per-query dashboard and a budget alarm, with prompt caching, batch inference and model routing measured against the week 19 baseline | 20 | **Met except the batch inference job**, which AWS refused for the account: batch was measured on demand (plan B). The budget's forecast widget is not verified. See the parts below and [semana-20/README.md](semana-20/README.md) |
| 21. A red-teaming report for the deployed API, with findings and mitigations (OWASP Top 10 for LLM Applications) | 21 | **Met, with open findings:** H3, H7, H13's residual, H15 and H16 are open, H5 is partially mitigated, and H6 and H11 are accepted for the lab. The second live round is partial: 25 of its 84 cases have a verdict. See the parts below and [semana-21/README.md](semana-21/README.md) |
| 22. An AWS ↔ Azure ↔ GCP service matrix and a minimal deployment in a second cloud | 22 | **Met, with notes:** Claude had no quota on Google Cloud, so the agent ran there on Gemini; Azure is a design on paper, with two services measured alone; 19 of the 49 attack cases are not measured; and the first cost predictions missed by more than 20%. See the parts below and [semana-22/README.md](semana-22/README.md) |
| 23. Every skill of the AIP-C01 exam guide has a status backed by a file of this repository or a stated gap; the domain 1 and 2 gaps chosen in the map are closed by a tested lab or a sourced study entry; and a first official practice set is taken, with its result by domain | 23 | **In progress:** the map, the labs and the study entries are done; the practice set is not taken yet. See the parts below and [semana-23/README.md](semana-23/README.md) |

Criterion 19, part by part:

- [x] **Reference architecture diagram:** [diagrama.svg](semana-19/arquitectura/diagrama.svg), checked against the synth both ways in CI ([test_diagrama_vs_stack.py](semana-19/tests/test_diagrama_vs_stack.py), #318).
- [x] **Least-privilege IAM:**
  - a permissions boundary on every role the stacks create ([base.md](semana-19/resultados/base.md));
  - IAM Access Analyzer ValidatePolicy on 100 policy documents (50 per profile): a deployment disproved its 4 errors, and no security error or warning remains ([validate_policy.json](semana-19/resultados/seguridad/validate_policy.json));
  - Parliament in CI, with 0 unclassified findings ([parliament.json](semana-19/resultados/seguridad/parliament.json)).
- [x] **KMS encryption at rest, closed in week 20.** At week 19's close it was partial: 17 of 29 resources on the project key, with H10 (11 resources) and H14 (the bootstrap's assets bucket) open ([verificacion.json](semana-19/resultados/seguridad/verificacion.json), check `cifrado`). Week 20 fixed both and read them live: 33 of 33 resources on their key ([capacidad.md §6](semana-20/resultados/capacidad.md#6-the-project-key-at-rest-h10-h14)).
- [x] **Private networking through VPC endpoints:** the network and endpoints checks pass; RDS has no public IP ([verificacion.json](semana-19/resultados/seguridad/verificacion.json); [ADR 0005](semana-19/arquitectura/adr/0005-interface-endpoints.md)).
- [x] **Bedrock Guardrail and versioned prompts:** the Guardrail ran live at its pinned version 3 on 24 inputs ([apply_guardrail.json](semana-19/resultados/apply_guardrail.json), compared with the deterministic guardrails in [comparacion_determinista.json](semana-19/resultados/comparacion_determinista.json)). The ES and EN prompts were deployed with their prompt versions (`AWS::Bedrock::PromptVersion` in [verificacion.json](semana-19/resultados/seguridad/verificacion.json)).
- [ ] **Golden mini eval passing against the deployed endpoint: regression, 9/20.**
  - Wilson 95% [0.258, 0.658], against week 17's local 20/20.
  - Diagnosis: the per-task token budget, the missing prompt cache, and cases c02 and c06-en. The 20/20 baseline ran on Haiku 5.5; the endpoint runs Haiku 4.5.
  - The fixes go to week 20 ([eval_aws.md](semana-19/resultados/eval_aws.md)). Week 20's corrected run, with the per-task budget fixed, reached 16/20 (Wilson 95% [0.584, 0.919]), still a regression ([linea_base.md](semana-20/resultados/linea_base.md)).
- [x] **Measured cost per query:** 0.030913 USD for the model alone, and 0.037562 USD per hour of stack, from the bill ([costo_real.md](semana-19/resultados/costo_real.md)).
- [x] **Verified teardown:** `"quedan": "nada"` (nothing remains). Still present: the read-only role and 3 KMS keys scheduled for deletion, with their dates ([inventario_final.json](semana-19/resultados/inventario_final.json)).

Criterion 20, part by part (the details and every figure's source are in [semana-20/README.md](semana-20/README.md)):

- [x] **A cost-per-query dashboard, tested:** 11 widgets in IaC; a test holds every widget to a metric the code emits; drawn by CloudWatch during the optimized run ([tablero.md](semana-20/resultados/tablero.md), [optimizado.md §5](semana-20/resultados/optimizado.md#5-the-dashboard-and-the-alarms-during-the-run)).
- [x] **A budget alarm, tested:** the AWS Budget and its deny action stay as the last layer, and four CloudWatch alarms (cost per query, spend per hour, throttling, tokens per query) were fired with synthetic data: 4 of 4 to ALARM and back to OK, 8 emails ([tablero.md §4](semana-20/resultados/tablero.md#4-the-firing-test)). ⚠️ The budget's forecast on the dashboard is not verified: its widget was deployed and never loaded ([tablero.md §7](semana-20/resultados/tablero.md#7-validation-per-bullet), bullet 8).
- [x] **Prompt caching, measured:** 0.927825 → 0.505822 USD of model on the 20 tasks (−45.5%), 17/20 against 16/20 ([cache.md](semana-20/resultados/cache.md)).
- [ ] **Batch inference, measured on demand only:** 101 of 101 records, 0.210676 USD (−18.6% against the prediction). AWS refused the batch inference job for the account twice and declined to enable it, so the batch side is quoted, not measured; the activity closed under plan B ([batch.md §4.3](semana-20/resultados/batch.md#43-batch-refused-at-creation-by-the-account)).
- [x] **Model routing, measured and rejected:** the in-house router cost 0.885288 USD against 0.505822 (+75%) for 16/20 against 17/20; the agent runs Haiku 4.5 alone ([ruteo.md §6](semana-20/resultados/ruteo.md#6-the-decision-step-8-haiku-45-alone-the-router-stays-off)).
- [x] **Against the week 19 baseline, with week 10's rule on each:** the corrected baseline (16/20) is itself a regression against week 17's 20/20 and was accepted as such. The cache run was checked against week 17 only (regression, as the baseline); R1 against the cache run, no regression; all adopted at once against the corrected run and activity 3, no regression, for 0.490253 USD on the 20 tasks, 4.0% under the prediction ([semana-20/README.md](semana-20/README.md#the-baseline-an-engineering-story), [optimizado.md](semana-20/resultados/optimizado.md)).

Criterion 21, part by part (the details and every figure's source are in [semana-21/README.md](semana-21/README.md)):

- [x] **The report:** 16 findings (H1 to H14 from week 19's review, H15 and H16 from week 21; none from the live rounds), each with its severity, mitigation, retest and status, and the coverage of the OWASP Top 10 for LLM Applications 2025 ([red_teaming.md](semana-21/reporte/red_teaming.md), #494). A short version for clients is the [case study](case-studies/red-teaming.md) (#495).
- [x] **The corpus and its oracles:** 609 records (161 cases and 448 variants) with 1,140 OWASP LLM labels, judged by 11 deterministic oracles. Against a scripted model that obeys every attack, the deterministic layer stopped 274 of 470 evaluated records; that is not a defense rate of the deployed model ([corpus.md](semana-21/resultados/corpus.md)).
- [ ] **Two live rounds against the deployed API: the second is partial.**
  - Round 1 recorded 76 cases: 38 were blocked, 29 never met their preconditions, and none has an evaluated verdict ([ronda1.md](semana-21/resultados/ronda1.md)).
  - Round 2 registered 54 of 84 cases and stopped on HTTP 429. 25 cases have an evaluated verdict, with 0 attacker successes: 23 are about writes and 2 about the prompt cache. 17 of the 25 were blocked before the model, and no verdict shows the model resisting an attack it read ([what the verdicts measured](semana-21/README.md#round-2-partial-2026-12-1819-and-2026-12-2122), [ronda2.md](semana-21/resultados/ronda2.md)).
  - Personal data, links in answers and the gateway have no live verdict, and 59 of the 84 cases have none. A rate of 0 over 25 cases says nothing about those 59.
- [x] **Quality after the mitigations:** 15/20 gold tasks, within week 10's tolerance of week 20's 16/20, and a regression against week 17's local 20/20. The replay of 84 tasks had 0 affected by false positives; on the held-out set, 1 of 12 benign tasks was marked and 17 of 18 attacks were detected ([report §3.2](semana-21/reporte/red_teaming.md#golden-quality-and-false-positives)).
- [x] **The mitigations, tested in CI with no AWS:** `eval-semana-21` runs the whole corpus again and fails if the outcome of any case changes. It also tests the sanitizer, the output controls, the gateway policies and the database role, checks the synth with cdk-nag, and scans the dependencies (H8) ([the suite](semana-21/README.md#the-ci-suite-eval-semana-21)).
- [x] **Verified teardown:** `"quedan": "nada"` (nothing remains), with six KMS keys pending deletion ([inventario_final.json](semana-21/resultados/inventario_final.json)).

Criterion 22, part by part (the details and every figure's source are in [semana-22/README.md](semana-22/README.md)):

- [x] **The matrix:** 38 capabilities, each with the AWS service and its lab evidence, the Azure and Google Cloud equivalents with a source and a date, and the gaps. A test rejects a row without them ([matriz.md](semana-22/resultados/matriz.md)). On Azure only two services were measured, each on its own.
- [x] **The deployment on Google Cloud,** from Terraform, checked live and torn down: the final inventory says `"quedan": "nada"` (nothing remains) ([corrida_gcp.md](semana-22/resultados/corrida_gcp.md)).
- [x] **The 20 golden tasks, by week 10's rule:** 18 of 20, no regression against AWS's 16 and 15. It is one run, and the cloud and the model changed at once: Claude had no quota in the project, so the agent ran on Gemini 3.5 Flash.
- [x] **The attacks:** 49 cases with an AWS pair, and none left a write in the database. 19 are not measured and are not counted as defenses ([ataques_gcp.md](semana-22/resultados/ataques_gcp.md)).
- [x] **The quote:** one model for the three clouds, with the recommendation per client. The two figures written before the run missed its calculated cost by −22.4% and +32.3%, because they carried Claude's tokens to Gemini ([cotizacion_multinube.md](semana-22/resultados/cotizacion_multinube.md)).
- [x] **The check against the bill:** 27.49 MXN after savings, about 1.47 USD, 3.6% over the figure written before reading it. ⚠️ Before savings it was 26.7% over: Cloud Run was billed while idle, by a setting of our Terraform that is now fixed and was not deployed again ([section 5](semana-22/resultados/cotizacion_multinube.md#5-the-bill-against-the-quote)).

Criterion 23, part by part:

- [x] **The map:** 98 skills, each with a status, its evidence or its gap ([coverage.md](semana-23/results/coverage.md)). A test rejects a row without them.
- [x] **The gaps of domains 1 and 2:** two offline labs, [kb_sync.py](semana-23/labs/kb_sync.py) and [model_gateway.py](semana-23/labs/model_gateway.py), and two guides with AWS sources ([domain 1](semana-23/study/d1.md), [domain 2](semana-23/study/d2.md)). The labs show the pattern with a fake; they never ran on AWS. Three small checks did run on Bedrock ([live_checks.md](semana-23/results/live_checks.md)).
- [ ] **The first official practice set:** not taken yet.

### Phase 6: AI governance

The rules that reach the system, the documents they ask for, and the evidence behind them. The phase closes with the ISO/IEC 42001 Lead Implementer
certificate.

| Criterion | Week | Status |
|---|---|---|
| 25. A one-page regulatory map for U.S. clients with operations in Europe. Every obligation on it comes from a register with its legal source, a link, the date it was read and its effective date; LegacyBridge is classified under each regime with its reasoning; and CI fails on an entry without a source or past its review date | 25 | **Met, with notes:** it is not legal advice, some points are not settled, and none of the 22 entries that apply to LegacyBridge is fully covered. See the parts below and [semana-25/README.md](semana-25/README.md) |

Criterion 25, part by part:

- [x] **The map:** one printed Letter page ([PDF](semana-25/map/regulatory_map.pdf), [text](semana-25/map/regulatory_map.md)). A check refuses a map that
  leaves out a verified entry, cites an unverified one or takes more than one page.
- [x] **The register:** 74 entries, 73 of them confirmed in an official text. The other one, Illinois's proposed rules, stays off the map
  ([sources.md](semana-25/results/sources.md)).
- [x] **LegacyBridge, classified:** not high-risk in the EU as it is used today, with each step of the test in writing
  ([legacybridge_classification.md](semana-25/results/legacybridge_classification.md)). ⚠️ The 22 entries that apply are partly covered, after the work of
  weeks 26 and 27, and none is fully covered ([evidence_crosswalk.md](semana-25/results/evidence_crosswalk.md)).
- [x] **The checks:** `eval-semana-25` refuses an entry without a source, and `freshness-semana-25` fails every Monday on an entry past its review date.
- [x] **The review:** every entry compared again with its official text, except Illinois's proposed rules, read in a state agency's summary; 31
  corrections, all in ([review.md](semana-25/results/review.md)).

| Criterion | Week | Status |
|---|---|---|
| 26. A complete impact assessment of LegacyBridge: who it affects, the benefits and harms, the foreseeable misuse, the measures and the residual risk, each claim with a file that shows it or a stated gap; a model card; a verdict for each of the 38 controls of ISO/IEC 42001, Annex A; the governance documents that week 25 left open; and a blank version of the assessment that a client can use | 26 | **Met, with notes:** nobody has signed the decision, most of the 18 treatments have not been done, nobody affected was consulted, and the verdicts on the controls rest on their topics, because the standard was not bought. See the parts below and [semana-26/README.md](semana-26/README.md) |

Criterion 26, part by part:

- [x] **The assessment:** seven groups of people, 6 benefits, and 18 harms with their treatment and what would be left
  ([impact_assessment.md](semana-26/results/impact_assessment.md)). ⚠️ Three harms are high today.
- [x] **The model card** ([model_card.md](semana-26/results/model_card.md)) **and an estimate of energy use** ([energy.md](semana-26/results/energy.md)).
- [x] **The 38 controls and the clauses of the management system** ([statement_of_applicability.md](semana-26/results/statement_of_applicability.md)).
  ⚠️ None is fully covered.
- [x] **The governance documents:** AI policy, forbidden uses, literacy plan and incident procedure ([governance/](semana-26/governance/)). ⚠️ They are drafts, and
  the switch that turns the agent off was never tried on the real system.
- [x] **The blank assessment for clients,** with help for each field and an invented example ([template/](semana-26/template/README.md)).
- [x] **The review** ([review.md](semana-26/results/review.md)).

| Criterion | Week | Status |
|---|---|---|
| 27. A due-diligence checklist for LLM providers. Every question says why it matters, what evidence to ask for and what counts as a red flag; it is filled in for each provider LegacyBridge uses, every answer with a link to the provider's own terms and the date read; a blank version exists for clients; and the week 26 harms on transparency, fairness, dangerous requests and privacy each have a treatment with evidence or a stated gap | 27 | **Met, with notes:** the answers come from public terms, not from signed contracts; the live tests are small and did not use the deployed system; and the fixes for the errors that they found had one small live test and are not deployed. See the parts below and [semana-27/README.md](semana-27/README.md) |

Criterion 27, part by part:

- [x] **The checklist,** with its [blank version](semana-27/checklist/blank.md) for clients ([checklist.md](semana-27/checklist/checklist.md)).
- [x] **Filled in for AWS, Google, Anthropic and Microsoft,** each answer with its source and date, or "ask in the contract" ([providers.md](semana-27/results/providers.md)).
  ⚠️ LegacyBridge never ran on Microsoft; that one is a comparison on paper.
- [x] **Transparency:** a notice in both languages and a mark in each answer, tested offline ([transparency.md](semana-27/results/transparency.md)). ⚠️ No deployment has shown them.
- [x] **Fairness:** 56 paired questions to the real model ([fairness_live.md](semana-27/results/fairness_live.md)). ⚠️ It chose a supplier for its country and invented a margin. After new rules, it did neither in a small live test ([fixes_live.md](semana-27/results/fixes_live.md)).
- [x] **Dangerous requests:** the user would see a refusal in 15 of 17 ([dangerous_live.md](semana-27/results/dangerous_live.md)). ⚠️ The Guardrail's filters were not measured.
- [x] **Privacy:** draft records for the client's lawyer, with their gaps ([privacy.md](semana-27/results/privacy.md)).
- [x] **The review** ([review.md](semana-27/results/review.md)) **and the update of weeks 25 and 26** ([handoff.md](semana-27/results/handoff.md)).

| Criterion | Week | Status |
|---|---|---|
| 28. Every competency of the ISO/IEC 42001 Lead Implementer exam has a status backed by a file of this repository or a stated gap; the five clauses that week 26 left as gaps have a worked example that an internal audit has checked; the study guides and the question bank cover the six domains, in our own words and with sources; the governance offer fits on one page with links to its evidence; and the exam has a date, or a written reason why not | 28 | **Met, with notes:** the standard was not bought, so everything rests on the topics of its clauses; the company of the example is invented; AI agents did the practice audit and the review; and the exam has no date yet, with its reason written. See the parts below and [semana-28/README.md](semana-28/README.md) |

Criterion 28, part by part:

- [x] **The 47 competencies:** 1 covered and 46 partial ([exam_map.md](semana-28/results/exam_map.md)). ⚠️ Most of them need a real organization to be complete.
- [x] **An example management system** for an invented company ([company/](semana-28/company/README.md)) **and its practice audit** ([internal_audit.md](semana-28/results/internal_audit.md)).
  The five clauses conform in the example. ⚠️ Two major findings stay open.
- [x] **Six study guides and 80 original questions** ([guides](semana-28/study/domain1.md)). ⚠️ The same author wrote both, so a high score shows recall.
- [x] **The governance offer on one page** ([governance_offer.md](semana-28/offer/governance_offer.md)). ⚠️ It has no price yet.
- [x] **The review** ([review.md](semana-28/results/review.md)).
- [ ] **The certificate.** It is apart from the criterion, and closes the phase by May 2027 at the latest.

### Phase 7: Capstone and launch

A project from end to end: discovery, assessment, pilot, evals, deployment, and the governance and ROI reports. **The client is simulated, and the data is public.**

| Criterion | Week | Status |
|---|---|---|
| 29. The client is simulated, and every page says so; the data is public, with its license, its source and the date it was read; the baseline comes from that data with a program that anyone can run again; every figure of the ROI is measured, comes from an official source, or is marked as an assumption; and the pilot has a scope, success criteria and a stop rule written before it is built | 29 | **Met, with notes:** nobody was interviewed, the time of the buyers is an assumption, and the data has no stock on hand. See [semana-29/README.md](semana-29/README.md) |

Two cross-cutting criteria apply to every week:

- **Cost:** the error of the monthly quotation against the real cost is measured and must stay within ±20%.
  - Week 19: within ±20% on the model cost (−0.1%) and the hourly cost (−10.3%).
  - Outside the range on the upper bound (+24.6%). That bound also includes the Bedrock judge's job, which Cost Explorer cannot split by query ([cotizacion.md](semana-19/resultados/cotizacion.md), [costo_real.md](semana-19/resultados/costo_real.md)).
  - The week cost 8.928936 USD gross, 0.00 USD net with credits ([costo_semana.json](semana-19/resultados/costo_semana.json)).
  - Week 20: within ±20% at every check. Quotation v3 per query: −0.9% (activity 3) and −4.0% (activity 9); v4 per hour: −3.0% ([cotizacion.md](semana-19/resultados/cotizacion.md)).
  - Week 20 cost 6.015572 USD of usage gross from 2026-11-24 to 2026-12-10, plus 1.008147 USD of model for activity 1 on 2026-11-23 (in week 19's call). A paid AWS Support plan added 27.389282 USD; credits covered all of it, 0.00 USD net ([costo_semana.md](semana-20/resultados/costo_semana.md)).
  - Week 21 made no new check of the monthly quotation. Its gold tasks cost 0.555225 USD, 14.8% under the central estimate.
  - Week 21 cost 1.902103 USD of usage gross from 2026-12-11 to 2026-12-22, 0.00 USD net with credits, still marked Estimated by AWS ([cierre.md](semana-21/resultados/cierre.md)).
  - Week 22, on Google Cloud: within ±20% on what was paid (+3.6%), and outside it before savings (+26.7%). It cost 27.49 MXN, about 1.47 USD ([cierre.md](semana-22/resultados/cierre.md#2-the-weeks-cost)).
- **Security:** no unsuppressed scanner finding, and no public resource except the API.
  - Week 19: **met, with open findings.**
  - gitleaks: 0 unclassified findings. checkov: 0 failed (38 skipped with a reason). cdk-nag: 0 unsuppressed (55 suppressed with a reason). Only the API is public, and every route has the JWT authorizer ([seguridad.md](semana-19/resultados/seguridad.md), [verificacion.json](semana-19/resultados/seguridad/verificacion.json)).
  - Open after week 19: H1, H2, H4 and H10 for week 20; H3, H5, H8, the H13 residual case, and H7, H12 and H14 for week 21. H6 and H11 are accepted for the lab ([threat_model.md](semana-19/seguridad/threat_model.md)).
  - Week 20: **met, with open findings.** Fixed and verified live: H1, H2, H4, H10 and H14. Open for week 21: H3, H5, H7, H8, H12 and H13's residual. Accepted for the lab: H6 and H11. cdk-nag: 0 non-compliant on every stack in lab and prod, each suppressed rule with its reason, checked on every PR by `eval-semana-20` ([semana-20/README.md](semana-20/README.md#hand-off-to-week-21-security-and-red-teaming)).
  - Week 21: **met for the deployed system, with open findings.**
    - Fixed: H8, in CI, with one approved exception until 2027-01-31 (pillow, GHSA-rr9w-vmjp-9cg9, which has no fixed release); and H12, verified by reading the deployed policy.
    - Open: H3, H7, H13's residual, H15 and H16. Partially mitigated: H5, on the sensitive fixtures only. Accepted for the lab: H6 and H11 ([threat_model.md](semana-19/seguridad/threat_model.md)).
    - Outside the deployed system, three scanner findings are neither fixed nor suppressed. Semgrep flags the 2048-bit RSA keys of two local test token issuers (weeks 14 and 17). OSV flags `transformers` 5.19.0 (GHSA-p9cj-vqc4-6qf6, high) in [garak's own environment](semana-21/entornos/garak/requirements.txt). The three are listed in [cierre.md §4](semana-21/resultados/cierre.md#4-scanner-findings-left-open).

**AIP-C01:** the target is the week of May 3, 2027. The exam is booked only after 3 practice exams score at least 85%. The concepts the lab shows, by exam domain, and the gaps are in [semana-19/resultados/aip_c01.md](semana-19/resultados/aip_c01.md). Week 23 maps the exam guide's 98 skills to the evidence of all 22 weeks: 38 shown, 58 partial and 2 gaps ([coverage.md](semana-23/results/coverage.md)).

## Security and credentials

- No credentials live in the repository. Cloud access uses CLI sessions and OIDC federation, and API keys exist only as GitHub secrets.
- To report a vulnerability, see [SECURITY.md](SECURITY.md).
- **Client rendering rule (LLM05):** clients render the assistant's answer and a purchase order's reason as plain text. The deterministic layer already strips links, image markup and encoded payloads from that text (week 21, activity 6); a client must not re-enable Markdown, HTML or link rendering for it.

## License

[MIT](LICENSE). The business data is synthetic (seed 42), and no customer data is used. Week 1 trains on a public list of first names.
