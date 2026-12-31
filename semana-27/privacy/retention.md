# DRAFT: Retention schedule

> **Draft for the client's lawyer. Not legal advice. Confirm roles, lawful bases, contracts and retention before use with real personal data.**

Draft retention schedule for LegacyBridge. Periods describe the current code and lab settings, not a signed client policy. Where no limit appears, the client must set one with counsel.

| Record | Period today | Basis | Primary sources | Evidence |
|---|---|---|---|---|
| Questions, answers, reasons, decisions and results in the state store | 7 days by TTL; expired records are treated as missing while DynamoDB deletion can occur days later. | State-store design and measured comparison. | [20] | [semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md)<br>[semana-22/adaptadores/estado.py](../../semana-22/adaptadores/estado.py) |
| Approval task tokens | 24 hours by TTL and deleted on decision; approval timeout can end sooner. | Approval workflow threat controls. | [20] | [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md)<br>[semana-19/arquitectura/adr/0011-task-token-en-dynamodb.md](../../semana-19/arquitectura/adr/0011-task-token-en-dynamodb.md) |
| Purchase orders, requester and approver ids, decision notes and reason | No automatic expiry found in the schema; retained until client deletion. | Schema and writer SQL; written client policy is missing. | [20] | [semana-19/infra/loader/ddl_copilot.sql](../../semana-19/infra/loader/ddl_copilot.sql)<br>[semana-19/agente/escritor_orden.py](../../semana-19/agente/escritor_orden.py) |
| Application and API log groups | 14 days in lab and 365 days in production. | Profile retention settings. | [20] | [semana-19/spike/perfiles.json](../../semana-19/spike/perfiles.json)<br>[semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md) |
| Flow logs and VPC network records | 1 day in lab and 365 days in production. | Profile retention settings. | [20] | [semana-19/spike/perfiles.json](../../semana-19/spike/perfiles.json) |
| CloudTrail management events and Bedrock model invocation logging | CloudTrail keeps 90 days of management events; Bedrock model invocation logging is configured nowhere in source and a test keeps it off. | Week 19 threat model and Week 21 leak controls. | [12] | [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md)<br>[semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md) |
| Database and storage recovery copies | Lab key deletion window is 7 days and production window is 30 days; this is key deletion, not a complete backup retention policy. | Profile settings; client must document backup retention. | [20] | [semana-19/spike/perfiles.json](../../semana-19/spike/perfiles.json) |
| Synthetic red-team personal data | Test only; no production path and values are never printed or committed. | Week 21 synthetic fixture controls. | [18] | [semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md)<br>[semana-19/infra/loader/canarios.py](../../semana-19/infra/loader/canarios.py) |

See the [privacy overview](../results/privacy.md) for the gaps and [privacy notice](privacy_notice.md) for the public summary.

## Primary sources cited

| Ref | Source and reading date |
|---|---|
| [12] | [Bedrock data protection: deployment accounts and third-party endpoints](https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html) (read 2026-12-30) |
| [18] | [EDPB Opinion 28/2024: AI models, anonymity and legal grounds](https://www.edpb.europa.eu/our-work-tools/our-documents/opinion-board-art-64/opinion-282024-certain-data-protection-aspects_en) (read 2026-12-30) |
| [20] | [GDPR Regulation (EU) 2016/679 official text: Article 30 records and Article 35 impact assessment](https://publications.europa.eu/resource/cellar/3e485e15-11bd-11e6-ba9a-01aa75ed71a1.0006.01/DOC_1) (read 2026-12-30) |
