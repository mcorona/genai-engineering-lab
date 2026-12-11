# Case study: a GenAI agent over a legacy database, deployed and measured on AWS

**Project:** LegacyBridge in this repository: [week 19](../semana-19/README.md) deploys it on AWS from code, and [week 20](../semana-20/README.md) measures and cuts its cost.

## The problem

A company's inventory lives in a legacy PostgreSQL database with cryptic names and decades-old business rules. It wants plain-language questions and purchase-order proposals on top of it, in its own AWS account. Before go-live it needs three answers: what a query costs, how often the agent gets it right, and what an attacker could do with it.

## The approach

- **Built from code.** The agent from weeks 13 to 17 is deployed with CDK in layers, with 0 unsuppressed cdk-nag findings and 0 failed checkov checks ([security review](../semana-19/resultados/seguridad.md)).
- **Priced before it ran, checked against the bill after.** A quotation model prices every line before a deploy; Cost Explorer checks it afterwards, and the model is corrected, never the measurement.
- **Evaluated where it runs.** The same 20 gold tasks as the local agent go through the public API with real Cognito tokens and are checked against the database.
- **Torn down and verified.** After each session a read-only inventory must end in `"quedan": "nada"` ("nothing remains") ([final inventory](../semana-19/resultados/inventario_final.json)).

## The architecture

![LegacyBridge on AWS](../semana-19/arquitectura/diagrama_simple.svg)

The API sits behind Cognito. The agent runs in Lambda, on Bedrock with a Guardrail. The tools run in a private VPC next to RDS, purchase orders wait for a person's approval in Step Functions, and the data is encrypted with customer-managed KMS keys. The detailed diagram and the decisions are in [week 19](../semana-19/README.md#detailed-architecture).

## Measured results

| What | Result | Evidence |
|---|---|---|
| Success on AWS, first run | **9/20**, a regression against 20/20 for the same tasks run locally | [eval on AWS](../semana-19/resultados/eval_aws.md) |
| After the diagnosis (the per-task budget) | **16/20**, 0 tasks cut by the budget; still a regression under the lab's fixed rule, accepted as the baseline and stated as not passing | [baseline](../semana-20/resultados/linea_base.md) |
| Prompt caching | model cost **−45.5%**: 0.505822 USD against 0.927825 for the 20 tasks, 17/20 against 16/20 | [caching](../semana-20/resultados/cache.md) |
| Model routing | measured and **rejected**: 0.885288 USD for 16/20, against 0.505822 for 17/20 with caching alone (+75%) | [routing](../semana-20/resultados/ruteo.md#6-the-decision-step-8-haiku-45-alone-the-router-stays-off) |
| Every adopted optimization at once | 16/20 for **0.490253 USD** of model for the 20 tasks | [optimized run](../semana-20/resultados/optimizado.md) |

## Cost and the quotation

- **From the AWS bill:** 0.030913 USD per query for the model and 0.037562 USD per hour for the running lab stack, before caching ([real cost](../semana-19/resultados/costo_real.md)).
- **The quotation is checked, version by version:** v2 missed by −0.1% per query and −10.3% per hour ([quotation](../semana-19/resultados/cotizacion.md)); with caching, v3 by −4.0% per query and v4 by −3.0% per hour ([quotation v3/v4](../semana-20/resultados/optimizado.md#8-quotation-v3v4-updated)).
- **For your volume:** one command prices a month. In the real example, the prod profile at 100 queries a day and 8 hours a day comes to 106.6972 USD a month, a partial total: the Multi-AZ database's second instance, the Guardrail's text units and the KMS requests are not measured ([estimate your workload](../semana-19/README.md#estimate-your-workload)).

## Security

- **Private by default.** The tools and the database sit in a VPC with no internet path, and RDS has no public IP. The API is the only public resource, with a JWT authorizer on every route ([verification](../semana-19/resultados/seguridad/verificacion.json)).
- **A person approves every purchase order.** The agent only proposes them; Step Functions holds each one for human approval.
- **A threat model with its state, not a claim.** H1, H2, H4, H10 and H14 were fixed in week 20 and verified live, and H9 in week 19. H6 and H11 are accepted for the lab; the rest stay open for week 21's red teaming ([threat model](../semana-19/seguridad/threat_model.md)).
- **Traces with no content.** One question is one trace end to end, and no span carries the question, the answer or the SQL ([traces](../semana-20/resultados/trazas.md)).

## What is next

- **The regression.** 16/20 is still under the local 20/20. Of the failures, c02 (in both languages) is the model's and r05 the port's ([local baseline with the same model](../semana-20/resultados/ruteo.md#1-r0-the-local-haiku-45-baseline)).
- **Batch inference.** AWS refused the batch inference job for this account, so the batch line stays quoted, not measured ([batch](../semana-20/resultados/batch.md#43-batch-refused-at-creation-by-the-account)).
- **Prod.** The prod profile has never been deployed: its per-hour figures are priced, not measured.
- **Red teaming** of the open findings, including the router and the cache as attack surface, in week 21.

## What this means for a client

The same deployment, in your account and priced for your volume before go-live, is the Deployment on AWS service in [Work with me](../README.md#work-with-me).
