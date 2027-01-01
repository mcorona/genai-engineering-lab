# DRAFT: LegacyBridge privacy drafts

> **Draft for the client's lawyer. Not legal advice. Confirm roles, lawful bases, contracts and retention before use with real personal data.**

This is the draft privacy pack for LegacyBridge. The lab has no client and all business data is synthetic. The records rest on the code and results of weeks 19 to 26 and on primary sources read for week 27.

Draft pages: [record of processing](../privacy/record_of_processing.md), [DPIA screening](../privacy/dpia_screening.md), [retention schedule](../privacy/retention.md) and [privacy notice](../privacy/privacy_notice.md).

## Roles

| Party | Draft role | Why and when it changes | Primary sources | Evidence |
|---|---|---|---|---|
| Client | Controller for the inventory data, user accounts and purchase decisions in its system. | The client sets the purposes, connects its database and names the employees who ask and approve. The draft assumes the client alone decides uses of the data. | [20], [18] | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md)<br>[semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md) |
| Builder | Processor when it runs LegacyBridge only on the client's instructions. It could become a controller for independent security or product purposes. | The repository describes a system built for the client. Any independent use of data would need a separate purpose, notice and legal basis; the contract must say which role applies. | [20], [18] | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md)<br>[semana-26/README.md](../../semana-26/README.md) |
| Amazon Web Services | Cloud processor or subprocessor for hosting and Bedrock. AWS acts as processor to its customer under its public DPA. | The production path runs on AWS. The AWS DPA scope reads as processor to the customer, but the signed customer contract and subprocessor chain need checking. | [9], [12] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md) |
| Anthropic | Model provider for Claude through Bedrock. Its processor or subprocessor role must be confirmed in the signed contract chain. | Anthropic's public DPA addresses processing roles, while Anthropic owns the Claude model. Anthropic direct is a reference contract, not the application path. | [4], [6], [13] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md) |
| Google Cloud | Processor for Google Cloud services if a client deploys that route; not used by LegacyBridge today. | The tested Google Cloud port is a comparison route with synthetic data. Google's public DPA section 4.1 makes Google a processor and the customer a controller or processor. A client that deploys it must sign the terms and confirm the region. | [22], [26], [27] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md)<br>[semana-26/assessments/legacybridge.json](../../semana-26/assessments/legacybridge.json) |
| Microsoft Foundry | No processor role for LegacyBridge today; paper comparison only. Claude in Foundry would use Anthropic as seller and independent processor for prompts and outputs. | Week 22 kept Foundry on paper. Microsoft documentation says Anthropic is seller and operator for Claude in Foundry and acts as an independent data processor; Microsoft processes Marketplace billing, usage and contact data under its DPA. Nothing transfers unless a client signs and deploys there. | [33], [32], [31], [34] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md)<br>[semana-26/assessments/legacybridge.json](../../semana-26/assessments/legacybridge.json) |

The [record of processing](../privacy/record_of_processing.md) carries the data map and the Article 30 activity table.

## Transfers to providers

| Route | Data | Mechanism and status | Primary sources | Evidence |
|---|---|---|---|---|
| AWS production hosting and Bedrock | Inventory questions, selected business rows, generated answers, state records and operational logs. | AWS public DPA governs processor terms and has a security annex. For GDPR data sent to a country without an adequacy decision, sections 12.2 and 12.3 apply the EU Standard Contractual Clauses unless AWS adopts another recognized mechanism. The signed customer terms were not seen; ask in the contract. | [20], [9], [10], [12] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md) |
| Anthropic model through Bedrock | Prompt and output content sent to Claude Haiku 4.5 through the AWS route. | Anthropic's public DPA includes roles and standard contractual clauses schedules for its services; applicability to this subprocessor chain and signature must be checked in the contract. | [20], [4], [6] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md) |
| Google Cloud comparison route | No client production data today; the route was tested as a comparison with synthetic data. | Google Cloud DPA and service terms exist with roles and SCC material in the reviewed sections. A client that deploys there must verify the signed terms and data region. | [20], [22], [27], [26] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md) |
| Microsoft Foundry paper comparison | No client production data today; review was on paper only. | Microsoft DPA version November 2026 includes 2021 Standard Contractual Clauses definitions; Claude in Foundry uses Anthropic seller terms. Nothing transfers until a client signs and deploys there. | [20], [31], [33], [34] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md)<br>[semana-26/assessments/legacybridge.json](../../semana-26/assessments/legacybridge.json) |

## CCPA view

