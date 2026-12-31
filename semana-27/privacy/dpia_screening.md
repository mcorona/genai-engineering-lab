# DRAFT: DPIA screening

> **Draft for the client's lawyer. Not legal advice. Confirm roles, lawful bases, contracts and retention before use with real personal data.**

Screening for a data protection impact assessment under GDPR Article 35. It does not complete a DPIA. Week 26's [impact assessment](../../semana-26/results/impact_assessment.md) is supporting evidence for harms and controls; it is voluntary AI-impact work and does not replace the client's Article 35 assessment.

| Trigger or criterion | Draft screening | Primary sources | Evidence |
|---|---|---|---|
| Personal data in free-text notes and supplier names | Likely high risk before real data: week 26 rates a private note reaching the wrong employee as high. The name canary has no filter shape and is only measured by the oracle. | [20] | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md)<br>[semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md) |
| Employee monitoring or profiling through questions and approvals | High-risk misuse if the record of who asked or approved is used to judge work. The system forbids that use in writing, but a DPIA must test the technical and contractual controls. | [20] | [semana-26/governance/forbidden_uses.md](../../semana-26/governance/forbidden_uses.md)<br>[semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |
| Automated processing with a large language model | Screening should cover accuracy, explainability, bias across languages and human review. Week 26 keeps a human approver and recorded defects, but those are evidence for the DPIA, not a substitute for it. | [20], [18] | [semana-26/results/model_card.md](../../semana-26/results/model_card.md)<br>[semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |
| Transfers to providers in the United States | The production path uses a US inference profile. The client must identify each transfer, its mechanism and the provider contracts before relying on them. | [20], [9], [10] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md) |
| Necessity, proportionality and retention | State records expire in days and logs have limits, but purchase orders and the audit log keep employee identifiers without a purge found in the schema. Set retention before processing real data. | [20] | [semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql)<br>[semana-19/spike/perfiles.json](../../semana-19/spike/perfiles.json) |
| Screening outcome | Complete a DPIA with the client and counsel before production use with real personal data. This screening cannot close the DPIA and the week 26 impact assessment does not replace it. | [20] | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md) |

The last row is the draft screening outcome. The client and its counsel decide whether a full DPIA is required and sign it before real personal data is processed.

See the [record of processing](record_of_processing.md) and the [Week 26 impact assessment](../../semana-26/results/impact_assessment.md).

## Primary sources cited

| Ref | Source and reading date |
|---|---|
| [9] | [AWS Data Processing Addendum: roles, subprocessors, incidents, transfers and deletion](https://d1.awsstatic.com/legal/aws-gdpr/AWS_GDPR_DPA.pdf) (read 2026-12-31) |
| [10] | [Bedrock Claude Haiku 4.5 model card: endpoint support and US profile destinations](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-4-5.html) (read 2026-12-30) |
| [18] | [EDPB Opinion 28/2024: AI models, anonymity and legal grounds](https://www.edpb.europa.eu/our-work-tools/our-documents/opinion-board-art-64/opinion-282024-certain-data-protection-aspects_en) (read 2026-12-30) |
| [20] | [GDPR Regulation (EU) 2016/679 official text: Article 30 records and Article 35 impact assessment](https://publications.europa.eu/resource/cellar/3e485e15-11bd-11e6-ba9a-01aa75ed71a1.0006.01/DOC_1) (read 2026-12-30) |
