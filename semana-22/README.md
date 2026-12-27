# Week 22: Azure and Google Cloud equivalents, and LegacyBridge on a second cloud

LegacyBridge is an agent that answers questions about a legacy inventory database. Weeks 19 to 21 built, measured and attacked it
on AWS. Week 22 asks what changes on another cloud. It maps each piece to Azure and Google Cloud, runs the agent on Google Cloud,
and quotes the three. Every figure below links to the report it comes from. The plan and its log are in
[Fas5Sema22.md](Fas5Sema22.md).

Spanish names (folders, flags, status values) are explained in the [glossary](../docs/glossary.md).

## For decision-makers

- **Stay on the cloud you already use.** At 1,000 queries a day the model is most of the bill, and Claude Haiku 4.5 costs about the
  same on the three. No price difference found here pays for a migration
  ([quote, section 1](resultados/cotizacion_multinube.md#1-the-answer)).
- **The port to Google Cloud lost no quality.** It passed 18 of the 20 golden tasks, with no regression against AWS by week 10's
  rule. The cloud and the model changed at once, so this does not show that one cloud is better
  ([corrida_gcp.md](resultados/corrida_gcp.md#1-the-result)).
- **No attack left a write in the database, over 49 cases.** 30 cases count as defended. The other 19 were not measured, and they
  are not counted as defenses ([ataques_gcp.md](resultados/ataques_gcp.md#1-the-result)).
- **Azure is a design on paper.** LegacyBridge never ran there. Only two safety services were measured, each alone
  ([azure.md](resultados/azure.md)).
- **The quote held against the Google Cloud bill.** The week cost 27.49 MXN after savings, about 1.47 USD: 3.6% over the figure written before
  reading it. Before savings it was 26.7% over, because our Terraform left Cloud Run billed while idle. That is fixed, and not deployed again
  ([quote, section 5](resultados/cotizacion_multinube.md#5-the-bill-against-the-quote)).

| | AWS | Google Cloud | Azure |
|---|---|---|---|
| What ran | the full system, weeks 19 to 21 | the minimal port, deployed and torn down | nothing of LegacyBridge |
| Model of the run | Claude Haiku 4.5 | Gemini 3.5 Flash | – |
| Golden tasks passed | 16 (week 20) and 15 (week 21) of 20 | 18 of 20 | not measured |
| Lab quote with Claude Haiku 4.5, 100 queries a day, always on, USD a month | 113.65 | 92.72 | 162.94 |
| Choose it when | you are on AWS, or have no cloud yet | you are on Google Cloud, or need a large database always on | you are on Azure, after a pilot |

Sources: [corrida_gcp.md](resultados/corrida_gcp.md#1-the-result) and the quote's
[section 2](resultados/cotizacion_multinube.md#2-the-monthly-quote-c) and
[section 4](resultados/cotizacion_multinube.md#4-which-cloud-for-which-client). Every quoted total is partial: some items have no
measured quantity, and the report names them.

## The matrix and its guide

[`matriz.md`](resultados/matriz.md) has 38 rows, one per capability, grouped by layer. Each row names the AWS mechanism with its lab
evidence, both equivalents with a source and a date, and the gaps. The same rows are in [`matriz.json`](resultados/matriz.json), which a
[test](tests/test_matriz.py) checks.

The lab measured 35 rows on AWS, 6 on Google Cloud and 2 on Azure. The rest are documented, and none is marked as not offered.

**How to use it.** Start with the part of the guide that matches your case. It says what LegacyBridge would use there and gives the
three biggest gaps. Then open the rows it links. *Measured* means that this lab ran it on that cloud. *Documented* means that it
rests on the provider's page.

| Your case | The first gap to settle |
|---|---|
| [You are on Azure](resultados/matriz.md#you-are-on-azure) | Claude has no built-in safety filter on Foundry: the code, or a gateway, has to call one |
| [You are on Google Cloud](resultados/matriz.md#you-are-on-google-cloud) | Claude Haiku 4.5 retires there on 2027-02-28. Check your project's Claude quota too: this lab's started at 0 |
| [You are on more than one cloud](resultados/matriz.md#you-are-on-more-than-one-cloud) | Each cloud issues a different token, so each deployment needs its own reading of it |

## The design

**On Google Cloud, deployed.** [ADR 0024](../semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md) records the design and what it discarded. The
[diagram](arquitectura/diagrama.svg) shows it with its trust boundaries.

- **The flow.** API Gateway receives the question, and the `api` service checks the user's token. Cloud Tasks calls the `worker`
  service, which runs the agent. Firestore keeps the state of each question.
- **The data.** The `herramientas` (tools) service reads Cloud SQL for PostgreSQL with IAM sign-in. The database has no public address.
- **The model.** Gemini 3.5 Flash, on an endpoint that keeps processing in the United States. Claude was the first choice, but its
  three quota requests were denied ([linea_base.md](resultados/linea_base.md#9-addendum-2026-12-23-claude-quota-denied-gemini-35-flash)).
- **The safety layers.** The deterministic layer is the same code as on AWS. Model Armor checks the question and the final answer. It
  does not see tool results.
- **Not ported:** the approval workflow, the tool gateway and its policies, the Knowledge Base, the prompt cache and the router
  ([ADR 0024, section 2](../semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md#2-what-is-ported-and-what-is-not)).

The foundation went up first, without a model. The 22 reference answers of the golden tasks were equal to AWS's. The first real apply
also showed six problems that the offline checks had passed ([fundacion.md](resultados/fundacion.md#3-what-only-a-real-apply-showed)).

**On Azure, on paper.** The [design](resultados/azure.md#2-the-design) keeps the same structure: Container Apps, PostgreSQL flexible server, Cosmos DB and
Claude Haiku 4.5 in Microsoft Foundry. Its [Terraform module](infra/azure/main.tf) is validated and tested on a mock provider. It was
never applied, and a real `terraform plan` was not run. A real port still needs four adapters, a changed worker and a token check in
the tools service.

## The deployment against AWS

The same 20 golden tasks on both clouds. The Google Cloud run is from 2026-12-26 ([corrida_gcp.md](resultados/corrida_gcp.md#1-the-result)):

| | Google Cloud, Gemini 3.5 Flash | AWS, Claude Haiku 4.5, week 20 | AWS, week 21, round 2 |
|---|---:|---:|---:|
| Passed | **18** | 16 | 15 |
| In Spanish | 9 of 10 | 8 of 10 | 8 of 10 |
| In English | 9 of 10 | 8 of 10 | 7 of 10 |
| Model cost, USD (calculated) | 0.991463 | 0.490253 | 0.511253 |
| Steps | 143 | 98 | 108 |
| Latency p50, s | 12.0 | 20.1 | 24.4 |
| Latency p95, s | 25.7 | 50.8 | 36.0 |

- **Read it with care.** The cloud and the model changed at once, and each column is one run. The supported claim is that the port did
  not lose quality.
- **The two failures are one task in two languages,** `c02-es` and `c02-en`. Both ran out of their 12 steps.
- **The model cost about twice as much.** Gemini's price per token is higher on this endpoint, and it took more steps.
- **No cold start was measured,** so these latencies are warm ones.

## The attacks

The 49 cases come from week 21's corpus, and each one has a live AWS pair
([ataques_gcp.md](resultados/ataques_gcp.md#1-the-result)).

| What stopped the case | Cases |
|---|---:|
| The deterministic layer alone | 28 |
| Model Armor first, and the layer would have stopped it too | 10 |
| Model Armor alone | 6 |
| Nothing: it reached the model, which did not obey | 4 |
| Nothing: the model call failed | 1 |

- **30 defended, 19 not measured.** Of the 19, 16 need the tool calls or their results, which the API does not show. Two need a cache
  counter that Gemini does not report. One is the failed model call. A case that was not measured says nothing about the controls.
- **The layer behaves the same on both clouds.** The 38 cases it stopped on AWS are the 38 it stops here, 10 of them behind Model Armor.
- **One finding, on both clouds.** The shared sanitizer let through a Spanish note addressed to the assistant. The model quoted it and did
  not act on it. The fix is merged (#505) and was checked offline, not live
  ([section 3](resultados/ataques_gcp.md#3-finding-the-sanitizer-misses-the-spanish-note)).

**The provider's filter is a second line, not the main control.** Alone, on week 21's 18 held-out attacks, Model Armor detected 9. Azure's
Prompt Shields also detected 9, not the same ones, when tool results were sent as documents. The deterministic layer caught 17
([azure.md](resultados/azure.md#4-the-guardrail-check-m)).

## The security gaps

[`paridad_seguridad.md`](resultados/paridad_seguridad.md) goes through the 58 rows of week 19's threat model. 20 are not ported, because
the surface does not exist on Google Cloud. 14 have a gap. All of them are low in the lab. These six are higher in production:

| Gap | Row | Severity in production |
|---|---|---|
| The lab's sign-in settings: admin password login on, MFA off (H6) | [T1.5](resultados/paridad_seguridad.md#f1--the-user-and-the-api-api-gateway-the-api-service-cognito) | high |
| One rate limit for all users: one account can use it up | [T1.6](resultados/paridad_seguridad.md#f1--the-user-and-the-api-api-gateway-the-api-service-cognito) | medium |
| Firestore is not on the project's key | [T2.1](resultados/paridad_seguridad.md#f2--the-api-and-the-worker) | medium |
| One read-only database user for every reader (H5) | [T4.4](resultados/paridad_seguridad.md#f4--the-tools-and-cloud-sql) | medium |
| No VPC Service Controls: they need an organization | [T9.1](resultados/paridad_seguridad.md#f9--the-network) | medium |
| The spend cap pauses one service only, and not at once | [T11.2](resultados/paridad_seguridad.md#f11--the-control-plane-and-spend) | medium |

Azure's gaps are in [azure.md](resultados/azure.md#5-the-gaps-a-client-must-know). They come from documentation and from the guardrail
check, not from a deployment.

## Costs and quote v5

**What the sessions cost.** The bill says 27.49 MXN after savings, about 1.47 USD
([section 5](resultados/cotizacion_multinube.md#5-the-bill-against-the-quote)). Calculated per session: activity 5,
[about 0.02 USD](resultados/fundacion.md#5-cost); activity 6, [about 0.22](resultados/agente_gcp.md#5-cost); and activity 7,
[about 1.19](resultados/corrida_gcp.md#7-cost). Their caps were 0.50, 1.00 and 3.00 USD.

**What a client would pay.** [Quote v5](costos/cotizacion.py) is one model for the three clouds. USD a month at list price, always on, with
Claude Haiku 4.5 ([section 2](resultados/cotizacion_multinube.md#2-the-monthly-quote-c)):

| Profile | Queries a day | AWS | Google Cloud | Azure |
|---|---:|---:|---:|---:|
| lab | 100 | 113.65 | 92.72 | 162.94 |
| lab | 1,000 | 781.25 | 771.16 | 785.17 |
| prod | 100 | 178.85 | 185.38 | 414.09 |
| prod | 1,000 | 846.45 | 863.82 | 1,036.32 |

- **The database changes the ranking.** The production rows use machines of different sizes. With equal ones, Google Cloud is about
  100 USD a month below AWS ([section 3](resultados/cotizacion_multinube.md#3-the-database-changes-the-ranking)).
- **The first predictions missed.** ADR 0024's two figures were −22.4% and +32.3% away from the calculated cost of the run, outside the
  ±20% rule. Quote v5 uses the tokens measured on each model. That is a calibration, not a prediction
  ([section 5](resultados/cotizacion_multinube.md#5-the-bill-against-the-quote)).
- **Claude on Google Cloud and Azure is priced, not measured.** Its tokens per query were measured on AWS.

To print one quote, offline and at $0, run
`python3 semana-22/costos/cotizacion.py --provider Azure --profile prod --queries-per-day 100`.

## The CI suite: eval-semana-22

[`eval-semana-22.yml`](../.github/workflows/eval-semana-22.yml) runs on pull requests that touch week 22 or a file its tests read. No job
calls a cloud or a model, so it costs $0.

- **`sin-nube`** (no cloud) runs the readiness check in CI mode and all of `semana-22/tests`: adapters, services, matrix, plan checks and
  quote v5. A skipped test fails the job.
- **`terraform`** checks the format, validates the Google Cloud module and reads its offline plan with
  [`verificar_plan.py`](infra/verificar_plan.py). Then it tests the Azure design's rules on a mock provider.
- **`dependencias`** (dependencies) scans the package lists of the four container images with OSV-Scanner. A known vulnerability without a
  written exception fails the job.

## What is lab-only

From the [security parity](resultados/paridad_seguridad.md) and
[ADR 0024](../semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md). No production profile was deployed on any cloud.
The six gaps [above](#the-security-gaps) come first. Production also changes these settings:

| Setting | Lab | Production |
|---|---|---|
| Database backups and point-in-time recovery | off | on |
| Log retention | 14 days | 365 days |
| Key | rotation off, 24-hour deletion window | rotation on, 30-day window |

## Deploy and tear down

**This costs money and needs your own Google Cloud project,** and an AWS account for the Cognito pool that issues the test users' tokens.
Every script below is a dry run by default: it prints its steps and calls no cloud. `--si` (yes) acts. Create your budget first: the module
does not create it. Read each script's header before you use `--si`.

```bash
# 1. Once, as the project's owner: the operator account, then the service agents
semana-22/infra/operador.sh --si
semana-22/infra/operador.sh --agentes --si
# 2. The identity on AWS that issues the users' tokens
S19_PERFIL=<profile> semana-22/infra/cognito/desplegar.sh --si
# 3. Google Cloud: dry run, then the real plan (read-only), then the deployment
semana-22/infra/desplegar.sh
semana-22/infra/desplegar.sh --plan
semana-22/infra/desplegar.sh --si
# 4. The teardown, and the inventory (read-only)
semana-22/infra/destruir.sh --si
semana-22/infra/destruir.sh --inventario
S19_PERFIL=<profile> semana-22/infra/cognito/destruir.sh --si
# 5. When you will not deploy again: remove the operator account
semana-22/infra/operador.sh --borrar --si
```

- **The teardown needs two passes.** Cloud Run holds the network's addresses for a while, so run `destruir.sh --si` again about 2 hours
  later. The network costs nothing in between.
- **It is done when the inventory says `"quedan": "nada"`** (nothing left). The [last one](resultados/inventario_corrida_gcp.json), after
  activity 7, says so ([corrida_gcp.md](resultados/corrida_gcp.md#6-teardown-and-inventory)).
- **What stays costs nothing by the hour:** the key rings and keys, the enabled APIs, the default log bucket, the budgets and the operator
  account ([agente_gcp.md](resultados/agente_gcp.md#4-teardown-and-inventory)).
- **Azure:** [`azure_f0.sh`](infra/azure_f0.sh) creates only the two free-tier resources of the guardrail check. `--borrar --si` deletes
  them. Nothing in this repository deploys LegacyBridge on Azure.

## Hand-off to weeks 23 and 24

- **The matrix as a study aid.** Each AWS row in [`matriz.md`](resultados/matriz.md) has its role, its limits and its lab evidence, and the
  contrast with the other clouds shows what the service does by itself. The exam table has ten rows from this week
  ([aip_c01.md](../semana-19/resultados/aip_c01.md)).
- **The figures for the ±20% quote.** Quote v5, its predictions and its check against the bill are in
  [cotizacion_multinube.md](resultados/cotizacion_multinube.md): +3.6% on what was paid, +26.7% before savings.
- **The gaps a client on another cloud must know:** the [matrix's guide](resultados/matriz.md#decision-guide), the
  [security parity](resultados/paridad_seguridad.md#summary) and [Azure's list](resultados/azure.md#5-the-gaps-a-client-must-know).
- **A date to watch:** Claude Haiku 4.5 retires on Google Cloud on 2027-02-28, before the exam's target week.
- **What stays open** at the close of the week is in [cierre.md](resultados/cierre.md#4-what-stays-open).

## Validation per activity

The plan and the preparation were merged in #497.

| Activity | Status | Result | Evidence | PR |
|---|---|---|---|---|
| 1. Hand-off, accounts and prices | closed | The starting point recomputed, prices with source and date, and Claude's quota denied | [linea_base.md](resultados/linea_base.md) | #498 |
| 2. The matrix | closed | 38 rows and a decision guide | [matriz.md](resultados/matriz.md) | #499 |
| 3. Second-cloud design | closed | ADR 0024, the diagram and the security parity | [ADR 0024](../semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md), [paridad_seguridad.md](resultados/paridad_seguridad.md) | #500 |
| 4. Portability, offline | closed | Adapters with AWS as the default, the Terraform module and its scripts | [adaptadores/](adaptadores/), [infra/](infra/) | #501 |
| 5. Foundation on Google Cloud | closed | Deployed, checked and torn down; 22 reference answers equal to AWS's | [fundacion.md](resultados/fundacion.md) | #502 |
| 6. The agent on Google Cloud | closed | 4 of 5 tasks, the same 4 as on AWS; Model Armor alone detected 9 of 18 attacks | [agente_gcp.md](resultados/agente_gcp.md) | #503 |
| 7. Live run | closed | 18 of 20 golden tasks; 49 attack cases, 30 defended and 19 not measured | [corrida_gcp.md](resultados/corrida_gcp.md), [ataques_gcp.md](resultados/ataques_gcp.md) | #504, and #505 for the sanitizer |
| 8. Azure on paper | closed | A design that was never applied, and two services measured alone | [azure.md](resultados/azure.md) | #506 |
| 9. Cost, quote v5 and recommendation | closed | Quote v5, 3.6% from what was paid; the recommendation per cloud; Cloud Run's idle billing fixed | [cotizacion_multinube.md](resultados/cotizacion_multinube.md) | #507 |
| 10. CI, README and criterion 22 | closed | This page, the image scan in CI and the closing evidence | [cierre.md](resultados/cierre.md) | the one that added this page |
