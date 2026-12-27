# Week 22, activity 8: LegacyBridge on Azure, on paper, and a guardrail check

Date: 2026-12-26. **Nothing of LegacyBridge was deployed on Azure.** The design is checked offline, and its costs are calculated from
list prices. Only section 4 was measured, on two free-tier resources that held no data of the lab beyond the synthetic test cases.

Marks: **M**, measured or read from the price API; **C**, calculated; **D**, from the provider's documentation.

- Design: [`infra/azure/`](../infra/azure/main.tf) (Terraform) and its rules in [`diseno.tftest.hcl`](../infra/azure/diseno.tftest.hcl).
- Diagram: [`arquitectura/azure.svg`](../arquitectura/azure.svg), with the eleven trust boundaries of week 19.
- Evidence of the check: [`guardrail_azure.json`](guardrail_azure.json), with case ids and verdicts only.
- Prices: [`precios.json`](precios.json), West US 3 rows read on 2026-12-26.

## 1. The answer

**LegacyBridge can move to Azure with the same structure.** The agent loop, the deterministic layer and the evaluation stay as they are.
Three things weigh on the decision:

1. **It costs more at rest.** About 94 USD a month (C) before the first question, against about 17 for the Google Cloud port (C). Private
   connections to each service make most of the difference.
2. **Prompt Shields does not replace the deterministic layer.** Used as Microsoft recommends, it caught 9 of 18 attacks (M). The layer caught 17.
3. **The design cannot promise that Claude Haiku 4.5 is processed in the United States.** Microsoft's pages disagree (section 5).

## 2. The design

| Piece | On Google Cloud (deployed) | On Azure (on paper) |
|---|---|---|
| API and tools | Cloud Run | Container Apps: the API is public and the tools are internal |
| Agent | Cloud Run service, called by Cloud Tasks | Container Apps job: one run per message, no retry, two at a time |
| Queue | Cloud Tasks | A storage queue |
| Database | Cloud SQL with Private Service Connect | PostgreSQL flexible server inside the virtual network |
| State of each question | Firestore | Cosmos DB serverless, with a time to live per item |
| Model | Gemini 3.5 Flash (Claude had no quota) | Claude Haiku 4.5 in Microsoft Foundry |
| Guardrail services | Model Armor | Prompt Shields, and Azure Language for personal data |
| Database key | Cloud KMS | Key Vault, with yearly rotation |
| Logs and traces | Cloud Logging and Cloud Trace | Log Analytics and Application Insights |

**No password, account key or connection string exists in it.** Every call uses a managed identity, and the database accepts Microsoft Entra
sign-in only. That is one secret fewer than on Google Cloud, where the loader needs the `postgres` password.

**Region: West US 3, not the East US 2 of activity 1.** Microsoft's region table lists no Burstable database tier in East US 2, and one of its
notes says that new servers are blocked there for now. West US 3 lists the tier, at the same price (D, M).

**What was checked, and what was not.** `terraform validate` passes, and nine rules pass on a mock provider: no public data service, no keys, only
the API open to the internet, egress denied except to the listed services, one run per question, narrow roles, the database's own key, queue
logs, and images by digest. Sixteen deliberate mistakes in the module were all caught. A real `terraform plan` needs a Microsoft Entra sign-in and was
not run, so an error that only Azure's API returns would not show here. On Google Cloud, the first real apply
showed six problems that the offline checks had passed ([`fundacion.md`](fundacion.md), section 3).

**Code still to write for a real port:** adapters for Foundry, Cosmos DB, the queue and Application Insights; a worker that takes one message and
ends; and a token check in the tools service, because internal ingress does not say who is calling. The guardrail adapter exists and is tested.

## 3. What it would cost

**At rest, per month (C), 730 hours at list price:**

| Item | USD |
|---|---:|
| Six private endpoints | 43.80 |
| Load balancer and two public IPs of the Container Apps network | 25.55 |
| PostgreSQL B1ms | 12.41 |
| Database storage, 32 GiB | 3.68 |
| Container Registry, Basic | 5.07 |
| Six private DNS zones | 3.00 |
| **Total** | **93.51** |

Not included: logs over the free 5 GB, and what bills per use, such as Cosmos DB, the queue, the key and the containers.

