# The 47 competencies of the exam, and what the lab can show

Assessed on 2027-01-01. The verdicts are data, in [map.json](../exam/map.json), and [build_exam_map.py](../exam/build_exam_map.py) writes the tables.

> **Not legal advice, and not a certification.** The map says what this repository can show. It does not say whether the exam would be passed.

## How to read it

- **covered:** a file of the repository shows the work that the competency asks for.
- **partial:** a file shows a part of it, or shows it for one system and not for an organization.
- **gap:** nothing in the repository shows it.
- **Missing** also says where this week works on it: an activity of the [plan](../Fas6Sema28.md) or the study guide of a domain.
- **Clauses** are those of ISO/IEC 42001 that the competency uses. Most competencies of domains 1, 2 and 6 rest on other sources, so they have none.

The competencies are in our own words. The [handbook](exam_and_sources.md#sources) has PECB's text. The verdicts rest on the topic of each clause, because the
standard was not bought.

## What it says

- **Where the lab is strong:** the work on one system. Its parts, its risks, its controls and its errors have evidence.
- **Where it is weak:** the organization around the system, and the certification audit. Four of the eight competencies of domain 6 are gaps.
- **What to study first:** domain 1 has the most questions after domains 3 and 4, and its two gaps, ISO and the history of AI, need reading and not work.

## The map

<!-- register:start -->

| Domain | Questions | Competencies | Covered | Partial | Gap |
|---|---|---|---|---|---|
| 1. Principles and concepts of AI and its management | 17 | 8 | 1 | 5 | 2 |
| 2. The management system and the structure of the standard | 5 | 5 | 0 | 4 | 1 |
| 3. Planning | 20 | 12 | 1 | 11 | 0 |
| 4. Implementation | 18 | 8 | 0 | 8 | 0 |
| 5. Monitoring and measurement | 10 | 6 | 0 | 4 | 2 |
| 6. Continual improvement and the certification audit | 10 | 8 | 0 | 4 | 4 |
| **All** | **80** | **47** | **2** | **36** | **9** |

### 1. Principles and concepts of AI and its management: 1 covered, 5 partial, 2 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 1.1 Say what ISO is and what it does. | – | **gap** | – | Who writes the standards, how, and what ISO does not do, such as certify. Guide of domain 1. |
| 1.2 Relate ISO/IEC 42001 to other standards and to the laws. | – | partial | [semana-26/results/sources.md](../../semana-26/results/sources.md): What 42001, 42005 and 23894 are for, and why 42001 gives no presumption of conformity with the EU AI Act.<br>[semana-25/results/nist.md](../../semana-25/results/nist.md): The framework of NIST, which is voluntary, and how a small team uses it. | The links with ISO/IEC 22989, 27001 and 9001. Guide of domain 1. |
| 1.3 Tell the history of AI in its main steps. | – | **gap** | – | The whole history, from the first programs to generative models. Guide of domain 1. |
| 1.4 Explain the main concepts of AI. | – | partial | [semana-02/README.md](../../semana-02/README.md): Tokens, probabilities and temperature, measured on real models.<br>[semana-04/README.md](../../semana-04/README.md): What it takes to run a model: speed, memory and cost, on a laptop and through an API. | The words of ISO/IEC 22989, which the exam uses. Guide of domain 1. |
| 1.5 Tell machine learning, deep learning and neural networks apart. | – | partial | [semana-01/README.md](../../semana-01/README.md): A small neural network built and trained by steps, from a table of pairs to a transformer block. | The rest of the field: learning with and without labels, by reward, and the systems that do not learn. Guide of domain 1. |
| 1.6 Recognize what makes an AI system different from other software. | – | partial | [semana-02/README.md](../../semana-02/README.md): The same question gets different answers, and by how much.<br>[semana-26/results/model_card.md](../../semana-26/results/model_card.md): The known errors and limits of a real system. | The features in general terms, such as autonomy, learning and lack of transparency. Guide of domain 1. |
| 1.7 Classify AI systems by their level of risk. | – | partial | [semana-25/results/legacybridge_classification.md](../../semana-25/results/legacybridge_classification.md): One system taken through the test of the EU AI Act, step by step, and what would change the result.<br>[semana-25/results/eu_ai_act.md](../../semana-25/results/eu_ai_act.md): The rules of each level, with their dates. | Practice with systems of every level. Only one system was classified. Question bank of domain 1. |
| 1.8 Analyze how the parts of an AI system act on each other and on the result. | – | covered | [semana-19/resultados/arquitectura.md](../../semana-19/resultados/arquitectura.md): The parts of the system on AWS, the path of a question through them, and the reason for each choice.<br>[semana-20/resultados/ruteo.md](../../semana-20/resultados/ruteo.md): What changed in quality and cost when one part, the model, was changed. | – |

### 2. The management system and the structure of the standard: 0 covered, 4 partial, 1 gap

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 2.1 Say what the management system standards of ISO cover. | – | **gap** | – | What a management system standard is, and which ones can lead to a certificate. Guide of domain 2. |
| 2.2 Describe the structure that those standards share. | – | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): Clauses 4 to 10 of this standard, in order. | What is common to every standard of the family and what only this one has. Guide of domain 2. |
| 2.3 Define an AI management system and say what it is for. | – | partial | [semana-26/results/sources.md](../../semana-26/results/sources.md): What the standard asks for, and that it certifies an organization and not a product. | A definition in plain words, and what an organization gains. Guide of domain 2. |
| 2.4 Explain the clauses of ISO/IEC 42001 and their parts. | – | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): The 27 clauses, each with its topic and why it matters. | The full text of each clause, which is sold and was not read. The purchase is a decision of activity 8. |
| 2.5 Give an overview of Annexes A, B, C and D. | A.2.2, A.5.2, A.10.3 | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): The 38 controls of Annex A, applied to one system. | What Annexes B, C and D are for. Guide of domain 2. |

