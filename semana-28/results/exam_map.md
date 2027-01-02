# The 47 competencies of the exam, and what the lab can show

Assessed on 2027-01-01. The verdicts are data, in [map.json](../exam/map.json), and [build_exam_map.py](../exam/build_exam_map.py) writes the tables.

> **Not legal advice, and not a certification.** The map says what this repository can show. It does not say whether the exam would be passed.

## How to read it

- **covered:** a file of the repository shows the work that the competency asks for.
- **partial:** a file shows a part of it, or shows it for one system or for an invented company, or only explains it in a study guide.
- **gap:** nothing in the repository shows it.
- **Clauses** are those of ISO/IEC 42001 that the competency uses. Most competencies of domains 1, 2 and 6 rest on other sources, so they have none.

The competencies are in our own words. The [handbook](exam_and_sources.md#sources) has PECB's text. The verdicts rest on the topic of each clause, because the
standard was not bought.

## What it says

- **Where the lab is strong:** the work on one system. Its parts, its risks, its controls and its errors have evidence.
- **Where it is weak:** the organization around the system, and the certification audit. What the lab has there is an [invented company](../company/README.md) and the guides, and
  no experience. Only a client can change that.
- **How it changed in the week:** the first version had 9 gaps and 2 competencies covered. The guides and the example company closed the gaps in part, and the
  [review](review.md) took one "covered" away.
- **What to study first:** domains 3, 4 and 1, which hold 55 of the 80 questions.

## The map

<!-- register:start -->

| Domain | Questions | Competencies | Covered | Partial | Gap |
|---|---|---|---|---|---|
| 1. Principles and concepts of AI and its management | 17 | 8 | 1 | 7 | 0 |
| 2. The management system and the structure of the standard | 5 | 5 | 0 | 5 | 0 |
| 3. Planning | 20 | 12 | 0 | 12 | 0 |
| 4. Implementation | 18 | 8 | 0 | 8 | 0 |
| 5. Monitoring and measurement | 10 | 6 | 0 | 6 | 0 |
| 6. Continual improvement and the certification audit | 10 | 8 | 0 | 8 | 0 |
| **All** | **80** | **47** | **1** | **46** | **0** |

### 1. Principles and concepts of AI and its management: 1 covered, 7 partial, 0 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 1.1 Say what ISO is and what it does. | – | partial | [semana-28/study/domain1.md](../../semana-28/study/domain1.md): Who writes the standards, and that ISO does not certify. | How members vote, which no public page that we could open confirmed. |
| 1.2 Relate ISO/IEC 42001 to other standards and to the laws. | – | partial | [semana-28/study/domain1.md](../../semana-28/study/domain1.md): Seven standards, what each one is for, and its link with 42001.<br>[semana-26/results/sources.md](../../semana-26/results/sources.md): Why 42001 gives no presumption of conformity with the EU AI Act.<br>[semana-25/results/nist.md](../../semana-25/results/nist.md): The framework of NIST, which is voluntary, and how a small team uses it. | The text of those standards, which is sold. |
| 1.3 Tell the history of AI in its main steps. | – | partial | [semana-28/study/domain1.md](../../semana-28/study/domain1.md): The main steps from 1950 to the generative models, with their sources. | Some dates, marked in the guide, still have to be confirmed. |
| 1.4 Explain the main concepts of AI. | – | partial | [semana-02/README.md](../../semana-02/README.md): Tokens, probabilities and temperature, measured on real models.<br>[semana-04/README.md](../../semana-04/README.md): What it takes to run a model: speed, memory and cost, on a laptop and through an API.<br>[semana-28/study/domain1.md](../../semana-28/study/domain1.md): The concepts in plain words, and the roles around a system. | The words of ISO/IEC 22989, which the exam uses. They were not read. |
| 1.5 Tell machine learning, deep learning and neural networks apart. | – | partial | [semana-01/README.md](../../semana-01/README.md): A small neural network built and trained by steps, from a table of pairs to a transformer block.<br>[semana-28/study/domain1.md](../../semana-28/study/domain1.md): The ways of learning, and how to tell them apart in a question. | Work of the lab with other kinds of learning. It only built language models. |
| 1.6 Recognize what makes an AI system different from other software. | – | partial | [semana-02/README.md](../../semana-02/README.md): The same question gets different answers, and by how much.<br>[semana-26/results/model_card.md](../../semana-26/results/model_card.md): The known errors and limits of a real system.<br>[semana-28/study/domain1.md](../../semana-28/study/domain1.md): Six features, and what each one asks of the management. | An example of a system that learns while it is used. |
| 1.7 Classify AI systems by their level of risk. | – | partial | [semana-25/results/legacybridge_classification.md](../../semana-25/results/legacybridge_classification.md): One system taken through the test of the EU AI Act, step by step, and what would change the result.<br>[semana-25/results/eu_ai_act.md](../../semana-25/results/eu_ai_act.md): The rules of each level, with their dates.<br>[semana-28/study/domain1.md](../../semana-28/study/domain1.md): The four levels with examples, and the order of the questions to ask. | Real systems of every level. Only one was classified, and it is not high-risk. |
| 1.8 Analyze how the parts of an AI system act on each other and on the result. | – | covered | [semana-19/resultados/arquitectura.md](../../semana-19/resultados/arquitectura.md): The parts of the system on AWS, the path of a question through them, and the reason for each choice.<br>[semana-20/resultados/ruteo.md](../../semana-20/resultados/ruteo.md): What changed in quality and cost when one part, the model, was changed. | – |

### 2. The management system and the structure of the standard: 0 covered, 5 partial, 0 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 2.1 Say what the management system standards of ISO cover. | – | partial | [semana-28/study/domain2.md](../../semana-28/study/domain2.md): What such a standard is, and which kind can lead to a certificate. | The rules of ISO and IEC behind the two kinds, which could not be read. |
| 2.2 Describe the structure that those standards share. | – | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): Clauses 4 to 10 of this standard, in order.<br>[semana-28/study/domain2.md](../../semana-28/study/domain2.md): What is common to the family, and what belongs to AI. | The text of the shared structure. |
| 2.3 Define an AI management system and say what it is for. | – | partial | [semana-28/study/domain2.md](../../semana-28/study/domain2.md): A definition in plain words, what an organization gains and what it does not.<br>[semana-28/company/README.md](../../semana-28/company/README.md): How one looks, for an invented company. | The definition of the standard. |
| 2.4 Explain the clauses of ISO/IEC 42001 and their parts. | – | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): The 27 clauses, each with its topic and why it matters.<br>[semana-28/study/domain2.md](../../semana-28/study/domain2.md): The question that each clause answers, and the pairs that are easy to confuse. | The full text of each clause, which is sold and was not read. The purchase is a decision of activity 8. |
| 2.5 Give an overview of Annexes A, B, C and D. | A.2.2, A.5.2, A.10.3 | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): The 38 controls of Annex A, applied to one system.<br>[semana-28/study/domain2.md](../../semana-28/study/domain2.md): What each annex holds, and when to use it. | The text of the annexes. |