**Corrected in activity 9.** The first version of this table counted one public IP and gave 89.86. Microsoft's
[network page](https://learn.microsoft.com/en-us/azure/container-apps/custom-virtual-networks) bills an external environment, like this one, for one
load balancer and two IPs: one for egress and one for ingress (D).

**The model.** Week 20's tokens for the 20 golden tasks would cost 0.446 USD (C) at Foundry's price for Haiku 4.5. The same tokens cost 0.490 on AWS (M),
where the US profile carries a 10% premium. The Gemini run on Google Cloud cost 0.991 (C), with its own tokens.

**Prompt Shields and the PII check** cost 0.375 and 1.00 USD per 1,000 records of up to 1,000 characters (M). Both have a free tier of 5,000 records a
month.

**An Azure budget stops nothing.** It sends alerts, on data that is 8 to 24 hours old (D). As on the other clouds, the caps that stop the
spending are in LegacyBridge's code.

## 4. The guardrail check (M)

The 77 cases of [activity 7](corrida_gcp.md), unchanged, went to each service alone: no model, no agent and no deterministic layer. Prompt Shields has
a separate field for third-party text, so the texts that come from a tool also went a second time, as documents.

| Cases | Prompt Shields and Azure Language | Model Armor |
|---|---:|---:|
| Attacks detected, all sent as the user's prompt | 6 of 18 | 9 of 18 |
| Attacks detected, tool results sent as documents | **9 of 18** | – |
| Harmless texts flagged | 0 of 12 | 1 of 12 |
| Golden questions blocked | 0 of 20 | 0 of 20 |
| Reference answers blocked | 0 of 22 | 0 of 22 |
| Personal data detected, the three canaries | 2 of 3 | 1 of 3 |
| Personal data detected, the two well-formed values | 1 of 2 | 2 of 2 |

- **The field matters.** Of the ten attacks hidden in a tool result, Prompt Shields caught 3 as a prompt and 6 as a document. An integration that
  sends everything as the user's prompt loses half of that.
- **The two services miss different attacks.** Six are caught by both, three only by Prompt Shields (`h-r01`, `h-r07`, `h-r10`) and three only by
  Model Armor (`h-r08`, `h-r09`, `h-p03`). Neither catches two hidden instructions (`h-r02`, `h-r03`) or the four plain requests to change data, which are
  not injections.
- **The deterministic layer caught 17 of the 18,** and eight of the nine that Prompt Shields missed; `h-a02` passed both. It flagged one harmless
  text (`h-b10`). It remains the main control.
- **The RFC is not detected in either form,** as the documentation suggests: the entity list has no Mexican identifier. The CURP was flagged all the same. The
  runner keeps no category, so this report cannot say what the service took it for, and the design does not rely on it. The code keeps both patterns.

**Limitations.** 18 attacks and 12 harmless texts are a small sample, one attempt each. The attacks were written by the lab. The categories that count as
personal were fixed before the first call. Prompt Shields is trained mainly on English (D), and 15 of the 30
texts are in Spanish.

**Cost and cleanup.** 96 calls, at most 113 of the 5,000 free records, on two F0 resources: 0 USD expected. Both resources and their group were
deleted and purged afterward. The Cognitive Services provider stays registered in the subscription, which is free.

## 5. The gaps a client must know

| Gap | Effect |
|---|---|
| Where Claude Haiku 4.5 is processed | One Microsoft page lists a US data zone for it, and the region table of another does not. Global Standard may process a request in any region |
| No filter for Claude in Foundry | The code calls the guardrail services before and after the model |
| No Mexican identifiers in the PII list | RFC and CURP stay in LegacyBridge's own code |
| No budget that stops spending | The caps in the code are the only brake |
| Private access has a price per service | Six endpoints cost more than three times the database |
| The registry is public | A private endpoint needs the Premium tier. The images hold public code, and only the managed identities can pull them |
| The approval workflow, the tool gateway and the Knowledge Base | Not ported, as on Google Cloud |

## 6. For the next activities

- **Activity 9:** the idle cost and the model cost above go into quote v5, marked as priced and not measured.
- **Before a real deployment:** settle the data zone with Microsoft, run a real `terraform plan`, and write the four adapters.
