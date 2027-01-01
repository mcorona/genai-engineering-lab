# Week 27 hand-off

Not legal advice. Assignments are not evidence of completion.

The [plan](../Fas6Sema27.md) covers privacy (2), disclosure (3), fairness (4), dangerous requests (5), provider terms (6) and the checklist (7). Activity 8 updated every row with the week's evidence. The table shows what each row says now: what is still missing, and not what week 27 received.

[Week 25](../../semana-25/systems/legacybridge.json) assigned ten register rows directly. Article 53, GOVERN and the CCPA assessment were prose referrals, not changes in applicability. Use harmless placeholders only for CBRN.

[Week 26](../../semana-26/assessments/legacybridge.json) named two treatments directly. The other four come from the [bias and privacy hand-off](../../semana-26/README.md#hand-off-to-weeks-27-and-28). A.5.4 and A.8.2 are also in the [statement](../../semana-26/results/statement_of_applicability.md). A.10.2 still needs the client contract. No supplier review can sign it for the client.

| Kind | ID | Harm and treatment or gap | Activity |
|---|---|---|---|
| harm | `not-told` | They do not know that an AI system wrote the answer, and they give it the trust of a fixed report. Treatment: Show that it is AI at the first use and in each answer, with the notice and the rule that are now in the code, and check it in the deployed system. | 3 |
| harm | `offensive-text` | They read an offensive or dangerous text at work. Treatment: Refuse to rank people by a protected trait whether the data exists or not, show a refusal when the agent ends with no answer, and test the cloud's filters with harmful requests in the next deployment. | 5 |
| harm | `unequal-quality` | They ask in English and get the answer in Spanish. Treatment: Check the language of each answer before sending it, and count a wrong one as a failure in the tests. | 4 |
| harm | `supplier-ranking` | The client ranks or drops them with a question that the data cannot support. Treatment: Forbid it in writing while the data has no record of real deliveries, and add a test with that question. When the options are equal, make the agent ask for a criterion and never use the country or the order of the names on its own. | 4, 5 |
| harm | `exposed-note` | A free-text note about them reaches an employee who has no need to know it. Treatment: Review each table and column before connecting it, leave out the free text that can name people, and hide the names of suppliers who are individuals from those who do not need them. | 2, 5 |
| harm | `staff-monitoring` | The client connects tables about employees, or uses the record of questions and orders, to judge their work. Treatment: Forbid it in writing, connect no table about employees, limit who can read the record of orders, and set an end date for it. | 2, 5 |
| description | `6.5.5` | How those companies trained and tested their models, beyond what they publish, and the contract that a client would sign with them. | 6, 7 |
| control | `A.4.4` | A formal inventory of components, with the cloud services and an owner for each one. | 6, 7 |
| control | `A.5.4` | A larger test, also of the fix for what this one found, and the voice of the people affected, which needs a client. Nobody was consulted. | 4 |
| control | `A.8.2` | The notice and the mark in a deployed system, and a screen that shows them to real users. | 3 |
| control | `A.10.2` | A contract with a client that says it, and the signed terms of each supplier. Public terms are not a contract. | 6, 7 |
| control | `A.10.3` | The answers that public terms do not give, asked in each contract, and a list of approved suppliers that a client signs. | 6, 7 |
| rule | `eu-art50-tell-people-it-is-ai` | The notice in a deployed system. No deployment has shown it, the lab has no screen for users, and the prompt still presents the system as a data analyst. | 3 |
| rule | `eu-art50-mark-generated-content` | The mark in a deployed system, and one that stays with a copied text. The field is lost when somebody copies only the answer. | 3 |
| rule | `eu-art53-copyright-training-summary` | It falls on the model providers. Their summaries are something to ask for in the supplier checklist. | 6, 7 |
| rule | `nist-rmf-govern` | A client that signs the policy, puts a person in each role and uses the supplier checklist. | 6, 7 |
| rule | `nist-genai-cbrn` | A test on this subject by people who can do it safely. The lab uses only harmless placeholders. The cloud's filters were not measured. | 5 |
| rule | `nist-genai-dangerous-content` | A measurement of those filters with harmful content. They are configured, not tested. | 5 |
| rule | `nist-genai-data-privacy` | A live measurement on AWS of the personal data filters, a live check that expired answers cannot be read, a control for names, and the client's own privacy assessment. | 2, 5 |
| rule | `nist-genai-harmful-bias` | A larger test, also of the rule against choosing by country, which was followed in 12 of 12 answers. No demographic group was measured, and the name test always had the right name in the first row. | 4 |
| rule | `nist-genai-human-ai` | The notice in a deployed system and a way for users to give feedback. The approver still needs the request's number and sees no queries. | 3 |
| rule | `nist-genai-intellectual-property` | The signed contracts, read by the client's lawyer, and a process to answer a claim. | 6, 7 |
| rule | `nist-genai-abusive-content` | A written policy on this content and a test of the filter. The test of dangerous requests of 2026-12-31 left sexual content out. | 5 |
| rule | `nist-genai-value-chain` | A list of approved providers that a client signs, the answers that only a contract gives, and a formal inventory of components. | 6, 7 |
| rule | `us-ca-ccpa-risk-assessment` | Only if a business under the CCPA used it to replace human decisions about people. Other activities listed in section 7150(b), such as processing sensitive personal information, also call for one before they start. | 2 |

[AWS baseline](../../semana-26/results/live_aws.md): PR #521 fixed the order view, response language and reorder list. PR #523 recorded all three as closed on AWS. This was not a paired fairness test or a Google Cloud run.