### 3. Planning: 0 covered, 12 partial, 0 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 3.1 Collect and read the information that the plan needs. | 4.1, 4.2 | partial | [semana-25/questionnaire/questionnaire.md](../../semana-25/questionnaire/questionnaire.md): Eight questions that find which rules reach a company.<br>[semana-28/company/context_and_scope.md](../../semana-28/company/context_and_scope.md): What was learned of an invented company, and how each need is known. | Interviews with a real organization. |
| 3.2 Set the goals of the management system. | 6.2 | partial | [semana-28/company/risks_and_goals.md](../../semana-28/company/risks_and_goals.md): Six example goals, each with a figure, an owner, a date and a way to measure it.<br>[semana-10/README.md](../../semana-10/README.md): Quality thresholds fixed by a rule before the runs. | Goals of a real organization, and their results. |
| 3.3 Manage the risks of the management system. | 6.1.1, 6.1.3 | partial | [semana-28/company/risks_and_goals.md](../../semana-28/company/risks_and_goals.md): Six risks and two opportunities of an example system, with owners and dates.<br>[semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md): 18 harms of one system, with a treatment, an owner and a moment for each one. | The same with risks that really happen. |
| 3.4 Analyze what surrounds the organization, inside and outside. | 4.1, 4.2 | partial | [semana-28/company/context_and_scope.md](../../semana-28/company/context_and_scope.md): The inside and the outside of an invented company, and eight groups with a stake.<br>[semana-25/results/legacybridge_classification.md](../../semana-25/results/legacybridge_classification.md): Who is the provider, who is the deployer, and which laws reach each one. | The context of a real organization. |
| 3.5 Name the resources that the implementation needs. | 7.1, A.4.2 | partial | [semana-28/company/risks_and_goals.md](../../semana-28/company/risks_and_goals.md): Hours by role and a budget for an example year.<br>[semana-26/results/model_card.md](../../semana-26/results/model_card.md): The models, the data and the clouds of one system. | Figures from a real implementation. Those of the example are invented. |
| 3.6 Estimate the resources and follow their use. | 7.1 | partial | [semana-20/resultados/costo_semana.md](../../semana-20/resultados/costo_semana.md): What was authorized against what was spent, activity by activity, with one over its cap.<br>[semana-28/study/domain3.md](../../semana-28/study/domain3.md): The same table for the time of people, with an invented example. | Real hours of people, compared with a plan. |
| 3.7 Say who does what, during the implementation and after it. | 5.1, 5.3, A.3.2 | partial | [semana-28/company/leadership_and_policy.md](../../semana-28/company/leadership_and_policy.md): Eight roles of an example, and who reports to top management.<br>[semana-26/governance/ai_policy.md](../../semana-26/governance/ai_policy.md): Four roles for one system, and the rule that the builder does not sign alone. | People in those roles. |
| 3.8 Write, file and review the plan of the project. | 4.4 | partial | [semana-28/study/domain3.md](../../semana-28/study/domain3.md): Six phases of an implementation, what closes each one and who approves it.<br>[semana-28/Fas6Sema28.md](../../semana-28/Fas6Sema28.md): A plan with its criterion, activities, order, costs, dates, risks and log. | The plan of an implementation, approved and followed in a company. |
| 3.9 Do a gap analysis, and make the goals clear from it. | 6.2 | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): For each clause and control, what covers it, what is missing and who works on it.<br>[semana-28/company/risks_and_goals.md](../../semana-28/company/risks_and_goals.md): From five gaps to goals, with the level now and the level wanted. | The analysis of a real organization. |
| 3.10 Write the AI policy and put it in place. | 5.2, A.2.2, A.2.3, A.2.4 | partial | [semana-28/company/leadership_and_policy.md](../../semana-28/company/leadership_and_policy.md): An example policy for all the AI of a company, and how it fits four other policies, with one contradiction resolved.<br>[semana-26/governance/ai_policy.md](../../semana-26/governance/ai_policy.md): A one-page draft for one system. | A policy that somebody signed and people follow. |
| 3.11 Follow the steps of a risk assessment. | 6.1.2, 8.2 | partial | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md): How the harms were found, rated and treated, and what would be left.<br>[semana-28/company/risks_and_goals.md](../../semana-28/company/risks_and_goals.md): An example of the accepted level of risk, approved before the results.<br>[semana-19/arquitectura/adr/0022-red-teaming.md](../../semana-19/arquitectura/adr/0022-red-teaming.md): The grid of likelihood by impact that every rating uses. | An accepted level of risk that a real organization approved. |
| 3.12 Explain and write the Statement of Applicability. | 6.1.3 | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): A verdict and a reason for each of the 38 controls, for one system and by topic.<br>[semana-28/study/domain3.md](../../semana-28/study/domain3.md): How to make one, and which reasons are good to leave a control out. | The statement of an organization. The practice audit rates its absence in the example as a major finding. |

