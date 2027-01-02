# The practice internal audit

> **Not legal advice, and not a certification.** Sample Distribution Co. is an invented company. An AI agent did this audit as practice, and it is not a real internal audit.
> It is not audit A1 of the company's program, and nothing here shows conformity with ISO/IEC 42001.

## Scope, criteria and method

| | |
|---|---|
| **Scope** | The 8 documents of the [example company](../company/README.md), and the documents of week 26 that they rely on: [governance](../../semana-26/governance/ai_policy.md), [impact assessment](../../semana-26/results/impact_assessment.md) and [statement of applicability](../../semana-26/results/statement_of_applicability.md) |
| **State audited** | 2027-07-15, the day of the review by top management. Files and line numbers are those of the day of the work |
| **Date of the work** | 2027-01-01. The records describe dates that are still in the future |
| **Criteria** | The topics of the [27 clauses](../../semana-26/toolkit/references.json), in our own words; the company's own rules; and the agreement of dates, figures, roles and links between documents |
| **Method** | Reading every document in full, adding up the figures again, counting the days between dates, and comparing each rule with its records |
| **Grades** | Those of the [audit program](../company/audit_program.md) (lines 81 and 82) and of the [study guide](../study/domain5.md), section 5.6 |

**What could not be checked:**
- **No interviews.** Nobody was asked and no work was watched, so every cause below is probable.
- **No text of the standard.** It was not bought. A requirement that only its full text shows can be missing here.
- **Invented records.** The signed assessment, the approval forms, the incident page, the quarterly reports and the contracts are named and do not exist. "No record" means none in these files.
- **Independence.** The auditor wrote none of the documents, but it is an AI agent working for the same lab.

## Summary

**20 findings: 2 major, 13 minor and 5 chances to improve.** Of the 27 clauses, 14 conform, 7 have a minor nonconformity, 4 have a major one, and 2 are not documented.

The system exists and runs: it has a scope, leaders who decide, goals with figures, and a register that shows bad news. It cannot be trusted yet in how it chooses controls and assesses
tools. The company has no statement of its controls, and two of its three tools in use have no assessment. The minor findings share a pattern: LegacyBridge is well covered, and the rest
of the AI is not. Both major findings should be closed before the company asks anybody to certify it.

## The 27 clauses

"Conforms" means that the documents meet the topic of the clause. It does not mean that the full text of the standard is met.

