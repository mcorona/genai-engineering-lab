# Week 22, activity 9: cost, quote v5 and the recommendation per cloud — implementation plan

> **For agentic workers:** read the decisions first. Nothing here deploys or calls a model. Task 4 needs a figure that only
> Manuel can read.

**Goal:** one quote model for AWS, Google Cloud and Azure; its Google Cloud figures checked against the real bill; and one table
that says which cloud suits which client.

**Starting point:** the quote model of weeks 19 and 20 ([`modelo.py`](../../../semana-19/costos/modelo.py), v1 to v4, AWS only);
the prices in [`precios.json`](../../../semana-22/resultados/precios.json); the reports of
[activity 5](../../../semana-22/resultados/fundacion.md), [activity 6](../../../semana-22/resultados/agente_gcp.md),
[activity 7](../../../semana-22/resultados/corrida_gcp.md) and [activity 8](../../../semana-22/resultados/azure.md); and the
[matrix](../../../semana-22/resultados/matriz.md).

## Decisions for Manuel

| # | Decision | Proposal | Why |
|---|---|---|---|
| G1 | Where quote v5 lives | A new module, `semana-22/costos/cotizacion.py`, that reuses week 19's model without changing it | The week's plan says to update week 19's file. Its v1 to v4 figures are pinned by tests and published, and the code of weeks 13 to 21 does not change without Manuel's decision |
| G2 | The bill | Manuel opens the Cloud Billing report once, from the evening of 2026-12-28, and shares the cost per service | Google Cloud has no cost API without a BigQuery export, and this project has none. Charges take 24 to 48 hours to settle, and activity 7 ran on the afternoon of 2026-12-26 |
| G3 | Hours in the client quotes | Two columns: 8 hours a day, as in week 20, and all month (730 hours) | The first keeps the comparison with week 20. The second is what a client with a system that is always on would pay, and it is where the clouds differ most |

## Expected bill, written before reading it

Calculated (C) from the tokens and hours of each session, at list price, before credits and taxes:

| Session | Model, USD | Foundation, USD |
|---|---:|---:|
| Activity 5, 2026-12-23 | 0 | 0.02 |
| Activity 6, 2026-12-24 | 0.197 | 0.02 |
| Activity 7, 2026-12-26 | 1.161 | 0.02 |
| **Total** | **1.358** | **0.06** |

**About 1.42 USD in all.** The model may add up to 0.12, for the call that failed in activity 7. The foundation hours are rounded, so
its line can miss by more in relative terms and by cents in absolute ones. Other services are expected inside their free tiers.

**The predictions written before activity 7's run, against its calculated cost (0.991463 USD for the 20 tasks):**

| Prediction | USD | Difference |
|---|---:|---:|
| ADR 0024: week 20's tokens at Gemini's price, no cache | 1.277379 | −22.4% |
| ADR 0024: the same tokens, with cache reads | 0.749138 | +32.3% |
| Activity 7's plan: activity 6's ratio on five tasks | 0.87 to 1.07 | +14.0% to −7.3% |

Difference = (calculated − predicted) / predicted. Both ADR figures miss the ±20% rule: they carry Claude's tokens to another
model. So v5 needs the tokens measured on each model. Once it has them, its error on this run is a calibration, not a prediction,
and the report must say so. The bill then checks the prices and the services that the model leaves out.

**G1, G2 and G3 approved by Manuel on 2026-12-26, and the recommendation per cloud (section 4 of the report) on 2026-12-27.**

## Prices found for task 2 (read on 2026-12-26)

USD at list price, in the region of each design. One agent per cloud found them; the prices that quote v5 uses were read again at the
source before going into `precios.json`.

| Item | AWS, us-east-1 | Google Cloud, us-central1 | Azure, West US 3 |
|---|---|---|---|
| Smallest database with a standby, per hour | 0.032 (`db.t4g.micro` Multi-AZ, SKU RGZ43Q28J3F87JYA) | 0.021 (`db-f1-micro`), no SLA and not for production; dedicated: 0.0826 per vCPU and 0.014 per GiB | 0.356 (two D2ds v5 at 0.178): the small tier has no standby |
| Its storage, per GB a month | 0.23 (SKU J7S7KD4WFDNQWKNX) | 0.34 | 0.23 (0.115 for each copy) |
| Haiku 4.5 | Active, no end date | **Retires on 2027-02-28**, no replacement named on its page | GA, no end date |

- **AWS, first tier:** Lambda x86 0.0000166667 per GB-second (SKU TG3M4CAGBA3NYQBH); HTTP API 1.00 per million (SKU FC2TWT2UEPTBKVBX).
- **Gemini 3.5 Flash on Google Cloud:** retires on 2027-05-19 or later.
- **Correction to activity 8:** an external Container Apps environment pays for two public IPs, one for egress and one for ingress
  ([Microsoft's network page](https://learn.microsoft.com/en-us/azure/container-apps/custom-virtual-networks)). The design is external,
  so its cost at rest is 93.51 USD a month (C), not 89.86. `azure.md` is corrected in this activity.
- **The bill:** Google says that costs usually appear within a day, sometimes later. The cost table shows the exchange rate, and its CSV
  holds the billing account ID, so the file is neither shared nor committed.

## Design choices

- **Same workload on the three clouds:** Haiku 4.5 with week 20's tokens, measured on AWS and priced on the other two. Gemini 3.5
  Flash with activity 7's tokens is a separate row, measured on Google Cloud.
- **Every line keeps its mark:** M, D, C, or N with no amount. A total with an N line is shown as partial, never as complete.
- **Volumes:** 10, 100 and 1,000 queries a day, lab and production, as in week 20.
- **Free tiers are shown apart,** because they belong to the billing account and the client may already use them.
- **Two corrections on the AWS side:** Lambda and HTTP API at their first tier (week 19 took the cheapest one), and Lambda on x86,
  as deployed.
- **Production databases:** the standby instance has no price on AWS (N since week 19). Its price is read for the three clouds, or
  the line stays N on all of them, so that no cloud looks cheaper only because a price is missing.
- **Dates that change the recommendation:** Google lists the retirement of Haiku 4.5 for 2027-02-28. Its terms on the three
  clouds are read again before writing the table.

## Constraints

- ub-mode and sec-mode; US English; `docs/tests` before every commit.
- No project, billing account or subscription identifier in the repository. The report's export is not committed: only the cost
  per service.
- If v5 misses the bill by more than ±20%, the model is fixed and both versions stay visible. The number is never adjusted.

## Tasks

- [x] **1. Scope and expected bill.** The sources, the decisions and the two tables above, before anyone reads the bill.
- [x] **2. Missing prices.** Lambda x86 and HTTP API at the first tier, standby databases on the three clouds, and the retirement
  dates of the model. Price lists and public pages only.
- [x] **3. Quote v5 (G1, G3).** Tests first: a provider parameter, the same line format as v4, N lines out of the total, an unknown
  provider rejected, and v1 to v4 unchanged.
- [x] **4. The bill (G2).** Cost per service, credits apart, the currency and its exchange rate, and the error per query and per hour.
  Read on 2026-12-27: +3.6% on what was paid. It also showed Cloud Run billed while idle, and the module is fixed.
- [x] **5. The report.** `semana-22/resultados/cotizacion_multinube.md`: the bill, the client quotes and the recommendation per cloud.
- [ ] **6. Close.** Gates, security review, PR, checks and merge.

Task 2 comes before task 3. Task 4 waits for the bill, and tasks 2, 3 and most of 5 do not depend on it.

**Cost:** $0 of cloud. The PR's paid check costs at most 0.07 USD per push.
