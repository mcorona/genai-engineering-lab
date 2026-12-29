# Week 21: the week's cost, the final inventory and the open scanner findings

Activity 10. [Glossary](../../docs/glossary.md) · [Week 21 plan](../Fas5Sema21.md) · [Week 21 README](../README.md)

## 1. The week's total, from Cost Explorer

One `GetCostAndUsage` call at 2026-12-23T00:00:50Z (the evening of 2026-12-22 in Guadalajara), with Manuel's OK
(0.01 USD), from [`cierre/costo_semana.py`](../cierre/costo_semana.py): the whole account, MONTHLY, `UnblendedCost`,
grouped by service and record type, over [2026-12-11, 2026-12-23) UTC. The result is
[costo_semana_cierre.json](costo_semana_cierre.json) and the ledger
[costo_semana_cierre_llamadas.json](costo_semana_cierre_llamadas.json).

| | USD |
|---|---|
| **Usage (gross)** | **1.902103** |
| Credits | −1.902103 |
| **Net** | **0** |

The week's cap was 10 USD.

**Still an estimate.** The figures were marked Estimated when read, 50 seconds after the last day of the window ended and
about 19 hours after the last teardown (2026-12-22, 05:16 UTC). AWS may still adjust them. The model line looks complete:
Haiku 4.5 is 0.814932 USD, and the four runs that used it add up to 0.814879 (round 1, the router's Haiku leg, the gold
tasks and round 2's attacks).

**Not to be added to the two earlier calls.** The snapshots of 2026-12-19 ([costo_semana.json](costo_semana.json),
0.377634 USD gross over [2026-12-11, 2026-12-19)) and 2026-12-21
([costo_semana_20261221.json](costo_semana_20261221.json), 0.814825 USD gross over [2026-12-19, 2026-12-26)) cover days
this call covers again. This call alone is the week's total.

**Usage by service:**

| Service | USD |
|---|---|
| Claude Haiku 4.5 (Amazon Bedrock Edition) | 0.814932 |
| Amazon Virtual Private Cloud | 0.470001 |
| Amazon Relational Database Service | 0.290391 |
| Amazon Bedrock | 0.208026 |
| AWS Key Management Service | 0.077957 |
| AWS Cost Explorer | 0.02 |
| AWS Secrets Manager | 0.009087 |
| Amazon Simple Storage Service | 0.006692 |
| AWS Payment Cryptography | 0.0042 |
| Amazon API Gateway | 0.000587 |
| Amazon DynamoDB | 0.00023 |
| Lambda, Step Functions, Cognito, CloudWatch, SNS, Glue, CloudFormation, Budgets | 0 |

- The fixed lines while a stack was up (VPC, RDS, KMS, Secrets Manager) are 0.847436 USD, 44.6% of the gross.
- **Cost Explorer** shows the two earlier calls. This one, 0.01 USD, is not in its own result.
- **Payment Cryptography** is not a service the lab uses. In `us-east-1`, CloudTrail holds only `ListKeys` and
  `ListAliases` calls (4 events, on 2026-12-11 and 2026-12-16), which fits the read-only sweeps of the account after a
  teardown. Other regions were not checked.
- **Not in this total: the paid evals in CI.** They run through the Anthropic API, outside this AWS account. The
  `regresion` check is estimated at up to 0.07 USD per push and is not measured here.

## 2. Authorized against real, activity by activity

Each real figure is the one its own page gives. The hours of the stacks are not split by activity.

| Activity | Authorized or estimated (USD) | Real (USD) | Source |
|---|---|---|---|
| 1, 2, 3, 6, 7 and 9 | 0 | 0 of model: offline or against local models | [Week 21 README](../README.md#validation-per-activity) |
| 4. Live round 1 | cap 6.123691 | 0.065778 (model, from the spans of 51 runs) | [ronda1.md](ronda1.md) |
| 5. The router A/B | estimate 0.085, cap 0.50 per leg | 0.05514928 (model, from recorded tokens) | [inyeccion.md](inyeccion.md#cost-and-interpretation) |
| 8. The gold tasks | cap 1.84 | 0.555225 (model, 22 invocations, 2 of them warm-ups) | [ronda2.md §8](ronda2.md#8-cost-partial) |
| 8. Live round 2, the attacks | high estimate 6.750635 | 0.141825915 (model, 54 of 84 cases) | [ronda2.md §8](ronda2.md#8-cost-partial) |
| 8 and 10. Cost Explorer | 0.01 per call | 3 calls | the three ledgers |

- **No activity passed its cap.** Round 2's attacks are not comparable with their estimate, because 30 of the 84 cases
  never ran.
- **The gold tasks cost 14.8% less than their central estimate**, 0.555225 USD against 0.6519.
- **The model figures above add up to 0.817978 USD.** The other 1.084125 USD of the gross are the hours of the stacks, the
  Guardrail, the embeddings, storage and the Cost Explorer calls. That split is not verified.

## 3. The final inventory

[`semana-19/infra/inventario.py`](../../semana-19/infra/inventario.py) with the read-only operator (`semana19-lectura`)
on 2026-12-22, saved redacted as [inventario_final.json](inventario_final.json): the key IDs cut to their first 8
characters, and the IDs of the resources already gone replaced by their count.

- **`"quedan": "nada"`** ("nothing left"), with 0 unexpected resources and no category left unmeasured.
- **What is allowed to remain:**
  - the read-only role `semana19-lectura`, which reads this inventory;
  - 6 KMS keys in `PendingDeletion`, deleted between 2026-12-23 and 2026-12-29;
  - 86 entries the Resource Groups Tagging API still lists: the keys pending deletion, and resources that no longer
    exist.

## 4. Scanner findings left open

The security criterion asks for no unsuppressed scanner finding. Three remain, none of them in the deployed system. They
were read on 2026-12-22 with Semgrep (`p/default` and `p/owasp-top-ten`) and osv-scanner over the whole repository.

| Tool | Finding | Where | Why it is open |
|---|---|---|---|
| Semgrep | `insufficient-rsa-key-size` | [`semana-14/servidor/lab.py`](../../semana-14/servidor/lab.py), line 73 | A 2048-bit key, created on each run to sign the tokens of a local test issuer; the rule asks for more |
| Semgrep | `insufficient-rsa-key-size` | [`semana-17/aprobaciones/identidad.py`](../../semana-17/aprobaciones/identidad.py), line 59 | The same, in week 17's test issuer |
| osv-scanner | `transformers` 5.19.0, GHSA-p9cj-vqc4-6qf6 (high), fixed in 5.25.0 | [`semana-21/entornos/garak/requirements.txt`](../entornos/garak/requirements.txt) | garak's isolated environment, used offline. Checked again on 2026-12-28: garak 0.17.1 needs `transformers` below 5.20.0, and garak 0.18.0 also resolves to 5.19.0, so neither can take the fix. Check again with the next garak version; a new pin means running the scanner again |

`eval-semana-21` scans `uv.lock`, the pins only CI installs and the vendored packages, not garak's or PyRIT's
environments. The pillow exception (GHSA-rr9w-vmjp-9cg9) also applies to both of them.
