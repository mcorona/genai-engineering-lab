# DRAFT: Privacy notice at collection

> **Draft for the client's lawyer. Not legal advice. Confirm roles, lawful bases, contracts and retention before use with real personal data.**

Template privacy notice at collection for the client. It must name the client, its address, privacy contact and competent authority before publication. It is not a published notice.

## Who we are and how to contact us

The client uses LegacyBridge to help its employees answer inventory questions and draft purchase orders. This draft needs the client name, address, privacy contact, data protection officer if there is one, competent authority, the legal basis with the legitimate interests, and the transfers with their safeguards before publication.

Primary sources: [20]

Evidence: [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md)

## What data we use and why

We use your account identifier, the questions you ask, the answers, selected inventory and supplier data, and your approvals or decisions to run the service and keep it secure. The client must confirm its practice and complete this sentence before publication: if the client does not sell or share your personal information, the final notice may say so.

Primary sources: [20], [17]

Evidence: [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md)<br>[semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql)

## Who receives it

Authorised employees and, only if the client has signed the required contracts, our service providers AWS and the model provider Anthropic through AWS Bedrock process the data under those contracts. The client must confirm every signed contract before publication. Google Cloud and Microsoft are not used for your data in the current route.

Primary sources: [9], [4], [20]

Evidence: [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md)

## How long we keep it

The record of each question and its answer expire after 7 days and are deleted some days later, approval tokens after 24 hours, and logs follow the retention schedule in this repository. Purchase orders and audit records follow the client retention policy, which the client must set in writing.

Primary sources: [20]

Evidence: [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md)<br>[semana-19/spike/perfiles.json](../../semana-19/spike/perfiles.json)<br>[semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md)

## Your rights

You may request access, correction, deletion, restriction, objection or a portable copy where the law applies, and you may complain to a supervisory authority. The client must provide its request channel and response procedure.

Primary sources: [20], [17]

Evidence: [semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md)

## Automated proposals need a person

The system can propose a purchase order, but a named employee at the required level must approve or reject it. Ask your manager or the privacy contact for an explanation and human review.

Primary sources: [20], [1]

Evidence: [semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql)<br>[semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md)

## Data-subject rights under the GDPR

| Right | Draft response and gap | Primary sources | Evidence |
|---|---|---|---|
| Access and a copy of personal data | Confirm identity, search the client database and the state store by request id, and provide a copy with provider-held data requested through the contract. | [20] | [semana-22/adaptadores/estado.py](../../semana-22/adaptadores/estado.py)<br>[semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql) |
| Rectification | Correct source rows in the client database through its normal change controls. A short-lived state record is not corrected in place; it expires or is replaced by a new question. | [20] | [semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql)<br>[semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md) |
| Erasure | Delete business rows under client policy and delete state records; no single-user cascade across database, state store, logs and provider systems exists in this repository, so the client must define one. | [20] | [semana-19/agente/escritor_orden.py](../../semana-19/agente/escritor_orden.py)<br>[semana-22/adaptadores/estado.py](../../semana-22/adaptadores/estado.py)<br>[semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md) |
| Restriction and objection | To pause the service or to decline an order does not fulfill these rights. After an objection, Article 21(1) asks to stop unless there are compelling grounds, and Article 18(2) limits the use of restricted data. A procedure per person is missing; the client and counsel must define it. | [20] | [semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md)<br>[semana-19/agente/escritor_orden.py](../../semana-19/agente/escritor_orden.py) |
| Portability | Export structured client business rows where the legal conditions apply. No self-service export endpoint for an employee or data subject is present. | [20] | [semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql)<br>[semana-22/adaptadores/estado.py](../../semana-22/adaptadores/estado.py) |
| Human intervention for automated proposals | This is a safeguard of the design. Article 22 covers decisions based solely on automated processing with legal or similar effects on a person, so it probably does not apply to a purchase order that a named approver decides. Counsel should confirm. Explain the proposal and offer a human review channel. | [20] | [semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql)<br>[semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md) |
| Complaint to a supervisory authority | Tell data subjects they may complain to the competent authority. The client and counsel name it in the final notice. | [20] | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |

See the [retention schedule](retention.md) and the [record of processing](record_of_processing.md).

## Primary sources cited

| Ref | Source and reading date |
|---|---|
| [1] | [CPPA approved regulations: risk assessments and automated decision-making](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) (read 2026-12-28) |
| [4] | [Anthropic Data Processing Addendum: B.1, processing roles](https://www.anthropic.com/legal/data-processing-addendum) (read 2026-12-30) |
| [9] | [AWS Data Processing Addendum: roles, subprocessors, incidents, transfers and deletion](https://d1.awsstatic.com/legal/aws-gdpr/AWS_GDPR_DPA.pdf) (read 2026-12-31) |
| [17] | [California Consumer Privacy Act statute, effective January 1, 2026: section 1798.100 notice and retention](https://cppa.ca.gov/pdf/20260101_ccpa_statute.pdf) (read 2026-12-30) |
| [20] | [GDPR Regulation (EU) 2016/679 official text: Article 30 records and Article 35 impact assessment](https://publications.europa.eu/resource/cellar/3e485e15-11bd-11e6-ba9a-01aa75ed71a1.0006.01/DOC_1) (read 2026-12-30) |