### 3. Planning: 1 covered, 11 partial, 0 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 3.1 Collect and read the information that the plan needs. | 4.1, 4.2 | partial | [semana-25/questionnaire/questionnaire.md](../../semana-25/questionnaire/questionnaire.md): Eight questions that find which rules reach a company. | The questions about the organization itself: its aims, its AI systems and its current processes. Activity 3. |
| 3.2 Set the goals of the management system. | 6.2 | partial | [semana-26/governance/literacy_plan.md](../../semana-26/governance/literacy_plan.md): A draft goal for use, with a figure: five answers per team checked by hand every month.<br>[semana-10/README.md](../../semana-10/README.md): Quality thresholds fixed by a rule before the runs. | Goals of an organization, each with a figure, an owner and a date. Activity 3. |
| 3.3 Manage the risks of the management system. | 6.1.1, 6.1.3 | partial | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md): 18 harms of one system, with a treatment, an owner and a moment for each one. | The risks and opportunities of the management system itself. Activity 3. |
| 3.4 Analyze what surrounds the organization, inside and outside. | 4.1, 4.2 | partial | [semana-25/results/legacybridge_classification.md](../../semana-25/results/legacybridge_classification.md): Who is the provider, who is the deployer, and which laws reach each one.<br>[semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md): The groups of people that the system affects. | The rest of the context: aims, market, contracts and culture. Activity 3. |
| 3.5 Name the resources that the implementation needs. | 7.1, A.4.2 | partial | [semana-26/results/model_card.md](../../semana-26/results/model_card.md): The models, the data and the clouds of one system.<br>[semana-26/governance/literacy_plan.md](../../semana-26/governance/literacy_plan.md): The time that each role needs to learn its part, as a proposal. | One list with the people, the time and the budget of the whole management system. Activity 3. |
| 3.6 Estimate the resources and follow their use. | 7.1 | partial | [semana-20/resultados/costo_semana.md](../../semana-20/resultados/costo_semana.md): What was authorized against what was spent, activity by activity, with one over its cap. | The same for the time of people. Guide of domain 3. |
| 3.7 Say who does what, during the implementation and after it. | 5.1, 5.3, A.3.2 | partial | [semana-26/governance/ai_policy.md](../../semana-26/governance/ai_policy.md): Four roles, what each one answers for, and the rule that the builder does not sign alone. | The part of top management, and who reports to it on how the system works. Activity 3. |
| 3.8 Write, file and review the plan of the project. | 4.4 | partial | [semana-28/Fas6Sema28.md](../../semana-28/Fas6Sema28.md): A plan with its criterion, activities, order, costs, dates, risks and log. | The plan of an implementation in a company, with its phases and approvals. Guide of domain 3. |
| 3.9 Do a gap analysis, and make the goals clear from it. | 6.2 | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): For each clause and control, what covers it, what is missing and who works on it. | The goals that follow from the gaps, and the level of maturity now and wanted. Activity 3 and guide of domain 3. |
| 3.10 Write the AI policy and put it in place. | 5.2, A.2.2, A.2.3, A.2.4 | partial | [semana-26/governance/ai_policy.md](../../semana-26/governance/ai_policy.md): A one-page draft with six commitments, four roles and the rules. | A policy for all the AI of an organization, approved, and how it fits the other policies. Activity 3. |
| 3.11 Follow the steps of a risk assessment. | 6.1.2, 8.2 | partial | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md): How the harms were found, rated and treated, and what would be left.<br>[semana-19/arquitectura/adr/0022-red-teaming.md](../../semana-19/arquitectura/adr/0022-red-teaming.md): The grid of likelihood by impact that every rating uses. | The level of risk that the organization accepts, approved before looking at the results. Activity 3. |
| 3.12 Explain and write the Statement of Applicability. | 6.1.3 | covered | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): A complete one: a verdict and a reason for each of the 38 controls, by its topic. | – |