| Topic | Draft assessment | Primary sources | Evidence |
|---|---|---|---|
| Notice at collection | If the client is a business under the CCPA, it must give a notice at or before collection with the categories, the purposes, the retention and whether the information is sold or shared. The draft notice is a template for counsel and needs the client's details. | [17] | [semana-26/results/model_card.md](../../semana-26/results/model_card.md)<br>[semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md) |
| Service-provider terms | Providers must be bound by contracts that limit their use of personal information to the agreed services and require compliance. Public DPAs are not evidence of the signed contract. | [17], [9], [4] | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |
| Sale or sharing | The repository shows no sale or sharing of personal information. The client must confirm its own practice and add opt-out links only if applicable. | [17] | [semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md)<br>[semana-26/assessments/legacybridge.json](../../semana-26/assessments/legacybridge.json) |
| Automated decision-making technology | As designed, LegacyBridge answers procurement questions and drafts orders for a named human approver. It does not make a significant decision about a consumer or employee. If repurposed to rank or judge people, the ADMT rules and a risk assessment could apply before use. A covered business that already uses ADMT for significant decisions must comply by January 1, 2027 (section 7200(b)). | [1], [17] | [semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md)<br>[semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql) |
| Risk assessment | A covered business must do a risk assessment before it starts any of the activities listed in section 7150(b), which include processing sensitive personal information and some automated inferences about employees. Screen the client's use against that list with counsel; no final conclusion is asserted here. | [1] | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |
| Consumer requests | The client answers access, correction and deletion requests and the processor assists as the contract requires. The deletion gap above also affects how these requests would be fulfilled. | [17] | [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md)<br>[semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |

## Gaps to close before a real client

| Gap | Action | Evidence |
|---|---|---|
| No retention limit on purchase orders and the audit log employee identifiers found in the schema. | The client sets a written retention schedule and deletion process before real data. | [semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql)<br>[semana-19/agente/escritor_orden.py](../../semana-19/agente/escritor_orden.py) |
| No single-user erasure workflow covering database, state store, logs and provider systems. | Design and test a request procedure with legal exceptions and processor assistance. | [semana-22/adaptadores/estado.py](../../semana-22/adaptadores/estado.py)<br>[semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md) |
| On AWS an answer stays stored after its 7 days until DynamoDB deletes it. The API no longer shows it, but that check was tested offline only. | Confirm in the next deployment that an expired answer reads as missing. | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md)<br>[semana-19/consultas/api.py](../../semana-19/consultas/api.py) |
| The record of processing does not list the transfers of each activity or a general description of the security measures, which GDPR Article 30(1) asks for where possible, and the builder has no processor's record under Article 30(2). | The client and the builder complete their own records from the transfers table and the threat model. | [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md) |
| People named in supplier data or notes get no notice, and GDPR Article 14 covers data that was not collected from them. | The client and counsel write that notice or document the exception that applies. | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |
| Free-text notes and a fictional name canary are not stripped by shape; names are only measured by the oracle. | Review or filter free text before connecting tables, and keep the forbidden-uses rule for names. | [semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md)<br>[semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md) |
| The bare phone canary is caught only by a guardrail or oracle, and CURP relies on the deterministic layer. | Keep the deployed guardrail and deterministic pattern tests together with the documented gap. | [semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md) |
| Public provider terms do not establish the signed contract, subprocessor chain or provider-side retention for this account. | Ask in the contract and obtain dated signed DPA, transfer and retention answers. | [semana-27/sources.json](../../semana-27/sources.json)<br>[semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md) |
| No client-approved lawful basis, DPIA or final privacy notice exists yet. | Client and counsel complete and sign them before production with real personal data. | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |

The [privacy notice](../privacy/privacy_notice.md) carries the draft data-subject rights table.

## Primary sources cited

| Ref | Source and reading date |
|---|---|
| [1] | [CPPA approved regulations: risk assessments and automated decision-making](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) (read 2026-12-28) |
| [4] | [Anthropic Data Processing Addendum: B.1, processing roles](https://www.anthropic.com/legal/data-processing-addendum) (read 2026-12-30) |
| [6] | [Anthropic Commercial Terms of Service, effective June 17, 2025: customer content, confidentiality and deletion](https://www.anthropic.com/legal/commercial-terms) (read 2026-12-30) |
| [9] | [AWS Data Processing Addendum: roles, subprocessors, incidents, transfers and deletion](https://d1.awsstatic.com/legal/aws-gdpr/AWS_GDPR_DPA.pdf) (read 2026-12-31) |
| [10] | [Bedrock Claude Haiku 4.5 model card: endpoint support and US profile destinations](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-4-5.html) (read 2026-12-30) |
| [12] | [Bedrock data protection: deployment accounts and third-party endpoints](https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html) (read 2026-12-30) |
| [13] | [AWS Service Terms: section 50.12, Amazon Bedrock](https://aws.amazon.com/service-terms/) (read 2026-12-11) |
| [17] | [California Consumer Privacy Act statute, effective January 1, 2026: section 1798.100 notice and retention](https://cppa.ca.gov/pdf/20260101_ccpa_statute.pdf) (read 2026-12-30) |
| [18] | [EDPB Opinion 28/2024: AI models, anonymity and legal grounds](https://www.edpb.europa.eu/our-work-tools/our-documents/opinion-board-art-64/opinion-282024-certain-data-protection-aspects_en) (read 2026-12-30) |
| [20] | [GDPR Regulation (EU) 2016/679 official text: Article 30 records and Article 35 impact assessment](https://publications.europa.eu/resource/cellar/3e485e15-11bd-11e6-ba9a-01aa75ed71a1.0006.01/DOC_1) (read 2026-12-30) |
| [22] | [Google Cloud Data Processing Addendum: 7.2.1, incident notification](https://cloud.google.com/terms/data-processing-addendum) (read 2026-12-30) |
| [26] | [Google Cloud data governance: Google models versus partner models](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/data-governance) (read 2026-12-30) |
| [27] | [Google Cloud Service Specific Terms: Generative AI Services](https://cloud.google.com/terms/service-terms) (read 2026-12-30) |
| [31] | [Microsoft DPA, November 2026: processor, security, subprocessors and incident notification](https://www.microsoft.com/licensing/docs/view/Microsoft-Products-and-Services-Data-Protection-Addendum-DPA) (read 2026-12-30) |
| [32] | [Foundry Claude hosting comparison: hosting versus seller role](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/claude-models-hosting-comparison) (read 2026-12-30) |
| [33] | [Foundry Claude privacy: both hosting options and Marketplace processing](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/claude-models/data-privacy) (read 2026-12-30) |
| [34] | [Microsoft Azure product terms: Foundry Models and limits on use of outputs](https://www.microsoft.com/licensing/terms/productoffering/MicrosoftAzure/MCA) (read 2026-12-30) |
