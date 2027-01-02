# Domain 3: planning the AI management system

> **Not legal advice, and not a certification.** This guide rests on the topics of the clauses, because the standard was not bought. It is in our own words, and it has
> no text from ISO, from PECB's course or from its exam. **(to confirm)** marks what was not confirmed in an open source. Advice with no source is our own judgment.

## What the exam asks

- **20 of the 80 questions, 25% of the exam** ([the exam page](../results/exam_and_sources.md)). It is the largest domain, with 12 competencies, most of them on clauses 4 to 7.
- **Learn the order.** Information, context, scope, gap analysis, policy, risks and impacts, controls, Statement of Applicability, goals, plan. Leaders commit from the start, and some
  steps overlap. [Domain 2](domain2.md) has the clauses in one table.

## The competencies

### 3.1 Collect and read the information

| Way | Good for | Its weak side |
|---|---|---|
| Documents | What should happen | They may be old, or nobody follows them |
| Interviews and questionnaires | How things are really done | People forget, or say what sounds good |
| Observation | What happens in fact | It takes time, and people change when watched |
| Lists from systems | The AI in use, also the one that nobody approved | They miss what is used outside the company's systems |

**How to decide:** use more than one way. If two sources disagree, look for a third. Read what already exists before you ask people for their time.
**In the lab:** the [questionnaire of week 25](../../semana-25/questionnaire/questionnaire.md) finds the rules that reach a company. It does not ask about its aims or processes.

### 3.2 Goals of the management system (6.2)

A goal is useful when somebody can say, on a date, whether it was met. It has a result, a figure, an owner, a date and a way to measure it.
"Use AI responsibly" is a wish. This invented one is a goal: "By June 30, every AI system in the inventory has a signed impact assessment. Owner: the head of risk."
**How to decide:** a goal follows the policy and answers to the risks. If nobody has the means to reach it, it is not a plan.
**In the lab:** the [literacy plan](../../semana-26/governance/literacy_plan.md) has a draft goal: five answers per team checked by hand every month. [Week 10](../../semana-10/README.md)
fixed the rule for its thresholds before the first run, so the goal could not move to fit the result.

### 3.3 Risks of the management system (6.1.1 and 6.1.3)

- **Risks to the management system (6.1.1):** the sponsor leaves, there is no budget, people avoid the process. This clause is also about **opportunities**, such as an audit program for
  security that can include AI.
- **Risks of the AI (6.1.2, treated under 6.1.3):** wrong answers, bias, leaks, misuse.

**How to decide:** ask what fails. If it is the way of working, it is the first kind. If it is the AI or its use, the second.
**In the lab:** the [impact assessment](../../semana-26/results/impact_assessment.md) has 18 harms of one system, each with a treatment, an owner and a moment. It does not cover the first kind.

### 3.4 Context, inside and outside (4.1 and 4.2)

- **Inside:** aims, structure, culture, skills, processes, and the AI in use. **Outside:** laws, customers, suppliers, technology, and what society expects.
- **Who has a stake:** customers, employees, authorities, suppliers and the people affected. Write what each one needs, and which needs the system will answer.
- **What only AI adds:** the role toward each AI system. An organization can build one, sell another and use a third.

**How to decide:** the context comes **before** the scope (4.3). A scope chosen first tends to leave out what is uncomfortable.
**In the lab:** the [classification of week 25](../../semana-25/results/legacybridge_classification.md) says who is the provider, who is the deployer, and which laws reach each one.

### 3.5 The resources that it needs (7.1 and A.4.2)

Think of **people, time, money, technology and data.** Two are often forgotten: the time of people outside the project, and the cost after it ends.
**How to decide:** 7.1 gives the management system its means. Controls A.4.2 to A.4.6 put on record what an AI system uses: data, tools, computing and people.
**In the lab:** the [model card](../../semana-26/results/model_card.md) lists models, data and clouds. The [literacy plan](../../semana-26/governance/literacy_plan.md) proposes a time for each role.

### 3.6 Estimate the resources and follow their use (7.1)