### 4. Implementation: 0 covered, 8 partial, 0 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 4.1 Analyze the AI that the organization has. | 4.1, 4.3 | partial | [semana-25/results/legacybridge_classification.md](../../semana-25/results/legacybridge_classification.md): One system: what it does, with which data, and who uses it. | An inventory of all the AI of an organization, also the AI that nobody approved. Activity 3. |
| 4.2 Design the controls and make them work. | 6.1.3, 8.1, 8.3 | partial | [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md): Security findings with their controls. Five were fixed and verified live in week 20.<br>[semana-27/results/transparency.md](../../semana-27/results/transparency.md): The notice that it is AI and a mark in each answer, in the code and tested offline. | The plan to put the controls of an organization in place, with owners and dates. Guide of domain 4. |
| 4.3 Design the processes of the management system, and write them down. | 4.4, 8.1 | partial | [semana-26/governance/incident_procedure.md](../../semana-26/governance/incident_procedure.md): One written process, with its steps, owners and times. It was never used. | A map of all the processes and how they fit together. Activity 3. |
| 4.4 Say how documents and records are managed. | 7.5 | partial | [.github/workflows/docs.yml](../../.github/workflows/docs.yml): Checks of the documents on each pull request that changes one. Git keeps every version.<br>[semana-27/results/privacy.md](../../semana-27/results/privacy.md): Draft records of data processing and how long data is kept. | Who approves a document, who can read it and how long it is kept. Activity 3. |
| 4.5 Plan what is communicated, to whom and when. | 7.4 | partial | [semana-26/governance/incident_procedure.md](../../semana-26/governance/incident_procedure.md): Who is told about an incident, when and by whom. | What is communicated when there is no incident. Guide of domain 4. |
| 4.6 Set up training and awareness. | 7.2, 7.3 | partial | [semana-26/governance/literacy_plan.md](../../semana-26/governance/literacy_plan.md): What each role must be able to do, an exercise and how to check it. It was never tried with real people. | Records of people who did it, as an example. Activity 3. |
| 4.7 Run the AI day by day, with its changes and its resources. | 6.3, 7.1, 8.1 | partial | [semana-26/governance/ai_policy.md](../../semana-26/governance/ai_policy.md): What to repeat before a change of model, data, tools or use.<br>[semana-20/resultados/capacidad.md](../../semana-20/resultados/capacidad.md): The quotas of the account and what a question takes from them. | One written process for changes, with who approves each one. Guide of domain 4. |
| 4.8 Work with the people who have a stake. | 4.2, 7.4 | partial | [semana-26/results/impact_assessment.md](../../semana-26/results/impact_assessment.md): The groups with a stake, and the benefits and harms for each one. | Their voice. Nobody was consulted, and only a real client can change that. Guide of domain 4 says how to do it. |

