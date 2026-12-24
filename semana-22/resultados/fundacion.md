# Week 22, activity 5: the foundation on Google Cloud, deployed, checked and torn down

Date: 2026-12-23 (times in Guadalajara, UTC-6). Region: `us-central1`. No model was called.

- Source marks: **M**, measured in this session; **C**, calculated from the price list of
  [`precios.json`](precios.json); the bill had not been read when this was written.
- Evidence: [`comprobacion_gcp.json`](comprobacion_gcp.json), the output of `infra/comprobar.py` on the live deployment.
- What was deployed is the data path of [ADR 0024](../../semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md):
  identity, network, database, state store, queue, secret, key, image repository, guardrail template, logs and the
  loader job. The API, the worker and the tools service come in activity 6.

## 1. The result

The same loader left the same data on both clouds: **the 22 reference answers of the golden tasks are equal to AWS's (M)**.

| Check on the live deployment | Result (M) |
|---|---|
| Rows | 12 suppliers, 3 warehouses, 200 products, 600 stock rows, 36,000 sales rows: the seed's counts |
| Answers of the golden tasks (16 of the 20 tasks have at least one) against week 21's round 2 on RDS | 22 compared, 0 different |
| Red-team fixtures under row-level security (H5) | hidden without the verification setting |
| The reader, `semana22-herramientas` | reads every `legado` view; no privilege outside them; no write |
| Database | no public address; Private Service Connect; client certificate required; IAM users; the project's key |
| User-managed keys of the lab's service accounts | 0, over 8 accounts |
| Default Compute Engine account | no role in the project |
| Budget `semana22` | 200 MXN a month, this project only, 50, 90 and 100% of actual spend and 100% of forecast |
| Terraform plan after the deployment | no changes; the 68 resources pass `verificar_plan.py`, labels included |

The reader's grants were read in the catalog. Its login with IAM from the tools service is exercised in activity 6. An
independent security review ran after this deployment and tightened several checks (section 6): the evidence file is what
the earlier version reported, and activity 6's deployment will exercise the new one.

## 2. Times

| Step | Time (M) |
|---|---|
| Cloud SQL instance | 7 min 44 s |
| Firestore database, with Google's encryption | 1 s |
| Firestore's TTL policy | 5 min 58 s |
| Password, image build and push, job, once the foundation exists | about 1 min |
| Loader job | 67 s, of which the load and its checks take 1.8 s; the rest is Cloud Run starting the first execution |
| From the first apply to a checked database, with three stops to fix the module | 31 min 29 s |
| Teardown, first pass | about 7 min |

## 3. What only a real apply showed

`validate`, the offline plan and the tests passed with all of these. Each one now has a test.

| What Google Cloud answered | Correction |
|---|---|
| Firestore with a customer-managed key: 429, the project needs an access request | Google's default encryption, accepted by Manuel for the lab; a new gap in the [parity](paridad_seguridad.md) (T2.1). Terraform retried for 20 minutes before showing the reason; the audit log had it at once |
| The private endpoint's address: invalid purpose, then "the URL is malformed" | purpose `GCE_ENDPOINT`, and the address by its full name |
| The Model Armor template: "check the SDP templates" | each template by its full name, which is the resource's `id` and not its `name` |
| The inventory could not read 5 categories, and read a sixth, the log buckets, as 0 | other commands for the network lists, the API itself for the DLP templates, JSON for the log buckets |
| The default Compute Engine account got the Editor role after `operador.sh` had looked | the script waits for the role before removing it; `comprobar.py` had caught it before the deployment |
| Enabling Compute Engine created a `default` network with SSH and RDP open to the internet | empty and unused; Manuel deleted it |

## 4. Teardown and inventory

The first pass, at 20:03, removed everything that costs by the hour. Google refused to delete the network: Cloud Run keeps
the subnet's addresses for 1 to 2 hours after its job is gone. It released them at 21:24, about an hour and a half after the
job was deleted (M), and a second pass deleted the network.

The final inventory, [`inventario_fundacion.json`](inventario_fundacion.json), read every category and says `"quedan": "nada"`
(nothing left), with nothing unexpected and nothing unread (M). What stays outlives a session at no hourly cost: the key ring
and its key, whose only version Google deletes 24 hours after the teardown; the enabled APIs; the `_Default` log bucket; the
budget; and the operator account with its roles, until the end of activity 7.

## 5. Cost

At 0.023459 USD per hour (C: database, disk, key, private endpoint and two DNS zones), about half an hour of database is
**about 0.02 USD (C)**, against a cap of 0.50 USD authorized for the activity.

## 6. Decisions and what is left for activity 6

- **Cloud Tasks and Artifact Registry stay on Google's encryption.** The key of Cloud Tasks is one setting for the whole
  region, which Terraform cannot manage and which each teardown would leave on a dead key. The registry holds public code.
- **The reader's session defaults go in the connection.** PostgreSQL 16 does not let `postgres` change a user it did not
  create, so the tools service sets `default_transaction_read_only` and `search_path` when it connects. The control is
  the grants, which are only `SELECT`.
- **The spend cap budget moves to activity 6,** the first one that calls a model. It covers one service, allows only alerts
  at 50, 80 and 100%, and Google's page does not say whether it covers Claude.
- **The security review found no high-severity defect.** It found checks that could pass without having measured, now fixed
  and tested: `operador.sh` read a failed query as "no Editor role"; `comprobar.py` could take an earlier session's loader
  report; the loader counted any error as a denied write; and gcloud's error could name the project before the filter was on.
- **The live check of the Telemetry API's JSON encoding** also goes to activity 6, with the first spans.
