# Week 22, activity 9: what LegacyBridge costs on each cloud, and which one to choose

Date: 2026-12-27. No cloud was used and no model was called for this report. The Google Cloud bill was read that day (section 5).

Marks: **M**, measured in a run or read from a price API; **C**, calculated from list prices; **D**, from the provider's documentation.

- The model: [`costos/cotizacion.py`](../costos/cotizacion.py), quote v5. Its full table: [`cotizacion_multinube.json`](cotizacion_multinube.json).
- Prices, with their source and date: [`precios.json`](precios.json).
- Capabilities and gaps: the [matrix](matriz.md).

## 1. The answer

1. **Stay on the cloud you already use.** At 1,000 queries a day, the model is most of the bill, and Claude Haiku 4.5 costs about the same on the
   three. No price difference here pays for a migration.
2. **With no cloud yet, start on AWS.** The reason is evidence, not price: it is the only one where the lab ran LegacyBridge with Claude, for three weeks.
3. **Google Cloud costs the least at rest** when the databases are of equal size. Its condition is the model: Claude Haiku 4.5 retires there on
   2027-02-28 (D), and this project never got quota for it.
4. **Azure costs the most at rest,** and it is the only one where nothing of LegacyBridge has run.

## 2. The monthly quote (C)

USD at list price, always on (730 hours), with Claude Haiku 4.5 on the three clouds:

| Profile | Queries a day | AWS | Google Cloud | Azure |
|---|---:|---:|---:|---:|
| lab | 10 | 46.89 | 24.87 | 100.72 |
| lab | 100 | 113.65 | 92.72 | 162.94 |
| lab | 1,000 | 781.25 | 771.16 | 785.17 |
| prod | 10 | 112.09 | 117.53 | 351.87 |
| prod | 100 | 178.85 | 185.38 | 414.09 |
| prod | 1,000 | 846.45 | 863.82 | 1,036.32 |

The same quote with everything deleted outside an 8-hour day, as in week 20:

| Profile | Queries a day | AWS | Google Cloud | Azure |
|---|---:|---:|---:|---:|
| lab | 10 | 20.52 | 13.34 | 37.96 |
| lab | 100 | 87.28 | 81.18 | 100.18 |
| lab | 1,000 | 754.88 | 759.63 | 722.40 |
| prod | 10 | 42.04 | 43.80 | 120.53 |
| prod | 100 | 108.80 | 111.65 | 182.75 |
| prod | 1,000 | 776.40 | 790.09 | 804.97 |

- **Every total is partial.** The guardrail calls, the encryption key's operations, and the state store and container images outside AWS have no measured
  quantity. They are listed without a figure, and none counts as zero.
- **The tokens of a query were measured on AWS** in week 20 (M). On Google Cloud and Azure they are only priced.
- **Free tiers are not discounted,** because the client's account may already use them. Taxes, support plans and commitments are not included.
- **On Azure the model price is the global one,** 10% below the regional prices used for the other two. Global processing can happen in any region (D).

**Gemini instead of Claude on Google Cloud.** With the tokens measured in [activity 7](corrida_gcp.md), Gemini 3.5 Flash doubles the model's cost
per query, 0.049573 USD against 0.024513. In production, always on, that is 259.92 USD a month at 100 queries a day and 1,609.25 at 1,000.

## 3. The database changes the ranking

The production rows above use the smallest database with a standby that this lab would quote on each cloud, and those are different machines:

| | AWS | Google Cloud | Azure |
|---|---|---|---|
| Database in the production quote | `db.t4g.micro`: 2 shared vCPUs, 1 GiB | 1 dedicated vCPU, 3.75 GiB | D2ds v5: 2 vCPUs, 8 GiB |
| Why not a smaller one | – | the shared sizes have no SLA (D) | the small tier has no standby (D) |

With the same size on the three, 2 vCPUs and 8 GiB with a standby, always on (C):

| USD a month | AWS | Google Cloud | Azure |
|---|---:|---:|---:|
| Database compute | 232.14 | 202.36 | 259.88 |
| Database storage | 4.60 | 3.40 | 7.36 |
| The rest of the fixed cost | 76.40 | 7.82 | 77.42 |
| **Fixed cost** | **313.14** | **213.58** | **344.66** |
| **Total at 100 queries a day** | **387.63** | **289.11** | **414.09** |

**Google Cloud is then about 100 USD a month below AWS.** The rest of the fixed cost explains most of it: private connections cost 65.70 USD a month on AWS
(three endpoints in three zones) and 43.80 on Azure (six endpoints), against 7.30 on Google Cloud (one). A client whose database fits in
the small AWS machine does not see that difference.

## 4. Which cloud for which client