### 5. Monitoring and measurement: 0 covered, 4 partial, 2 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 5.1 Measure whether the management system works. | 9.1 | partial | [semana-20/resultados/tablero.md](../../semana-20/resultados/tablero.md): A dashboard and four alarms for one system: cost, spend, tokens and throttling. | Measures of the management system itself. Activity 3. |
| 5.2 Say how far the goals were met. | 6.2, 9.1 | partial | [semana-20/resultados/optimizado.md](../../semana-20/resultados/optimizado.md): The quality on 20 test tasks against a rule fixed before the run.<br>[docs/exit-criteria.md](../../docs/exit-criteria.md): The criteria of each phase, each one checked only when its evidence is in the repository. | The same for the goals of an organization. Activity 3. |
| 5.3 Set up the program of internal audits. | 9.2 | **gap** | – | The program and a first practice audit. Activities 3 and 4. |
| 5.4 Review on a schedule that the system still fits and works. | 9.1, 9.3 | partial | [semana-26/results/review.md](../../semana-26/results/review.md): Five reviews of the documents against their evidence, done once by AI agents. They are not an audit. | A schedule of reviews against the policy and the goals. Activity 3. |
| 5.5 Define and hold the review by top management. | 9.3 | **gap** | – | The agenda and the minutes of a review, as an example. Activity 3. |
| 5.6 Find nonconformities and write the report. | 10.2 | partial | [semana-26/results/defects.md](../../semana-26/results/defects.md): Three defects, each with where it was seen, its cause and its fix. | A report against a clause, and the difference between major and minor. Activity 4. |

### 6. Continual improvement and the certification audit: 0 covered, 4 partial, 4 gaps

| Competency | Clauses | Status | What the lab can show | Missing |
|---|---|---|---|---|
| 6.1 Find the root cause and plan the action. | 10.2 | partial | [semana-20/resultados/linea_base.md](../../semana-20/resultados/linea_base.md): The failures of week 19 by cause, the correction and the new run.<br>[semana-26/results/defects.md](../../semana-26/results/defects.md): Why the tests did not see three defects, and what changed. | The methods by name, such as the five whys, and a cause that is not technical. Activity 4 and guide of domain 6. |
| 6.2 Follow each nonconformity until it closes. | 10.2 | partial | [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md): A table of security findings with severity, action and status, and some still open. | A register of nonconformities of the management system. Activity 3. |
| 6.3 Advise an organization on how to keep improving. | 10.1 | partial | [semana-26/results/statement_of_applicability.md](../../semana-26/results/statement_of_applicability.md): What to do first, what the lab can close alone and what needs a client. | The advice to an organization and not to a project. Guide of domain 6. |
| 6.4 Put the improvement process in place. | 10.1 | partial | [semana-27/results/fixes_live.md](../../semana-27/results/fixes_live.md): One full turn: errors found in a test, fixed, and measured again. | A routine that also covers the policy, the training and the harms. Guide of domain 6. |
| 6.5 Describe the steps of the certification audit. | – | **gap** | – | The steps, from the application to the yearly visits. Guide of domain 6. |
| 6.6 Help an organization choose its certification body. | – | **gap** | – | What to check in a certification body, starting with its accreditation. Guide of domain 6. |
| 6.7 Tell the stages of the audit apart. | – | **gap** | – | What stage 1 and stage 2 look at, and what follows each one. Guide of domain 6. |
| 6.8 Prepare the people for the audit. | – | **gap** | – | How to prepare the people who will be interviewed. Guide of domain 6. |

<!-- register:end -->
