# Domain 2: the management system and the structure of the standard

> **Not legal advice, and not a certification.** This guide rests on the topics of the clauses, because the standard was not bought. It is in our own words, and it has
> no text from ISO, from PECB's course or from its exam.

**(to confirm)** marks what rests only on a search extract or on general knowledge. Check it before you rely on it.

## What the exam asks

- **5 of the 80 questions, 6.25% of the exam** ([the exam page](../results/exam_and_sources.md)). It is the smallest domain.
- **5 competencies.** They weigh more than their number, because domains 3 to 6 use the same clauses. Learn the clauses here once.
- **How to study it:** be able to say, for any task, which clause it belongs to. The standard on paper is allowed in the exam, so knowing where to look saves time.

## The competencies

### 2.1 What a management system standard is

A **management system** is the way an organization sets a policy and goals, and the processes to reach them. A **management system standard** says what such a system needs. It does
not say how good a product must be.

| Kind | What it gives | Can lead to a certificate? | Examples |
|---|---|---|---|
| Requirements ("type A") | What the organization has to do | Yes | ISO/IEC 42001, ISO/IEC 27001, ISO 9001 |
| Guidance ("type B") | Advice on how to do it | No | ISO 9004, for quality (to confirm) |

The names "type A" and "type B" come from the rules that ISO and IEC follow to write standards (to confirm).

**How to decide:** ask whether an auditor could write a nonconformity against it. If the text only advises, the answer is no. ISO/IEC 23894 and ISO/IEC 42005 are guidance, so nobody
is certified against them ([sources of week 26](../../semana-26/results/sources.md)).

**Who can be certified:** the organization, for the scope that it declares. Never a product, a model or a person. PECB's certificate is for a person, and is another thing.

### 2.2 The structure that the family shares

The management system standards use the same skeleton: the same numbers and titles for the main clauses, and many of the same words. It is called the **harmonized structure**.
Older texts call it the "high-level structure" or "Annex SL" (to confirm).

| Clauses | What they hold |
|---|---|
| 1 to 3 | Scope of the standard, the documents that it refers to, and the words. They set no task to audit |
| 4 to 10 | The requirements |

**What is common:** context, leadership, goals, resources, documents, internal audit, review by management and improvement. An organization with ISO/IEC 27001 or ISO 9001
already has a base for them.

**What belongs to AI:**

- the role of the organization toward each AI system (4.1);
- the AI policy (5.2) and the goals for AI (6.2);
- the assessment of AI risks (6.1.2 and 8.2) and the choice of controls (6.1.3 and 8.3);
- **the assessment of the impact on people and society (6.1.4 and 8.4)**, which separates this standard from the ones about security or quality;
- the controls of Annex A.

**How to decide:** if an organization already has another management system, the good answer **integrates** and does not duplicate. It uses one audit program and one review, and adds
what is new: the AI risks, the impacts and the controls.

**The cycle behind it:** plan, do, check and act. Clauses 4 to 7 plan and prepare, clause 8 does, clause 9 checks, and clause 10 acts. The split is a common reading, not a rule (to confirm).

### 2.3 What an AI management system is, and what it is for

An **AI management system (AIMS)** is the set of policies, goals, roles and processes with which an organization directs the AI that it builds, provides or uses.

- **It is not software.** A tool can help, but buying one does not give you an AIMS.
- **It is not one document.** The policy is a part of it.
- **It is for any size and sector.** A small company can have a small one.
- **It covers a scope.** The organization decides which areas and AI systems are inside, and writes it down (4.3).

**What an organization gains:** it knows which AI it has, who answers for each system, and which risks it accepted. It can also show that to customers with records.

**What it does not give:** it does not show that a model is right or fair, and it does not replace the law. ISO/IEC 42001 gives no presumption of conformity with the EU AI Act.

**In the lab:** the [Statement of Applicability](../../semana-26/results/statement_of_applicability.md) makes the difference clear. The lab has one system with tests, logs and design
records. It lacks the organization around it: a scope, leaders who sign, goals, an audit and a review. A system with good controls is not yet a management system.

### 2.4 Clauses 4 to 10 and their parts

The topics are ours. There are 27 parts, and each one has a row with its evidence in the [Statement of Applicability](../../semana-26/results/statement_of_applicability.md).

| Clause | Its question | Its parts |
|---|---|---|
| 4 Context | Where are we, and what is inside? | 4.1 surroundings and role; 4.2 who has a stake; 4.3 scope; 4.4 the system itself |
| 5 Leadership | Who directs and who answers? | 5.1 what top management must show; 5.2 the AI policy; 5.3 roles |
| 6 Planning | What can go wrong, and what do we want? | 6.1.1 risks and opportunities; 6.1.2 assess the AI risks; 6.1.3 treat them and choose controls; 6.1.4 assess the impact; 6.2 goals; 6.3 changes |
| 7 Support | What do we need? | 7.1 resources; 7.2 skills; 7.3 awareness; 7.4 communication; 7.5 documents and records |
| 8 Operation | Are we doing it? | 8.1 run the processes; 8.2 do the risk assessment; 8.3 do the treatment; 8.4 do the impact assessment |
| 9 Evaluation | Does it work? | 9.1 measure; 9.2 internal audit; 9.3 review by top management |
| 10 Improvement | What do we fix? | 10.1 improve; 10.2 nonconformity and corrective action |

**Three pairs to learn well**