### 4. Implementation: 0 covered, 8 partial, 0 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 4.1 Analyze the AI that the organization has. | 4.1, 4.3 | partial | [semana-28/company/context_and_scope.md](../../semana-28/company/context_and_scope.md): An example inventory of six tools, one of them never approved.<br>[semana-28/study/domain4.md](../../semana-28/study/domain4.md): Where to look for the AI that nobody declared. | The inventory of a real organization. |
| 4.2 Design the controls and make them work. | 6.1.3, 8.1, 8.3 | partial | [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md): Security findings with their controls. Five were fixed and verified live in week 20.<br>[semana-27/results/transparency.md](../../semana-27/results/transparency.md): The notice that it is AI and a mark in each answer, in the code and tested offline.<br>[semana-28/study/domain4.md](../../semana-28/study/domain4.md): The kinds of control, and a plan to put them in place. | Controls of an organization, working with real users. |
| 4.3 Design the processes of the management system, and write them down. | 4.4, 8.1 | partial | [semana-28/company/processes.md](../../semana-28/company/processes.md): An example map of 13 processes, with owner, input, output and record.<br>[semana-26/governance/incident_procedure.md](../../semana-26/governance/incident_procedure.md): One written process, with its steps, owners and times. It was never used. | Processes that somebody follows. |
| 4.4 Say how documents and records are managed. | 7.5 | partial | [semana-28/company/processes.md](../../semana-28/company/processes.md): Who approves, who reads and how long each kind is kept, as an example.<br>[.github/workflows/docs.yml](../../.github/workflows/docs.yml): Checks of the documents on each pull request that changes one. Git keeps every version. | The rules in use. The practice audit found documents of the example that did not follow them. |
| 4.5 Plan what is communicated, to whom and when. | 7.4 | partial | [semana-28/company/processes.md](../../semana-28/company/processes.md): An example table: what, to whom, when and by whom.<br>[semana-26/governance/incident_procedure.md](../../semana-26/governance/incident_procedure.md): Who is told about an incident, when and by whom. | Messages that were sent, and what people understood. |
| 4.6 Set up training and awareness. | 7.2, 7.3 | partial | [semana-26/governance/literacy_plan.md](../../semana-26/governance/literacy_plan.md): What each role must be able to do, an exercise and how to check it. It was never tried with real people.<br>[semana-28/company/nonconformities.md](../../semana-28/company/nonconformities.md): Example training records by role. | Training given to real people. |
| 4.7 Run the AI day by day, with its changes and its resources. | 6.3, 7.1, 8.1 | partial | [semana-20/resultados/capacidad.md](../../semana-20/resultados/capacidad.md): The quotas of the account and what a question takes from them.<br>[semana-28/study/domain4.md](../../semana-28/study/domain4.md): One process for changes, with who approves each step. | A system in daily use. |
| 4.8 Work with the people who have a stake. | 4.2, 7.4 | partial | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md): The groups with a stake, and the benefits and harms for each one.<br>[semana-28/study/domain4.md](../../semana-28/study/domain4.md): How to ask them, and what to do with what they say. | Their voice. Nobody was consulted, and only a real client can change that. |