Divide the work into small pieces, and estimate each one with the person who will do it. Get a limit approved. Write down the real use as it happens, compare, and correct the next estimate.
For the time of people, use the same table as for money. An invented example:

| Work | Planned hours | Real hours | Difference | Reason and action |
|---|---|---|---|---|
| Inventory of the AI systems | 40 | 58 | +45% | Two areas had no list. Ask for it before the next review |
| Training of users | 30 | 24 | −20% | One session was canceled. Set a new date |

**How to decide:** spending less is not always good. It can mean that the work was not done, so compare it with the progress.
**In the lab:** [week 20](../../semana-20/resultados/costo_semana.md) compares authorized with spent. One activity cost 0.918169 USD against a limit of 0.68, with its reason.

### 3.7 Who does what (5.1, 5.3 and A.3.2)

| Role | During the implementation | After it |
|---|---|---|
| Top management and sponsor | Approve the scope, the policy and the means. Remove obstacles | Review the results and decide |
| Project manager | Runs the plan | Hands over, and the role ends |
| Owner of the AIMS | Helps to design it | Keeps it working, and reports to top management |
| Owner of each AI system | Describes it and its risks | Answers for its use, its risks and its changes |
| Internal auditor | Stays apart from the design | Audits with no stake in the result |

**How to decide:** top management can hand over the work, but not the responsibility. One person answers for each task, and nobody audits their own work.
**In the lab:** the [draft policy](../../semana-26/governance/ai_policy.md) names four roles and one rule: the builder does not sign the decision to go ahead alone.

### 3.8 The plan of the project (4.4)

These phases are ours. The standard asks for results, and not for one method (to confirm).

| Phase | Main work | What closes it | Who approves |
|---|---|---|---|
| 1. Start | Reasons, sponsor, first scope, budget | The business case and the mandate | Top management |
| 2. Know | Context, inventory of AI, gap analysis | The scope and the report of gaps | Top management |
| 3. Design | Policy, roles, risks, impacts, controls, goals | Policy, treatment plan, Statement of Applicability | Top management, or the managers that it designates |
| 4. Put in place | Controls, processes, documents, training | Records that show that they work | Owner of the AIMS |
| 5. Check | Measures, internal audit, review by management | Audit report and minutes of the review | Top management |
| 6. Improve | Corrections, and the certification audit if it is wanted | Nonconformities closed, and the decision to apply | Top management |

The plan is a controlled document: it has a version, an owner, a place and a date of review, and somebody approves each change.
**How to decide:** a phase ends with an approval and a record. If the project is late, change the plan openly. Do not skip the audit or the review to keep the date.
**In the lab:** the [plan of this week](../Fas6Sema28.md) has a criterion, activities, order, costs, risks and a log. It is a plan of study, and not one of a company.

### 3.9 Gap analysis and levels of maturity (6.2)

Compare **what you have** with **what you need**: fix the scope, collect evidence of today's state, write each gap with its reason, give a level now and a level wanted, order the gaps by risk and
effort, and turn them into goals. The topics of the clauses do not mention levels (to confirm in the text). This scale is ours, close to the CMMI model (to confirm):

| Level | How to recognize it |
|---|---|
| 0 None | Nobody does it |
| 1 By chance | It depends on one person, and changes each time |
| 2 Repeated | Some teams do it in a stable way, each with its own |
| 3 Defined | One written process for the whole organization, and people are trained |
| 4 Measured | It has figures, and somebody acts on them |
| 5 Improving | The figures are used to make it better all the time |

**How to decide:** the level wanted depends on the risk, and not every process needs level 5. Move one level at a time. A document that nobody follows is not level 3.
**From a gap to a goal (invented):** one person keeps the inventory from memory, level 1. Wanted: level 3. Goal: by September 30, one list with every AI system and its owner.
**In the lab:** the [Statement of Applicability](../../semana-26/results/statement_of_applicability.md) says what covers each clause and control, and what is missing. It has no levels.

### 3.10 The AI policy (5.2, A.2.2, A.2.3 and A.2.4)

