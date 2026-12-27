# Week 22, activity 8: Azure on paper, and a guardrail check — implementation plan

> **For agentic workers:** read the decisions first. Tasks 1 to 4 and 6 to 7 create nothing in Azure and cost $0. Task 5
> needs Manuel's explicit OK.

**Goal:** the design LegacyBridge would use on Azure, with its prices, its limits and its gaps, in Terraform that is checked
without credentials. With Manuel's OK, week 21's guardrail cases also go through Prompt Shields.

**Starting point:** the Azure column of [`matriz.md`](../../../semana-22/resultados/matriz.md), which is documented for every
row; the Azure rows of [`precios.json`](../../../semana-22/resultados/precios.json), read on 2026-12-22; ADR 0024 and its
Google Cloud module, whose components the design mirrors. The account is a pay-as-you-go subscription with no spending
limit. On 2026-12-22 it held no resources and no budgets.

## Decisions for Manuel

| # | Decision | Proposal | Why |
|---|---|---|---|
| F1 | The live guardrail check | Yes, on the two free F0 tiers: Azure AI Content Safety (Prompt Shields) and Azure AI Language (PII) | It is the only Azure figure this week can measure. Each free tier has its own quota of 5,000 records a month; Content Safety stops at its quota, with no overage. Language's page says that usage is throttled there |
| F2 | Who creates and deletes the two resources | Manuel runs one script to create them and one to delete them | They are the first resources in that subscription, which has no spending limit |

Without F1 the activity still closes: the guardrail row stays documented, not measured.

**Size of F1.** The same 77 cases as on Google Cloud, 15,408 characters in total: about 77 calls and fewer than 200 records.

## Design choices, to be argued in the report

- **Compute:** Azure Container Apps on the Consumption plan, because it runs the four images of the Google Cloud port.
- **Model:** Claude Haiku 4.5 in Microsoft Foundry, for the same model as on AWS. The provider's pages disagree on whether it has a US
  Data Zone. Until that is settled, the design does not promise processing in the United States; Haiku 5.5 does offer that zone.
- **Data and state:** PostgreSQL flexible server with Microsoft Entra authentication and no public access; Cosmos DB serverless for
  the queries, with time to live.
- **Region:** East US 2, where the prices were read. Its Burstable database tier is priced but shown as unavailable, so this is rechecked.
- **Safety:** the deterministic layer stays, and Prompt Shields is called from the code, because Foundry does not filter Claude.

## Constraints

- ub-mode and sec-mode; US English; `docs/tests` before every commit; no subscription, tenant or resource identifier in the
  repository or in printed output.
- Every price carries its source, its date and its mark. Azure is priced and documented, and only F1 can be marked as measured.
- The Terraform never runs `apply`. Its checks use an empty Azure CLI folder, so they cannot reach the subscription.

**Checked before planning:** with `azurerm` 5.16.0 (published on 2026-12-03) and Terraform 1.17.2, `validate` works offline, and `plan`
does not: the provider asks Microsoft Entra for a token first. `terraform test` with a mock provider does plan offline, so the
design's rules are written as tests there. A mock cannot show an error that only Azure's API would return.

## Tasks

- [x] **1. Scope and feasibility.** The recorded prices, the matrix, the offline Terraform check above and the size of F1.
- [ ] **2. Prices and limits read again.** The pricing API for the rows the design uses, and the provider's pages for the open
  points: the Haiku 4.5 data zone, the database tier in East US 2 and Prompt Shields in Spanish.
- [ ] **3. The design.** `semana-22/arquitectura/azure.mmd` and its SVG, with the eleven trust boundaries of week 19.
- [ ] **4. The Terraform module.** `semana-22/infra/azure/`, pinned, with `validate` and tests: no public database access, no
  keys or passwords, private endpoints where the tier allows them, and tags. A job in `eval-semana-22`.
- [ ] **5. The guardrail check (F1 and F2).** An adapter for Prompt Shields that fails closed, tested first; the same cases, oracles
  and denominators as Model Armor; then the deletion, and a read-only inventory at "nada".
- [ ] **6. The report.** `resultados/azure.md`: design, monthly cost at rest and per 20 tasks, limits, gaps, and the guardrail
  table next to Model Armor and the deterministic layer. The Azure rows of the matrix are updated.
- [ ] **7. Close.** Gates, security review, PR, checks and merge.

Tasks 3 and 4 follow task 2. The adapter of task 5 touches separate files and can run in parallel with them.