### 5. Monitoring and measurement: 0 covered, 6 partial, 0 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 5.1 Measure whether the management system works. | 9.1 | partial | [semana-28/company/risks_and_goals.md](../../semana-28/company/risks_and_goals.md): Five example measures of the system itself, with who reads them.<br>[semana-20/resultados/tablero.md](../../semana-20/resultados/tablero.md): A dashboard and four alarms for one system: cost, spend, tokens and throttling. | Measures taken in a real organization. |
| 5.2 Say how far the goals were met. | 6.2, 9.1 | partial | [semana-20/resultados/optimizado.md](../../semana-20/resultados/optimizado.md): The quality on 20 test tasks against a rule fixed before the run.<br>[docs/exit-criteria.md](../../docs/exit-criteria.md): The criteria of each phase, each one checked only when its evidence is in the repository.<br>[semana-28/company/management_review.md](../../semana-28/company/management_review.md): Example results of six goals, most of them missed. | The same for the goals of a real organization. |
| 5.3 Set up the program of internal audits. | 9.2 | partial | [semana-28/company/audit_program.md](../../semana-28/company/audit_program.md): An example program for a year, with its criteria and the independence of the auditor.<br>[semana-28/results/internal_audit.md](../../semana-28/results/internal_audit.md): A practice audit against the 27 clauses, done by an AI agent. | A real audit, with interviews and the text of the standard. |
| 5.4 Review on a schedule that the system still fits and works. | 9.1, 9.3 | partial | [semana-28/study/domain5.md](../../semana-28/study/domain5.md): What to review, and a rhythm for it.<br>[semana-26/results/review.md](../../semana-26/results/review.md): Five reviews of the documents against their evidence, done once by AI agents. They are not an audit. | Reviews that repeat on their dates. |
| 5.5 Define and hold the review by top management. | 9.3 | partial | [semana-28/company/management_review.md](../../semana-28/company/management_review.md): An agenda and example minutes, with eight decisions, owners and dates. | A review that was held. |
| 5.6 Find nonconformities and write the report. | 10.2 | partial | [semana-28/results/internal_audit.md](../../semana-28/results/internal_audit.md): 20 findings with requirement, evidence, failure and grade, on the documents of an invented company.<br>[semana-28/study/domain5.md](../../semana-28/study/domain5.md): How to tell major from minor, and the three parts of a report. | Findings in a real organization. |