- **Write it** once the context is known. It is short, says what the organization commits to, and gives a frame for the goals. **Top management approves it.**
- **Make it fit (A.2.3)** with the policies on security, privacy, purchasing and people. If two contradict each other, people follow the easier one.
- **Put it in place (7.3 and 7.4):** tell people and train them. **Review it (A.2.4)** on a fixed date, and after a serious change or incident.

**How to decide:** a figure and a date make a goal. Steps make a procedure. A commitment makes a policy.
**In the lab:** the [AI policy](../../semana-26/governance/ai_policy.md) is a one-page draft with six commitments. Nobody signed it, and it covers one system and not an organization.

### 3.11 The steps of a risk assessment (6.1.2 and 8.2)

1. **Set the criteria:** the scales, and the level of risk that the organization accepts. Do this **before** you see the results.
2. **Find** the risks: what could happen, from which source, and to whom.
3. **Analyze** them: how likely and how serious, with the measures that exist today.
4. **Evaluate** them: compare with the criteria, and decide which ones need action first.
5. **Treat** them (6.1.3 and 8.3): avoid, reduce, share or accept. Write down what is left. The managers designated for it accept it, while
   ISO/IEC 27001 speaks of risk owners (to confirm in 6.1.3).
6. **Watch and repeat** (8.2): on planned dates and after a change.

**How to decide:** steps 2 to 4 are the assessment, and step 5 is the treatment. **Avoid** a use that is too harmful. **Reduce** with a control. **Share** with a contract or an insurance, but the
responsibility toward people stays. **Accept** only under the approved level, with a signature. The impact assessment (6.1.4 and 8.4) looks from the side of people, and feeds this one.
**In the lab:** every rating uses [one grid](../../semana-19/arquitectura/adr/0022-red-teaming.md): medium likelihood and high impact give a high risk. What is missing is the accepted level.

### 3.12 The Statement of Applicability (6.1.3)

It lists the controls that the organization needs, each with its reason, and gives a reason for each control of Annex A that is left out. To make it: start from the risk treatment, compare with
Annex A so that nothing is forgotten, add other controls if the risks need them, write the state and the evidence of each one, have it approved, and update it when something changes. **How to decide:**

- **The risk comes first, and the control after it.** Marking all of Annex A without looking at the risks is a common mistake.
- **"Too expensive" or "not done yet" is not a reason to leave a control out.** If it is needed, it applies, and its state is "planned".
- **A good reason:** the activity does not exist. A company that develops no AI may leave out a control on development. Clauses 4 to 10 are not chosen.

**In the lab:** the [complete one](../../semana-26/results/statement_of_applicability.md) has a verdict and a reason for each of the 38 controls. All apply, 37 are partial and 1 is a gap.

## Easy to confuse

| This | And this | The difference |
|---|---|---|
| Context (4.1) | Scope (4.3) | Everything around the organization, and what the system covers |
| Gap analysis | Risk assessment | What is missing against the requirements, and what could go wrong |
| Gap analysis | Internal audit (9.2) | Before you build, to plan. After you build, to check |
| Analyze a risk | Evaluate a risk | Find its level, and compare it with what is accepted |
| Risk treatment plan | Statement of Applicability | Who does what and when, and which controls and why |
## Sources

Read on 2027-01-01. ISO's own site (iso.org) refused automated reading, and nobody got around it.

| Source | What it supports | How it was read |
|---|---|---|
| [PECB, guide to ISO/IEC 42001](https://pecb.com/en/article/a-comprehensive-guide-to-understanding-the-role-of-iso-iec-42001) | The topics of clauses 4 to 7, and that not every control is needed | Page read by a tool |
| IEC store: [23894](https://webstore.iec.ch/en/publication/82914) and [42005](https://webstore.iec.ch/en/publication/107659) | What the guidance on risk and on impact is for | Page read by a tool |
| [CMMI, levels](https://cmmiinstitute.com/learning/appraisals/levels) | The idea behind the scale of 3.9 | Search extract (to confirm) |
| [Week 26, sources](../../semana-26/results/sources.md) and [list of clauses](../../semana-26/toolkit/references.json) | The numbers and topics of every clause cited here | In this repository |
