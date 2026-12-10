# Week 20: the week's cost, and the teardown's final inventory

Activity 10, step 4. [Glossary](../../docs/glossary.md) · [Week 20 plan](../Fas5Sema20.md)

## 1. The week's total, from Cost Explorer

One `GetCostAndUsage` call on 2026-12-10, with Manuel's OK (0.01 USD), from
[`cierre/costo_semana.py`](../cierre/costo_semana.py): the whole account, MONTHLY, `UnblendedCost`, grouped by service
and record type, over 2026-11-24 to 2026-12-10 UTC. The result is [costo_semana.json](costo_semana.json) and the
ledger [costo_semana_llamadas.json](costo_semana_llamadas.json). December's figures were still Estimated when read.

| | USD |
|---|---|
| **Usage (gross)** | **6.015572** |
| Support | 27.389282 |
| Tax | 0 |
| Credits | −33.404854 |
| **Net** | **0** |

**Not in this window:** activity 1's corrected run ran on 2026-11-23, from 22:36 to 22:46 UTC, a day week 19's own
call already holds ([`semana-19/resultados/costo_semana.json`](../../semana-19/resultados/costo_semana.json)). Its
model cost, 1.008147 USD, is reported from its spans ([linea_base.md](linea_base.md)), so no day is counted twice.

**Usage by service:**

| Service | USD |
|---|---|
| Claude Haiku 4.5 (Amazon Bedrock Edition) | 2.545965 |
| Amazon Virtual Private Cloud | 1.170002 |
| Amazon Relational Database Service | 0.723355 |
| Claude Sonnet 4.6 (Amazon Bedrock Edition) | 0.691958 |
| Amazon Bedrock | 0.634861 |
| AWS Cost Explorer | 0.11 |
| AWS Key Management Service | 0.097491 |
| AWS Secrets Manager | 0.021839 |
| Amazon Simple Storage Service | 0.015469 |
| AmazonCloudWatch | 0.002831 |
| Amazon API Gateway | 0.001375 |
| Amazon DynamoDB | 0.000366 |
| Amazon Bedrock AgentCore | 0.00006 |
| Lambda, Step Functions, Cognito, X-Ray, SNS, Glue, CloudFormation, Budgets | 0 |

- The model lines (Haiku 4.5 and Sonnet 4.6) are 3.237923 USD, 53.8% of the gross. Sonnet 4.6 is R1's escalations
  (activity 4); routing stays off.
- The fixed lines while a stack was up (VPC, RDS, KMS, Secrets Manager) are 2.012687 USD, 33.5%.

**Finding: a Support charge of 27.389282 USD.** It is not a service's usage: it is a paid AWS Support plan, and it is
4.6 times the week's usage. The record type does not say when it began; the technical support case of 2026-12-04
(batch inference, [batch.md §4.3](batch.md#43-batch-refused-at-creation-by-the-account)) is the likely trigger. Credits
cover it this week, but a support plan bills every month. Whether to keep it is Manuel's decision.

## 2. Authorized against real, activity by activity

Each row's real figure is the one its own report gives, from Cost Explorer or, where it had none, from the spans or
the Price List.

| Activity | Authorized | Real (USD) | Source |
|---|---|---|---|
| 1. Baseline, the corrected run | cap 2.50 (model) | 1.008147 (model, spans; 2026-11-23, in week 19's call) | [linea_base.md](linea_base.md) |
| 2. Cost attribution | cap 0.40 (model); about 0.28 with the stacks and Cost Explorer | 0.0985182 (model; the stacks' hours not split out) | [atribucion.md §4](atribucion.md#4-the-small-run-2026-11-24) |
| 3. Prompt caching | 0.73 to 1.34 | 0.6805408 (the day's `proyecto`, Cost Explorer) | [cache.md §6](cache.md#6-cost-explorer-and-the-teardown) |
| 4. Model routing | caps 1.50 (R0) and 2.50 (R1), model | 2.179436 (model 1.758904, infrastructure 0.420532) | [ruteo.md §6](ruteo.md#6-the-decision-step-8-haiku-45-alone-the-router-stays-off) |
| 5. Batch inference | 0.867882 (step 3) and a judge cap of 0.34 | 0.222277; the judge not measured | [batch.md §7](batch.md#7-cost-authorized-against-real) |
| 6. Capacity | cap 0.68 | **0.918169, +35% over the cap** | [capacidad.md §8](capacidad.md#8-live-test-and-real-cost) |
| 7. Traces | about 0.35, cap 0.50 | 0.468353 (+33.8% over the estimate, under the cap) | [trazas.md §8](trazas.md#8-cost-of-the-run) |
| 8. The dashboard and the alarms | about 0.018, cap 0.10 | at most 0.005930 (Price List) | [tablero.md §6](tablero.md#6-cost) |
| 9. Optimized run | about 0.74, high 1.49; model cap 1.50 | 0.652595 (`proyecto`, Cost Explorer) | [optimizado.md §7](optimizado.md#7-cost-explorer-the-real-cost-of-the-activity) |

- **Over its cap: activity 6**, 0.918169 against 0.68 (+35%), because two live attempts and a paused deploy kept the
  stacks up longer than planned; Manuel accepted it. Activity 7 passed its estimate (+33.8%), not its cap.
- **Activities 2 to 9 in their own reports: 5.225819 USD**, against the call's gross of 6.015572 for the same days.
  The 0.789753 USD between them is not attributed to an activity: the hours of stacks left up between or after
  sessions, activity 2's stack hours, activity 5's judge (its Nova Pro usage is not under the tag), the Cost Explorer
  calls not counted in a report, and the bootstrap's untagged key. The split is not verified.

## 3. The final inventory

[`semana-19/infra/inventario.py`](../../semana-19/infra/inventario.py) with the read-only operator (`semana19-lectura`)
on 2026-12-10, saved redacted as [inventario_final.json](inventario_final.json): the key IDs cut to their first 8
characters, as the inventory itself writes them, and the IDs of the resources already gone replaced by their count.

- **`"quedan": "nada"`** ("nothing left"), with 0 unexpected resources and no category left unmeasured.
- **What is allowed to remain:**
  - the read-only role `semana19-lectura`, which reads this inventory;
  - 8 KMS keys in `PendingDeletion`, deleted between 2026-12-11 and 2026-12-16 (a key pending deletion is not
    billed, per the KMS pricing page);
  - 68 entries the Resource Groups Tagging API still lists for resources that no longer exist (it lags behind the
    deletions).
- **`semana19-control` is gone:** the last teardown ran with `--todo` (2026-12-09), so the budget, the dashboard and
  the alarms were deleted with it. They come back with the next `desplegar.sh`.