### 6. Continual improvement and the certification audit: 0 covered, 8 partial, 0 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 6.1 Find the root cause and plan the action. | 10.2 | partial | [semana-20/resultados/linea_base.md](../../semana-20/resultados/linea_base.md): The failures of week 19 by cause, the correction and the new run.<br>[semana-28/study/domain6.md](../../semana-28/study/domain6.md): Three methods, and five whys with a cause that is not technical. | A cause in an organization, found with the people who work there. |
| 6.2 Follow each nonconformity until it closes. | 10.2 | partial | [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md): A table of security findings with severity, action and status, and some still open.<br>[semana-28/company/nonconformities.md](../../semana-28/company/nonconformities.md): An example register with four cases, two closed and two open. | A register in real use. |
| 6.3 Advise an organization on how to keep improving. | 10.1 | partial | [semana-28/study/domain6.md](../../semana-28/study/domain6.md): The advice to an organization, and who decides.<br>[semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): What to do first, what the lab can close alone and what needs a client. | An organization that was advised. |
| 6.4 Put the improvement process in place. | 10.1 | partial | [semana-27/results/fixes_live.md](../../semana-27/results/fixes_live.md): One full turn: errors found in a test, fixed, and measured again.<br>[semana-28/study/domain6.md](../../semana-28/study/domain6.md): A routine that also covers the policy, the training and the harms. | A second turn, and a third. |
| 6.5 Describe the steps of the certification audit. | – | partial | [semana-28/study/domain6.md](../../semana-28/study/domain6.md): Seven steps, from getting ready to the renewal, with public pages of certification bodies. | The lab has never been through one. |
| 6.6 Help an organization choose its certification body. | – | partial | [semana-28/study/domain6.md](../../semana-28/study/domain6.md): How to check the accreditation of a body, and the warning signs. | A choice made with real offers. |
| 6.7 Tell the stages of the audit apart. | – | partial | [semana-28/study/domain6.md](../../semana-28/study/domain6.md): What each stage looks at, and what follows it. | The lab has never been through one. |
| 6.8 Prepare the people for the audit. | – | partial | [semana-28/study/domain6.md](../../semana-28/study/domain6.md): What each role may be asked, and what to have at hand. | People who practiced it. |

<!-- register:end -->
