# Week 22: the teardown, the week's cost and what stays open

Activity 10. Written on 2026-12-27, from files already in the repository, plus the Google Cloud bill that Manuel read that day.
Spanish names: [glossary](../../docs/glossary.md) · [Week 22 plan and log](../Fas5Sema22.md)

**In short:** the last inventory of Google Cloud, on 2026-12-26, found nothing left that costs by the hour. Google Cloud
billed 27.49 MXN for the week after savings, about 1.47 USD, against about 1.42 calculated before reading it.

## 1. Teardown

An inventory is evidence for its date only. It does not say what exists today.

| Google Cloud, after | Date of the reading | `quedan` (what is left) | Unexpected | Not read | Entries allowed to stay |
|---|---|---|---:|---:|---:|
| Activity 5, [inventory](inventario_fundacion.json) | 2026-12-23 | `nada` (nothing) | 0 | 0 | 43 |
| Activity 6, [inventory](inventario_agente_gcp.json) | 2026-12-24 | `nada` | 0 | 0 | 47 |
| Activity 7, [inventory](inventario_corrida_gcp.json) | 2026-12-26 | `nada` | 0 | 0 | 49 |

Each teardown needed a second pass, because Google held an address of the subnet for a time
([activity 5](fundacion.md#4-teardown-and-inventory), [6](agente_gcp.md#4-teardown-and-inventory),
[7](corrida_gcp.md#6-teardown-and-inventory)).

**What stays on Google Cloud, at no hourly cost,** as the last inventory lists it:

- **3 key rings and 3 keys,** with 0 active key versions. Google Cloud never gives back a deleted key's name, so each session has its own.
- **21 enabled APIs** and the `_Default` log bucket.
- **The operator account** `semana22-operador`, with its role bindings, at the time of that inventory. Manuel deleted it later the same day with
  `operador.sh --borrar --si`, and a read-only query confirmed it. A new deployment has to create it again.
- **The `semana22` budget.** The inventory lists only budgets with that name, so it says nothing about `presupuestoD4` (section 5).

**AWS.** The Cognito stack that issued the users' tokens was deleted after activity 6. After activity 7, no Cognito pool was left in its region
([report](corrida_gcp.md#6-teardown-and-inventory)). The reports state this reading; no inventory file holds it.

**Azure.** Nothing of LegacyBridge was deployed. The two free-tier resources of the guardrail check and their group were deleted and purged
([report](azure.md#4-the-guardrail-check-m)). The Cognitive Services provider stays registered, which is free. No inventory file holds this either.

## 2. The week's cost

Marks: **M**, measured; **C**, calculated from list prices; **D**, from documentation. Only the last row comes from a bill.

| Activity | USD | Mark | Authorized (USD) | Source |
|---|---:|---|---:|---|
| 1. Hand-off, accounts and prices | 0; one minimal model probe, about 0.00001 | C | – | [linea_base.md](linea_base.md) |
| 2. The matrix | 0: no resource, no model call | – | – | [matriz.md](matriz.md) |
| 3. The design | 0: planned at $0, on paper | – | – | [plan](../Fas5Sema22.md) |
| 4. Adapters and Terraform, offline | 0: no cloud call | – | – | [log](../Fas5Sema22.md#log) |
| 5. The foundation | about 0.02 | C | 0.50 | [fundacion.md](fundacion.md#5-cost) |
| 6. The agent | about 0.22 | C | 1.00 | [agente_gcp.md](agente_gcp.md#5-cost) |
| 7. The 20 golden tasks and the attacks | about 1.19 | C | 3.00 | [corrida_gcp.md](corrida_gcp.md#7-cost) |
| 8. Azure | 0 expected, inside the free tiers | D | – | [azure.md](azure.md#4-the-guardrail-check-m) |
| 9. The quotation | 0 of cloud | – | – | [plan](../../docs/superpowers/plans/2026-12-26-week22-activity9.md) |
| **Google Cloud, expected** | **about 1.42** | C | | [cotizacion_multinube.md](cotizacion_multinube.md#5-the-bill-against-the-quote) |
| **Google Cloud, billed after savings** | **1.47** (27.49 MXN) | M | | [factura_gcp.json](factura_gcp.json) |

- **The parts of the 1.42 (C):** 1.358 of model (0.197 in activity 6 and 1.161 in activity 7) and 0.06 of foundation (0.02 in each session).
  The rows above were rounded in their own reports, so adding them does not give exactly the same figure.
- **The bill in dollars uses November's exchange rate,** the latest invoice at the time. Before savings the usage was 33.62 MXN: Cloud Run had 5.81 that
  the savings covered, because it was billed while idle ([section 5 of the quote](cotizacion_multinube.md#5-the-bill-against-the-quote)).
- **Cognito on AWS** is expected at 0 inside its free tier, and at most 0.03 USD outside it in activity 6. Its bill was not read.
- **Paid checks on GitHub are apart.** The `regresion` check ([workflow](../../.github/workflows/evals-semana-06.yml)) calls the Anthropic API.
  It is estimated at [up to 0.07 USD per push](../../semana-21/resultados/cierre.md), not measured. Week 17's check
  ([workflow](../../.github/workflows/eval-semana-17.yml)) also calls it, when a change touches its paths. No amount is stated there.

## 3. Manuel's decisions

From the [log](../Fas5Sema22.md#log) and the activity plans:

- **Model.** Claude first, on 2026-12-22. Its quota was denied, so Gemini 3.5 Flash ran instead: the cloud and the model changed at once.
- **Accepted gap.** Firestore stays on Google's default encryption in the lab.
- **Spending caps.** 0.50 USD for activity 5, 1.00 for activity 6 and 3.00 for activity 7. The spend cap budget went up to 100 MXN for activity 7.
- **Attacks.** The 49 cases with a pair on AWS. The sanitizer finding was fixed in a pull request of its own, because it changes both clouds.
- **Azure.** The live guardrail check on two free-tier resources, and one Semgrep exception, on the queue-logging rule
  ([`main.tf`](../infra/azure/main.tf)).
- **Quotation.** Its [plan](../../docs/superpowers/plans/2026-12-26-week22-activity9.md) on 2026-12-26, and the recommendation per cloud on 2026-12-27.

## 4. What stays open

- **Security gaps of the port.** [paridad_seguridad.md](paridad_seguridad.md#summary) counts 14 gaps over 58 rows, with 20 rows not ported. In the lab,
  none is above low. In production, the sign-in settings (T1.5) are high; the shared rate limit (T1.6), Firestore's encryption (T2.1), the single
  database reader (T4.4), the missing service perimeter (T9.1) and the reach of the spend cap (T11.2) are medium.
- **Attack cases not measured: 19 of 49.** They are not counted as defenses ([ataques_gcp.md](ataques_gcp.md#1-the-result)). The sanitizer's fix was
  checked offline and not run live again.
- **Claude never ran on Google Cloud.** The project has no quota for it ([linea_base.md](linea_base.md), section 9).
- **The Cloud Run fix was not deployed.** `cpu_idle` is set in the module and checked offline. Its saving is not measured.
- **Azure has no port.** The adapters for Foundry, Cosmos DB, the queue and Application Insights are not written. Neither are the one-message worker
  and the token check in the tools service ([azure.md](azure.md#2-the-design)). No real `terraform plan` was run.
- **Week 21's three scanner findings, outside this system.** Two are from Semgrep (RSA key size in the test issuers of weeks 14 and 17) and one is
  from osv-scanner (`transformers` in garak's isolated environment). This week did not change those files
  ([week 21, section 4](../../semana-21/resultados/cierre.md#4-scanner-findings-left-open)).

## 5. Budgets

From decision H3 of the [activity 10 plan](../../docs/superpowers/plans/2026-12-27-week22-activity10.md):

| Budget | What it does | At the close |
|---|---|---|
| `presupuestoD4` | A spend cap: it can pause the model service | Stays |
| `semana22` | Alerts only | **Planned, not done:** Manuel deletes it after the merge |

## Limitations

The bill was read one day after the last session: late charges could still appear, and taxes are not in it. The state of each cloud is the one on the dates above.
