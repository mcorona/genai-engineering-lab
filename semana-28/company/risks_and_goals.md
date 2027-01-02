# Risks, goals, measures and resources

> **Not legal advice, and not a certification.** Sample Distribution Co. is an invented company. Nothing here shows conformity with ISO/IEC 42001.
> The dates, figures and approvals are examples.

**Version:** 1.1, approved by the general manager on 2027-04-02, after the assessment was signed and R2 was rated again. Version 1.0 is of 2027-03-01. The accepted level of risk was
approved earlier. **Owner:** AIMS coordinator. **Next review:** 2028-03-01.

## The level of risk that the company accepts (6.1.2)

**Approved by the general manager on 2027-01-19.** The first rating was done between 2027-02-17 and 2027-02-26, so nobody saw a result before the rule.
Each risk gets a level from the lab's [grid of likelihood by impact](../../semana-19/arquitectura/adr/0022-red-teaming.md#6-severity-likelihood--impact). The impact on people follows the
[scale of week 26](../../semana-26/results/impact_assessment.md#how-the-harms-are-rated). A likelihood that nobody knows is medium.

| Level | Is it accepted? | Who can accept it | For how long |
|---|---|---|---|
| **Low** | Yes | The owner of the tool | Until the next yearly rating |
| **Medium** | Only with a treatment, an owner and a date | The owner of the tool, in writing | 6 months, then it is looked at again |
| **High** | No, as a rule. The tool does not start, or it stops | Only the general manager, harm by harm and by name | Until the next review by top management, 6 months at most |

**Never accepted, whatever the level:** a forbidden use, personal data shown to somebody who should not see it, and an order with no human approval.
**How it was applied to LegacyBridge:** the assessment was signed on 2027-03-15. One harm stays high, as in week 26: the time saved could be used
to cut jobs. The general manager accepted it by name, with commitment 8 of the [policy](leadership_and_policy.md) as its condition.

## Risks and opportunities of the management system itself (6.1.1)

These are not the harms of a tool. They are what could make the system fail, or make it worth more.

| ID | Risk or opportunity | Level | What to do | Owner | By |
|---|---|---|---|---|---|
| R1 | Everything depends on the AIMS coordinator. If they are absent, reports stop | high | Name and train a deputy | General manager | 2027-08-02 |
| R2 | People use tools that nobody approved, because asking takes too long | medium (high until 2027-02-26) | An answer in 10 working days, and a question to each office every three months | IT manager | 2027-02-26 |
| R3 | The builder stops its service, or the model is retired | medium | 15 days of notice in the contract, and today's reports kept | Purchasing manager | 2027-03-15 |
| R4 | The documents are written and nobody uses them | medium | Short documents by role. The audit asks people, not only papers | AIMS coordinator | 2027-09-13 |
| R5 | A law changes and nobody notices | medium | Counsel reviews the list of laws every year, and the coordinator every three months | AIMS coordinator | 2027-06-30 |
| R6 | The auditor checks their own work | low | An outside auditor, chosen by the finance controller | Finance controller | 2027-06-30 |
| O1 | Customers ask about AI, and a clear answer helps to keep them | – | One page for customers | Operations director | 2027-04-30 |
| O2 | The security policy already has incidents and access control | – | Use the same forms, with no second system | IT manager | 2027-03-01 |

R1 was above the accepted level. The general manager accepted it on 2027-03-01 until the review of 2027-07-15. R2 was treated before the pilot started.

## From the gaps to the goals

The levels are ours: 0 nothing, 1 somebody does it, 2 it is written and done, 3 it is measured and corrected.

| Subject | January 2027 | What was missing | Wanted by December 2027 | Goal |
|---|---|---|---|---|
| Inventory of AI | 0 | Nobody knew which tools were in use | 3 | G1 |
| Training | 0 | Nobody had been trained | 3 | G2, G6 |
| Quality of the answers | 1 | Each user checked in their own way | 3 | G3 |
| Incidents | 1 | A security procedure, with no switch for AI | 2 | G4 |
| Correction of problems | 1 | Problems were fixed without looking for the cause | 3 | G5 |

## Goals for 2027 (6.2)

Approved on 2027-03-01, before the pilot. The results are in the [minutes of the review](management_review.md), and one that is missing is written as "not measured", never as
zero. G3 is strict on purpose: in the lab, [16 of 20 test tasks passed](../../semana-20/resultados/optimizado.md). With only 15 answers it is a signal, and not a measure of quality.

| ID | Goal | Figure | Owner | By | How it is measured | What it needs |
|---|---|---|---|---|---|---|
| G1 | Know all the AI in use | 100% of the tools found are on the list, with an owner | IT manager | 2027-06-30, and every three months | Tools on the list with an owner ÷ tools found | The question to all nine units |
| G2 | Nobody uses LegacyBridge without training | 100% of the accounts, trained before access | Purchasing manager | 2027-04-05, and always | Date of the account against date of the training | 45 minutes for each person |
| G3 | The answers can be trusted | At least 14 of 15 answers with the right figure | Purchasing manager | 2027-06-30 | Five answers each month, from April to June, checked by hand against the usual report | 2 hours each month from a report specialist |
| G4 | The system can be stopped fast | 30 minutes or less, from the call to the last function stopped | IT manager | 2027-03-31, and every six months | A timed test | A test outside working hours |
| G5 | Problems reach their cause | 100% of nonconformities with cause and action on record in 14 days | AIMS coordinator | 2027-06-30, and always | Dates in the [register](nonconformities.md) | A look at the register every month |
| G6 | Everybody knows the policy | 120 of 120 people read it and accept it | People manager | 2027-04-30 | Signed acceptances ÷ people | 15 minutes for each person |

## What is measured about the system itself (9.1)

| Measure | Expected | Who measures | Who reads it, and when |
|---|---|---|---|
| The six goals | The figures above | The owner of each goal | AIMS coordinator every month. General manager every three months |
| Quarterly reports on time | 4 of 4: 2027-04-15, 2027-07-08, 2027-10-14 and 2028-01-13 | AIMS coordinator | General manager |
| Documents and actions past their date | 0 | AIMS coordinator | General manager in the quarterly report, and top management in each review |
| Requests for a tool answered in 10 working days | 90% | IT manager | AIMS coordinator, every month |
| Hours and money used against the plan | Within 10% | Finance director | Top management, in each review |

## Resources (7.1)

| Who | Hours in 2027 | | For what | Budget in USD |
|---|---|---|---|---|
| AIMS coordinator | 400 | | Outside auditor, 6 days at 1,200 | 7,200 |
| Operator: IT manager and two people | 200 | | Counsel | 6,000 |
| Privacy lead | 160 | | Second sign-in step and storage of logs | 2,300 |
| Purchasing manager | 120 | | Training material | 1,500 |
| People manager and finance controller, 30 each | 60 | | Reserve | 3,000 |
| Training on LegacyBridge (21), and 120 people reading the policy (30) | 51 | | | |
| General manager | 24 | | | |
| **Total** | **1,015** | | **Total** | **20,000** |

The price of each AI tool, and the hours of training on the tools other than LegacyBridge, are in the budget of the unit that uses them, and are not counted here. The finance director follows both columns every three months.