| Clause and topic | Result | Evidence |
|---|---|---|
| 4.1 What surrounds the organization, and its role | conforms | Eight subjects inside and outside, and the role of user, in the [context](../company/context_and_scope.md), lines 11 to 23 |
| 4.2 Who has a stake | conforms | Eight groups, how each need is known, and what is taken on: [context](../company/context_and_scope.md), lines 27 to 36 |
| 4.3 What the system covers | conforms | Units, places and exclusions with reasons. The units add up to 120: [context](../company/context_and_scope.md), lines 40 to 65. See F18 |
| 4.4 The system itself | conforms | 13 processes, each with an owner, input, output and record: [processes](../company/processes.md), lines 24 to 38 |
| 5.1 Top management | conforms | Seven commitments, each with its trace: [leadership](../company/leadership_and_policy.md), lines 12 to 20 |
| 5.2 The AI policy | conforms | Approved on 2027-02-01, with nine commitments: [leadership](../company/leadership_and_policy.md), lines 38 to 59 |
| 5.3 Who answers for what | conforms | Eight roles, and who reports to whom: [leadership](../company/leadership_and_policy.md), lines 24 to 36. See F16 |
| 6.1.1 Risks and opportunities | conforms | Six risks and two opportunities, with owners and dates: [risks](../company/risks_and_goals.md), lines 28 to 39 |
| 6.1.2 How AI risks are assessed | conforms | The accepted level was approved on 2027-01-19, and the first rating began on 2027-02-17: [risks](../company/risks_and_goals.md), line 10 |
| 6.1.3 Treatment, and the choice of controls | **major** | No statement for the company: [README](../company/README.md), line 42. F1 |
| 6.1.4 How impacts are assessed | **major** | No assessment of the other tools: [README](../company/README.md), line 43. F2 |
| 6.2 Goals | minor | Six goals with figure, owner and date, but one ran out: [risks](../company/risks_and_goals.md), lines 58 to 65. F4 |
| 6.3 How changes are planned | not documented | [README](../company/README.md), line 44. Minor, F5 |
| 7.1 Resources | conforms | 1,015 hours and 20,000 USD, and both columns add up: [risks](../company/risks_and_goals.md), lines 79 to 88 |
| 7.2 Skills | minor | Records for LegacyBridge and the EU office only: [training records](../company/nonconformities.md#training-records-72). F10 |
| 7.3 Awareness | conforms | 120 of 120 read the policy by 2027-05-14: [training records](../company/nonconformities.md#training-records-72), line 69 |
| 7.4 Communication | not documented | [README](../company/README.md), line 44. Minor, F6 |
| 7.5 Documents and records | minor | Good rules, and several documents that do not follow them: [processes](../company/processes.md), lines 52 to 73. F7, F8, F11, F15 |
| 8.1 Running the processes | minor | Written conditions for LegacyBridge: [processes](../company/processes.md), lines 42 to 48. An incident with no level: F9 |
| 8.2 Doing the risk assessment | **major** | Done for LegacyBridge, with no record for AI-02 and AI-03: [inventory](../company/context_and_scope.md#the-inventory-of-ai). F2 |
| 8.3 Doing the treatment | minor | One treatment due before the first use is not done: [processes](../company/processes.md), line 46. F3 |
| 8.4 Doing the impact assessment | **major** | Signed for LegacyBridge on 2027-03-15 ([risks](../company/risks_and_goals.md), line 21), and for no other tool. F2 |
| 9.1 What is measured | minor | Five measures with an owner and a reader, and some results with no basis: [risks](../company/risks_and_goals.md), lines 69 to 75. F14 |
| 9.2 Internal audit | conforms | The program covers the 27 clauses, with an outside auditor. No audit is done yet, and none was due: [program](../company/audit_program.md), lines 17 to 23. See F17 |
| 9.3 Review by top management | conforms | Minutes with eight decisions, each with an owner and a date: [review](../company/management_review.md), lines 24 to 84. See F19 |
| 10.1 Getting better | conforms | Ideas are on the agenda, and decisions D2, D4, D5 and D7 change the system: [review](../company/management_review.md), lines 63 to 81 |
| 10.2 Nonconformities | minor | Four cases with a real cause. Two were corrected late: [register](../company/nonconformities.md), lines 21 to 60. F12, F13, F20 |

## The major findings

### F1. The company has no statement of its controls (major)

- **Requirement:** clause 6.1.3, a plan to treat the AI risks and a statement of the controls chosen, with reasons.
- **Evidence:** the [README](../company/README.md), line 42, lists it as missing: "a company would write its own". The one of week 26 is for LegacyBridge "as the lab would supply it"
  ([statement](../../semana-26/results/statement_of_applicability.md), line 18). The [audit program](../company/audit_program.md), line 23, promises to cover "the controls that the company uses", and no list says which.
- **Failure:** a required document is missing, so nobody can say which controls apply, which were left out, and why.
- **Probable cause:** process P3 ends in ratings, treatments and a decision ([processes](../company/processes.md), line 28). No process has the choice of controls as its output.
- **Correction:** write the statement for the five tools in the scope, and have the general manager approve it. **Corrective action:** add it to the output of P3, with an owner and a yearly review.

### F2. Two of the three tools in use have no assessment (major)

- **Requirement:** clauses 6.1.4, 8.2 and 8.4, and process P3: a signed assessment "before the first use, every year, and before a change" ([processes](../company/processes.md), line 28).
- **Evidence:** AI-02 (68 licenses) and AI-03 (5 people) were approved on 2027-02-01 ([context](../company/context_and_scope.md), lines 74 and 75). The first rating of any tool began on 2027-02-17
  ([risks](../company/risks_and_goals.md), line 10). The [README](../company/README.md), line 43, says that the assessments of the other tools are missing. On 2027-02-26, AI-02 went to the EU office, where the need was to translate messages of customers.
- **Failure:** the rule was followed for one tool of three, and the other two have been used for more than five months with no record of their risks or impacts.
- **Probable cause:** the tools were approved one month before the process was (2027-03-01), and no step brought earlier approvals under the new rule.
- **Correction:** assess AI-02 and AI-03 now, and decide in writing whether they go on. **Corrective action:** the approval form asks for the date of the signed assessment, and the inventory shows it for each tool.

## The minor findings

| No. | Requirement | Evidence | Failure |
|---|---|---|---|
| **F3** | 8.3. The [impact assessment](../../semana-26/results/impact_assessment.md) asks for an end date for the record of orders before the first use (line 162), and for a notice to approvers of each order approved with their account before purchase orders (line 171) | The pilot began on 2027-04-05, and "that record has no end date" ([processes](../company/processes.md), lines 44 to 46). The five conditions there omit the notice. The [README](../company/README.md), line 37, says that each treatment was checked | One treatment of a high harm was moved to a later date with no decision, another is missing from the conditions, and no record shows the check of the 12 due before the first use. Minor because purchase orders are off, so that record is empty |
| **F4** | 6.2, a figure and a date for each goal. The impact assessment proposes a pilot of three months (line 180) | G3 ended on 2027-06-30 ([risks](../company/risks_and_goals.md), line 62). Three months from 2027-04-05 end on 2027-07-05. [Review](../company/management_review.md): D1 extends the pilot to 2027-10-01, D2 doubles the answers checked, and D8 says that the goals "stay as they are" (lines 74, 75 and 81) | The pilot goes on with no target for its answers, no rule to decide on 2027-10-01, and no hours for the extra checks. It ran ten days past the three months before anybody extended it |
| **F5** | 6.3, changes to the management system are planned | "No full procedure is written" ([README](../company/README.md), line 44). P5 covers changes of tools only ([processes](../company/processes.md), line 30). The scope changed in February, and D5 and D8 change roles and policy | The system changes with no written way to look at effects, resources and roles first. Minor because each change has an approval and a date |
| **F6** | 7.4, what is communicated, to whom, when and by whom | The README says that the process map names communication (line 44). None of the 13 processes covers it: P12 only says "people told", after an incident ([processes](../company/processes.md), line 37) | There is no plan, and the index says something that is not so. Minor because messages do go out: to staff, customers and counsel |
| **F7** | 7.5, a document "changes by versions" and shows its version, approval and next review ([processes](../company/processes.md), lines 52 and 68) | [Context](../company/context_and_scope.md), approved 2027-02-16, has facts of 2027-05-20 (line 69). [Risks](../company/risks_and_goals.md), approved 2027-03-01, has one of 2027-03-15 (line 21), and gives R2 as high and as medium (lines 31 and 39). [Leadership](../company/leadership_and_policy.md), approved 2027-02-01, has facts of 2027-02-02 (lines 17 and 20). [Processes](../company/processes.md), approved 2027-03-01, tells of the July review (line 20). The [review](../company/management_review.md) and the [register](../company/nonconformities.md) show no version, approval or next review (line 6 of each) | Six of the seven documents break the rule, and in four the approval does not cover the text that is there today. It repeats, so it is close to a major one. Minor because the dates inside the text still show what is new |
| **F8** | 7.5, the same rules, for the documents of week 26 that the company uses | The [incident procedure](../../semana-26/governance/incident_procedure.md), the [literacy plan](../../semana-26/governance/literacy_plan.md) and the [forbidden uses](../../semana-26/governance/forbidden_uses.md) say "draft, not signed" (line 3 of each). The procedure has empty contacts (lines 96 to 99), and says that logs last 7 days (line 51). They last 180 since 2027-05-10 | Three working documents were never approved, and one would send the operator to work with an old figure and no phone number |
| **F9** | 8.1, and process P12. The procedure gives each incident a level and keeps the evidence. A serious one brings a review within 15 days ([review](../company/management_review.md), line 6) | AI-04 held names and messages of customers. The minutes call it a "possible privacy incident", and leave counsel's conclusion in another page (lines 53 and 54). The five people deleted their conversations ([register](../company/nonconformities.md), line 30), with no record of what was kept. The procedure covers only the AWS deployment of LegacyBridge (line 3) | Nobody can tell from the records whether it was serious, whether a review was due by 2027-02-26, or whether the customers had to be told |
| **F10** | 7.2, and process P6: training "before access, and every year" ([processes](../company/processes.md), line 31) | The [records](../company/nonconformities.md#training-records-72), lines 68 to 77, cover LegacyBridge, the policy, and the EU office. None is for the other 60 licenses of AI-02, or for the 5 users of AI-03 | Most people who use AI at the company have read the policy, and have no record of training on their tool |
| **F11** | 7.5. Only the people team, the person and the auditor see training records, and "others see only totals" ([processes](../company/processes.md), line 60) | The [register](../company/nonconformities.md) gives the result of one single user, linked to NC-03 (line 74). Top management and others who must act read that page ([processes](../company/processes.md), line 63) | The result of one person who can be identified is open to readers who may see only totals |
| **F12** | 10.2. Cause and action on record in 14 days, and a look for the same problem elsewhere ([register](../company/nonconformities.md), lines 14 and 15) | NC-04 was found on 2027-04-22. Its cause took 20 days, and its action was decided on 2027-07-15, after 84 (lines 58 and 59). The action of NC-03 was due on 2027-05-31, and was 45 days late at the review (line 51). Neither says where else they looked | Two of four cases were corrected late, and two of four skip a step. Minor because the company saw both and set new dates. If D5 or D7 is missed again, it is a major one |
| **F13** | 10.2. What breaks the company's own documents is a nonconformity ([register](../company/nonconformities.md), line 10). The policy promises an answer in 10 working days ([leadership](../company/leadership_and_policy.md), line 46) | "9 of 10 requests" were answered in time ([review](../company/management_review.md), line 51). The register has four cases, and this is not one of them | One broken promise of the policy was counted and not registered, so nobody looked for its cause |
| **F14** | 9.1, results that can be compared with what was expected | [Review](../company/management_review.md): G1 is "6 of 6" with an owner (line 43), and the [inventory](../company/context_and_scope.md) gives AI-04 none (line 76). G5 gives 20 days for NC-04 (line 47), which is the cause alone. Hours and money have a margin of 10% ([risks](../company/risks_and_goals.md), line 75), and the minutes give no verdict (line 61) | Top management got one figure that the records do not support, one that is incomplete, and one with no judgment |
| **F15** | 7.5, documents that agree with each other | The [statement of week 26](../../semana-26/results/statement_of_applicability.md) says of the 18 treatments that "none has been done" (line 103), and that three had a first live measurement (line 26). The [impact assessment](../../semana-26/results/impact_assessment.md) says "most" have not been done (line 3) | The statement contradicts itself on how far the treatments are |

**Why they happened, and what to do.** The correction repairs the case. The corrective action acts on the cause.

| No. | Probable cause | Correction | Corrective action |
|---|---|---|---|
| **F3** | The conditions were written apart from the assessment, and nobody compared the two lists | Set the end date, or record who accepts the delay. Add the notice to the conditions | One table with each treatment, its date, its evidence and who checked it, signed before each start |
| **F4** | Goals have one final date, and the review has no step to renew them | Approve a figure for July to September, the rule for 2027-10-01, and the hours | The agenda asks of each goal that ends: renew, change or close. Each pilot has an end date in its approval |
| **F5** | The map was built around the life of a tool, and changes to the system have no owner | Write one page on how the system is changed | Give it an owner in the map, and use it for D5 and D8 |
| **F6** | Each process sends its own messages, and nobody owns the whole | Write a table: what, to whom, when, who and how. Correct line 44 of the README | Add communication to the map, with an owner, and look at it in each review |
| **F7** | Facts that change are written inside documents that are approved once | Approve new versions, and complete the data of the two pages with none | Keep changing facts in records, outside the approved text. Compare the two before each review |
| **F8** | The drafts were adopted with a link, and no step asks for an approval of documents from outside | Adapt, complete and approve the three, with the new period for logs | An outside document enters the list only with a version, an owner and an approval. A change in a setting brings a look at the documents that name it |
| **F9** | The only procedure was written for one system, and the company has others | Record the level, counsel's conclusion, what was deleted and who was told | One incident procedure for every tool, with levels, and with counsel's consent before deleting |
| **F10** | P6 takes as its input a plan for one system | Train the users of AI-02 and AI-03, and record it | Extend the plan to each tool on the inventory, and ask for the training in every approval form |
| **F11** | Two records with different readers share one page | Separate the pages, and join that row to the group | Check who can read each record before it is published |
| **F12** | The monthly look at the register has no rule for a late action, and the form has no field for "elsewhere" | Do D5 and D7 on time, and complete the missing step in both cases | A late action goes to the general manager within a week. The form asks for every step |
| **F13** | The measure accepts 90%, and the policy promises all, so the late one looked normal | Register it, and find its cause | Make the promise and the measure agree. Compare each result with the policy before the review |
| **F14** | No rule says how each measure is counted, and the plan has no figures by period | Correct the three results with a dated note | Write how each measure is counted, and split the plan by quarter. Somebody else checks the figures against the records |
| **F15** | The review of 2026-12-31 looked at five controls (line 3), and not at the clauses that name the same facts | Correct line 103 | When a treatment changes, search for every place that names it |

## The chances to improve

Nothing fails here, so there is no nonconformity.

| No. | Clause or rule | Evidence | Why it matters | Proposal |
|---|---|---|---|---|
| **F16** | 5.3 | The owner of a tool writes and approves its assessment and its form ([processes](../company/processes.md), lines 58 and 59). The IT manager owns AI-02, runs it and keeps the inventory. D5 makes the privacy lead the deputy coordinator | The same person proposes and decides. A deputy would report on their own work | A second person approves each form. Say who reports on privacy when the deputy acts |
| **F17** | 9.2 | The check of the actions is on 2027-12-02, and a report can take 9 days: until 2027-12-11, after the review of 2027-12-09 ([program](../company/audit_program.md), lines 21, 55 and 57). The look at the program has no date (line 23). R6 was due on 2027-06-30, and no record says that the auditor was chosen | The review could decide without the result, as in July | Move the check to November, date the look at the program, and record the choice |
| **F18** | 4.3 | AI-06 is out because the company "cannot set what it decides", and nothing is out "because it is hard to control" ([context](../company/context_and_scope.md), lines 62 and 65). The policy covers "all the AI" ([leadership](../company/leadership_and_policy.md), line 40) | A customer or an auditor will ask which one is right | Explain the exclusion with the risk of the tool, and make the policy name it |
| **F19** | 9.3 | Four of 12 users say that it gives up too often, and two ideas came from the EU office and IT ([review](../company/management_review.md), lines 36 and 63). No decision answers them | People stop speaking when nobody answers | Write a yes, a no or a date for each request |
| **F20** | 10.2 | The check of NC-02 asked for logs since 2027-04-16 ([register](../company/nonconformities.md), line 45). The daily copies began that same day, so they could pass the check alone | It does not show that the builder's new setting works | Look in the system itself for logs after 2027-05-10 that are older than 7 days |

## What works well

- **The rule came before the result.** The accepted level of risk was approved 29 days before the first rating, and the goals before the pilot.
- **Bad news is on record.** The minutes show three goals missed, and say that no audit result was available.
- **The causes are real ones.** NC-01 goes from "they used a tool" to "no step asked every office what it needs".
- **The figures add up:** people, hours, money, the time of the agenda and the days of audit.
- **What the company says about LegacyBridge matches the repository:** 16 of 20, one week of logs, levels in pesos, and no approval by the requester.

## Status of each finding

The auditor wrote everything above, and nobody changed it. The author of the documents filled this table on the same day. **The auditor has not checked the corrections,** and the
line numbers above are those of the documents before them. "Corrected" means that the example changed: in a real company, a record of the past is not rewritten.

**12 corrected, 1 corrected in part and 7 open, with both major findings among the open ones.** The [review of the week](review.md) looked at this table later, and found that F9, F10, F14
and F20 were not well corrected. They were corrected again.

| Finding | Decision | Where, or why |
|---|---|---|
| F1 | **Open** | A statement of controls needs a real company with real risks. The [README](../company/README.md) says that it is missing and that it is a major finding |
| F2 | **Open** | The same, for the assessments of the other two tools. The [blank template](../../semana-26/template/README.md) is the way to start |
| F3 | Corrected | [Processes](../company/processes.md): six conditions, and the delay accepted in writing |
| F4 | Corrected | [Review](../company/management_review.md), decision D2: a new figure, a date, the hours and what happens below it |
| F5 | Corrected | [Processes](../company/processes.md), changes to the system itself |
| F6 | Corrected | [Processes](../company/processes.md), a table of communication, and the README |
| F7 | Corrected | New versions in the documents, and a line that separates the approved text from the records |
| F8 | **Open** | The three drafts belong to week 26, and a client completes and approves them |
| F9 | Corrected in part | [Review](../company/management_review.md) and [NC-01](../company/nonconformities.md): level, conclusion and what was kept. The incident was serious, so a review was due in 15 days. It was not held, and nobody registered that. One procedure for every tool is also missing |
| F10 | Corrected | [Training records](../company/nonconformities.md#training-records-72) of the other two tools |
| F11 | Corrected | The same table joins that person to the group |
| F12 | Corrected | [NC-03 and NC-04](../company/nonconformities.md): where else they looked, and the 84 days |
| F13 | **Open** | It stays as an example: 90% in the measure against a promise of every time in the policy |
| F14 | Corrected | [Review](../company/management_review.md): the three results say what is known and what is not |
| F15 | Corrected | [Week 26's statement](../../semana-26/results/statement_of_applicability.md), clause 8.3, and its data |
| F16 | **Open** | To be decided by whoever adapts the documents. In a small company it is hard to have two people for each form |
| F17 | **Open** | The dates of the program would have to move. It is a good exercise for the reader |
| F18 | Corrected | [Context](../company/context_and_scope.md): the exclusion now rests on the risk of the tool |
| F19 | **Open** | It stays as an example of a review that hears and does not answer |
| F20 | Corrected | [NC-02](../company/nonconformities.md): the check looks in the system itself |