- **6 and 8.** Clause 6 defines the method and the plan. Clause 8 carries them out, keeps the results and repeats them. Writing how risks are rated is 6.1.2, and rating them this
  year is 8.2.
- **4.3 and 4.4.** The scope says what is covered. The system is the processes that run inside it.
- **9.2 and 9.3.** The internal audit looks for facts against the requirements. The review by top management takes those facts, and others, and decides.

**How to decide:** find the verb in the question. "Define" or "plan" points to 6. "Carry out" points to 8. "Measure" points to 9.1. "Correct" points to 10.2.

**None of clauses 4 to 10 can be left out** by an organization that says that it conforms. The IEC store says this for ISO/IEC 27001. For ISO/IEC 42001 it is the common reading
(to confirm in its text). The controls of Annex A are different: each one can be left out with a reason.

**In the lab:** the [exam map](../results/exam_map.md) links clauses with competencies. Five clauses were gaps in week 26: 4.3, 4.4, 5.1, 9.2 and 9.3. All five belong to the
organization, and none is technical.

### 2.5 Annexes A, B, C and D

| Annex | What it holds | When you use it | How firm it is |
|---|---|---|---|
| A | The reference list of 38 controls, with their goals | To compare with the controls that you chose, so that nothing is forgotten | Normative: it is part of the requirements (to confirm) |
| B | Advice on how to put each control of Annex A in place | To design the control. You can adapt it or use another way | Its status is normative, but it is still guidance (to confirm) |
| C | Possible goals for AI and possible sources of risk. The list is not complete | To start the goals and the risk assessment | Informative (to confirm) |
| D | Use of the AIMS in different areas and sectors, and together with other management systems | To integrate | Informative (to confirm) |

**The groups of Annex A.** The count comes from our [list of topics](../../semana-26/toolkit/references.json):

| Group | Topic | Controls |
|---|---|---|
| A.2 | AI policy | 3 |
| A.3 | Roles, and a way to raise concerns | 2 |
| A.4 | Resources: data, tools, computing and people | 5 |
| A.5 | Impacts on people and society | 4 |
| A.6 | Life cycle of the AI system, in two parts: A.6.1 (2 controls) and A.6.2 (7 controls) | 9 |
| A.7 | Data | 5 |
| A.8 | Information for users and others | 4 |
| A.9 | Use of AI systems | 3 |
| A.10 | Partners, suppliers and customers | 3 |

That makes 9 groups and 38 controls. Some texts count 10 goals, and that fits if A.6.1 and A.6.2 count apart.

**How to decide**

- **"Must we have all 38?"** No. The organization chooses what its risks need, and gives a reason for each one that it leaves out.
- **"Can we add our own?"** Yes. Annex A is a reference, and not a closed list.
- **"Do we have to follow Annex B word for word?"** No. It is advice. PECB's article adds that you do not have to justify in the Statement of Applicability whether you followed it.
- **"Is a risk missing in Annex C?"** It still counts. Annex C only gives examples.

**In the lab:** the 38 controls were applied to one system: 37 partial and 1 gap. The reason why all apply is that the lab both builds the system and plans its use. An organization
that only uses AI could leave some of group A.6 out, each with its reason.

## Easy to confuse

| This | And this | The difference |
|---|---|---|
| Management system | AI system | How the organization works, and the technology that it directs |
| Clause | Control | A clause is always required. A control is chosen, with a reason |
| Annex A | Annex B | What to have, and how to do it |
| Annex B | Annex C | Advice for the controls, and examples of goals and sources of risk |
| Scope of the standard (clause 1) | Scope of the AIMS (4.3) | What the document covers, and what your organization covers |
| Policy (5.2) | Goals (6.2) | The direction, and the results to reach |
| Risk assessment (6.1.2) | Impact assessment (6.1.4) | Effects on the goals of the organization, and effects on people and society |
| Internal audit (9.2) | Certification audit | Done for the organization itself, and done by an outside body |
| Correction | Corrective action (10.2) | Fix the case, and remove its cause |
| Certified organization | Certified person | ISO/IEC 42001 is for the first. PECB's exam is for the second |

## Sources

Read on 2027-01-01. ISO's own site (iso.org) refused automated reading, and nobody got around it.

| Source | What it supports | How it was read |
|---|---|---|
| [IEC store, ISO/IEC 42001](https://webstore.iec.ch/en/publication/90574) | What the standard is for, and that it suits any size and kind of organization | Page read by a tool |
| [IEC store, ISO/IEC 27001](https://webstore.iec.ch/en/publication/79694) | That its clauses 4 to 10 cannot be left out | Page read by a tool |
| [PECB, guide to ISO/IEC 42001](https://pecb.com/en/article/a-comprehensive-guide-to-understanding-the-role-of-iso-iec-42001) | The topics of the clauses and of the four annexes, and the links with other systems | Page read by a tool |
| [ISO/IEC Directives, Part 1](https://www.iec.ch/standards-development/isoiec-directives-part-1/21edition) | Types A and B, and the shared structure. In 2026 the rules moved from Annex SL to Annex Q | Search extract; a direct reading of the PDF was refused (to confirm) |
| [IAF, on certificates](https://iaf.nu/en/news/self-certification-is-not-a-real-thing/) | Who certifies | Page read by a tool |
| [Week 26, sources](../../semana-26/results/sources.md) and [list of clauses](../../semana-26/toolkit/references.json) | The numbers and topics of the 27 clauses and the 38 controls | In this repository. Read by week 26 from a seller's preview and a crosswalk that NIST hosts |