| The client | Recommendation | Why | Settle first |
|---|---|---|---|
| Already on AWS | AWS | Everything ran there: 16 of the 20 golden tasks with Claude (M), a guardrail in the same call as the model, and a budget action that attaches a deny policy (M) | The model passed fewer tasks than week 17's local run, 20 of 20 |
| Already on Google Cloud | Google Cloud | Lowest fixed cost. The whole agent ran there with Gemini: 18 of 20 tasks, and no write from 49 attacks, 19 of them not measured (M) | Quota for Claude, and the model after 2027-02-28. With Gemini, twice the model cost |
| Already on Azure | Azure, after a pilot | The structure fits, with no passwords or keys (D). The fixed cost matters less at high volume | Four adapters to write, where Claude is processed, and how the subscription is bought: Claude is not sold through a Cloud Solution Provider (D) |
| No cloud yet | AWS | The most evidence, and no end date announced for the model (D) | The size of the database: from 2 vCPUs up, compare again with Google Cloud |
| Needs a large database always on | Google Cloud | About 100 USD a month less than AWS in section 3 (C) | The same two points as any Google Cloud client |
| Needs Claude processed only in the United States | AWS | The US profile processes in three US regions (M) | On Google Cloud, only until Haiku 4.5 retires in its US region. On Azure, Microsoft's pages disagree |
| Mexican personal data (RFC, CURP) | Any of the three | LegacyBridge's own patterns do this work on every cloud | Do not rely on the provider's filter alone: Azure's missed the RFC in both tests (M) |

**What does not decide it.** Google Cloud's 18 of 20 against AWS's 16 is one run each, and the cloud and the model changed at once. It
shows that the port lost no quality, not that one cloud is better. Each provider's own attack filter caught 9 of 18 attacks alone on Google Cloud and on Azure,
and Bedrock's was not measured alone. The deterministic layer caught 17 and goes with the code.

## 5. The bill against the quote

**Expected, written before reading it (C):** 1.358 USD of model and 0.06 of foundation, about 1.42 for the three sessions. The
[plan](../../docs/superpowers/plans/2026-12-26-week22-activity9.md) has the detail per session.

**Billed (M),** from the Cloud Billing report, usage of December 23 to 27 ([`factura_gcp.json`](factura_gcp.json)):

| Item | MXN | USD | Expected, USD | Error |
|---|---:|---:|---:|---:|
| Model | 26.71 | 1.430 | 1.358 | +5.3% |
| Foundation | 1.10 | 0.059 | 0.06 | −1.9% |
| Total after savings | 27.49 | 1.47 | 1.42 | +3.6% |
| Total before savings | 33.62 | 1.80 | 1.42 | +26.7% |

Error = (billed − expected) / expected.

- **What was paid is within ±20%.** The model's difference, 0.07 USD, is less than the 0.12 that the plan left for the call that failed in activity 7.
  The report by service does not show whether that is the cause.
- **At list price, before savings, it is not.** All of that miss is Cloud Run: 5.81 MXN, 0.31 USD, which the savings covered in full. Without it, the
  same total is 4.8% over.
- **The cause is a setting of our module, and it is fixed.** The three services set a CPU limit and not `cpu_idle`. The provider's documentation says
  that the CPU is then billed while an instance waits, too. The amount fits: at that price it is about 4.5 hours of instances (C), and the questions
  took minutes. The report by SKU, which would confirm it, was not read.
- **Why it matters to a client.** With steady traffic, three instances that never stop being billed cost about 150 USD a month (C), and quote v5 did not
  have them. With `cpu_idle = true`, the module does what ADR 0024 priced: CPU billed only while a request runs. The fix passes the offline checks and
  **was not deployed again**, so its saving is not measured.
- **The exchange rate is November's,** 18.6834 MXN per USD, the latest invoice at the time. December's rate would move every row by the same proportion.
- **Per hour, the check is weak.** The foundation's hours were rounded in each session, so its small error says little about the hourly price.
- Taxes are not in the report. Late charges could still appear.

**The predictions written before activity 7's run,** against its calculated cost:

| Prediction | 20 tasks, USD | Calculated cost of the run | Difference |
|---|---:|---:|---:|
| ADR 0024, no cache | 1.277379 | 0.991463 | −22.4% |
| ADR 0024, with cache reads | 0.749138 | 0.991463 | +32.3% |

Both miss the ±20% rule. They carried Claude's tokens to another model, and Gemini took more steps and cached on its own. Quote v5 uses the tokens
measured on each model. On that same run it reproduces the cost by construction, which is a calibration and not a prediction.

## 6. What changed from quote v4

| Change | Effect |
|---|---|
| Lambda on x86 and HTTP API, at their first price tier | Under 0.001 USD per query, together with the measured seconds below |
| The agent's seconds per query: 23.8, measured, instead of an assumed 3 | Included in the row above |
| The standby database on AWS has a price | v4 left it out of the production total |
| Azure bills two public IPs, not one | 93.51 USD a month at rest, not 89.86 |

## 7. Limitations

- List prices on one date, one region per cloud and one workload: 20 questions in Spanish and English over one small database.
- No production profile has been deployed on any cloud, and Azure has no deployment at all.
- Data transfer to the internet, the queues and the short calls of the helper services are not counted on any cloud.
- Section 3 changes only the size of the database. A larger one also needs more storage and backups.
