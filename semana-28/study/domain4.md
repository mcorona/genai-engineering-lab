# Domain 4: putting the AI management system in place

> **Not legal advice, and not a certification.** This guide rests on the topics of the clauses of ISO/IEC 42001, in our own words, because the standard
> was not bought. Check the wording in the standard before you rely on a detail. LegacyBridge is the lab's own system, and it has no client.

## What the exam asks
**18 of the 80 questions, 22.5%,** over 8 competencies ([exam facts](../results/exam_and_sources.md#the-six-domains)). It is the second largest domain.
The [map](../results/exam_map.md) marks all 8 as partial: the lab shows the work for one system, and the exam asks about an organization.

**The idea that joins the domain:** planning decides, and implementation leaves evidence. When two options look right, ask which one is decided before it is
done, has an owner, leaves a record, and fits the risk and the size of the organization. More paper is not better.

## The competencies

### 4.1 The AI that the organization has
**The idea.** You cannot manage what you do not know about. The inventory lists every AI system: what it does, its owner, its data, its supplier, its users, and
the role of the organization toward it (clauses 4.1 and 4.3). NIST also asks for a way to list AI systems, with effort that follows the risk ([GOVERN 1.6][nist]).

**Unapproved use counts too.** People use public chat tools, and products that the company already had gain AI features. Look at:
- what was paid for (invoices, card expenses, contracts), and what is connected (sign-in records, browser extensions), within the privacy rules;
- what people say, in a short survey with no punishment for an honest answer, and what suppliers changed in their products.

**How to decide.**
- **Inventory or scope?** The inventory says what exists. The scope says what the management system covers. A system outside the scope still belongs in the inventory.
- **Found an unapproved tool?** Record it and judge its risk. Then approve it, limit it, replace it or stop it. Stop it at once only when the harm cannot wait.
- **A ban alone is a weak answer,** because it hides the use. An approved option and a simple way to ask work better.
- **The lab's example:** [LegacyBridge's classification](../../semana-25/results/legacybridge_classification.md) is one good row of an inventory, and not an inventory.

### 4.2 Controls: design them and make them work
**The idea.** A control changes a risk. The risk treatment chooses it (clause 6.1.3), daily work applies it (8.1), and somebody checks that it works (8.3).
To design one, write the risk, what it does, its owner, when it acts, the evidence it leaves, and how you will know that it works.

| Kind | What it does | Example in the lab |
|---|---|---|
| Preventive | Stops the problem before it happens | An order needs the approval of somebody who did not ask for it |
| Detective | Notices the problem | An alarm when the spend is too high |
| Corrective | Limits the damage, or repairs | The switch that turns the system off, never tried on the real system |

**The plan to put them in place** adds who, when, with which means, and the evidence that closes each line. The first three columns come from the
[impact assessment](../../semana-26/results/impact_assessment.md), and the last two are this guide's proposal:

| Control | Owner | Due | Needs | Closed when |
|---|---|---|---|---|
| A second factor to sign in, and no sign-in with only a password | Builder | Before first use | A change in the sign-in service | A sign-in with only the password fails, and the test is saved |
| Review each table and column before connecting it | Privacy lead | Before first use | The list of tables | The list is signed, with what was left out and why |
| Training before access, then answers checked by hand each month | System owner | Before first use | Time of each team | The results of the exercise and the monthly checks are saved |
| A list of pending orders, and the queries behind each one | Builder | Before purchase orders | Work on the API | An approver finds and reviews an order without help |

A real plan replaces "before first use" with a date. First come the controls for the highest risks, and those that others depend on.

**How to decide.**
- **Written is not the same as working.** A policy that nobody follows is a control designed and not applied.
- **Annex A is a list to compare with,** so that nothing is forgotten. The risk decides, and a control from elsewhere can also be right.
- **The risk that is left** has to be accepted by somebody with the authority, in writing.
- **The lab's example:** the [threat model](../../semana-19/seguridad/threat_model.md) ties each finding to a control and a status. Five were fixed and verified live in
  week 20. The [AI notice](../../semana-27/results/transparency.md) was only tested offline: it is built, and it does not work for a user yet.

### 4.3 Processes, and how to write them down
**The idea.** A process turns something that comes in into something that goes out, with an owner, steps and a check. The management system is the set of them working
together (clauses 4.4 and 8.1): risk assessment feeds treatment, treatment feeds operation, operation feeds measurement, and measurement feeds the review.

**How to decide.**
- **Process or procedure?** The process is the work. The procedure is the way to do it, often in writing.
- **How much to write?** Enough for somebody else to do it the same way. It depends on the size, the risk and the skills of the people.
- **New or existing?** Use the processes that exist for purchasing, security or changes, and add what AI needs. A parallel system is usually the wrong answer.
- **The lab's example:** the [incident procedure](../../semana-26/governance/incident_procedure.md) has steps, owners and times. It was never used, so it shows only design.

### 4.4 Documents and records
**The idea.** A **document** says what to do, and it changes with versions. A **record** says what happened, and it must not change. Clause 7.5 covers both.

| Question | For a document | For a record |
|---|---|---|
| Who approves it? | Somebody with authority over the subject, before use | Usually nobody: whoever did the work creates it |
| Who can read it? | Everybody who needs it, in its current version | Fewer people. It can hold personal data |
| How does it change? | A new version, with a date and a reason | It does not. An error is noted, and the original stays |
| How long is it kept? | Until it is replaced. Old versions are marked | As long as the law, the contract and the purpose need |

**How to decide.**
- **An old version in use** is a failure of control, even if the new one is perfect. Documents from outside, such as a supplier's manual, also need control.
- **The form does not matter.** A wiki can be as valid as a signed file, if it has approval, versions and access.
- **The lab's example:** [automatic checks](../../.github/workflows/docs.yml) read the documents on each pull request that changes one, and Git keeps every version. The
  [privacy page](../../semana-27/results/privacy.md) has draft records of data processing. No rule says who approves, who reads and how long each document is kept.

### 4.5 Communication, with and without incidents
**The idea.** Clause 7.4 is about what is said, when and to whom. Most of it is routine. This table is our proposal, with the roles of the
[AI policy](../../semana-26/governance/ai_policy.md):

| What, with no incident | To whom | When | Who says it |
|---|---|---|---|
| The AI policy and its changes | Employees, and suppliers who need it | When it is approved, and at each change | Top management |
| What a system can and cannot do, and that it is AI | Its users | Before access, and in each answer | System owner |
| A change of model, data or use | Users and approvers | Before the change | System owner |
| Results against the goals | Top management and the teams | Before each review | Owner of the management system |
| How to raise a concern, and what past ones changed | Employees and people affected | All year, with a reminder | Privacy lead |

**With an incident:** limit the harm, keep the evidence, tell the people named in the procedure, and correct. One person speaks to the outside, and says what is known, what is
not, and when the next news will come. Counsel decides on the notices that the law requires.

**How to decide.**
- **The right message fits the audience:** practical for users, figures and decisions for top management. Sending everything to everybody is not transparency.
- **The lab's example:** the [incident procedure](../../semana-26/governance/incident_procedure.md) says who is told, when and by whom. It has no routine messages.

### 4.6 Training and awareness
**The idea.** **Competence (7.2):** the person can do the work. **Awareness (7.3):** the person knows the policy, why their part matters, and what happens if they do not follow it.

**How to decide.**
- **Start with the needs,** not with the course: what the role requires, what the person has, and how to close the distance. Hiring or a mentor can also do it.
- **Attendance is not competence.** An exercise, an observation or a test shows it. Keep who, what, when and the result.
- **The lab's example:** the [literacy plan](../../semana-26/governance/literacy_plan.md) says what each role must be able to do, with an exercise. Nobody has done it yet.

### 4.7 Daily operation, changes and resources
**The idea.** Run the work as planned (8.1), with the people, data, tools and computing that it needs (7.1), and plan the changes to the management system (6.3). AI can also
change with no work of yours: the supplier updates the model, or the data moves away from what was tested.

**One process for changes.** The lab's policy says what to repeat before a change, and not who approves each one. This proposal completes it:

| Step | What happens | Who |
|---|---|---|
| 1. Ask and classify | What changes, why, and how to go back. Large: model, data, tools, users or purpose. Small: the rest | Whoever needs it, with the builder |
| 2. Assess, if it is large | Read the risks and the impact assessment again. A new purpose needs a new assessment | System owner, and privacy lead if data changes |
| 3. Test | The same tests as before, with a passing rule fixed before the run | Builder |
| 4. Approve | Small: the operator. Large: the system owner, in writing. The builder never approves alone | As stated |
| 5. Release | Tell the users first. Keep the previous version | Operator |
| 6. Look again | Check the result after some days, and close the record | Operator |

**How to decide.**
- **A new purpose or new people affected?** Repeat the impact assessment (8.4). **A risk more likely or more harmful?** Repeat the risk assessment (8.2). Often both.
- **An urgent change** can go first and have its papers soon after, if somebody with authority accepts it. Look at the effects of a change that nobody planned.
- **Work given to a supplier** stays under the control of the organization.
- **The lab's example:** the [capacity page](../../semana-20/resultados/capacidad.md) shows one resource, the quotas of the account, and what a question takes from them.

### 4.8 Working with interested parties
**The idea.** They can affect the system, or are affected by it (clause 4.2). Some never chose it. Informing goes one way. Consulting goes both ways, and can change a decision.
1. **List the groups,** also those with no contract: suppliers, people named in the data, and those who may lose work.
2. **Ask early what each one needs or fears,** in their words: interviews, a representative or a pilot group. Protect those who speak, above all employees.
3. **Write down what they said and what you did with it,** also when the answer was no. Tell them the result, and ask again after a large change.

**How to decide.**
- **Give more attention to those with more influence or more harm at stake.** A group with little power and a serious harm must not fall off the list.
- **The lab's example:** the [impact assessment](../../semana-26/results/impact_assessment.md) names the groups, with benefits and harms. **Nobody was consulted.**
  Only a real client can change that.

## Pairs that are easy to confuse

| This | Is not this | How to tell them apart |
|---|---|---|
| Risk treatment plan | Statement of applicability | Who does what and when, against which controls apply and why |
| Document | Record | What to do, against what was done |
| Competence | Awareness | Can do the work, against knows why it matters |
| Risk assessment | Impact assessment | Effect on the organization's goals, against effect on people and society |
| Incident | Nonconformity | Something harmful happened, against a requirement was not met. One event can be both |

## Sources
- [NIST AI Risk Management Framework, core][nist], read on 2027-01-01 by a tool that answered questions about the page. A draft of version 2.0 exists: check for changes.
- [Clause topics](../../semana-26/toolkit/references.json) and [what confirms each one](../../semana-26/results/sources.md), read on 2026-12-28.
- **Ours:** the advice to decide, the kinds of control, the plan of controls, the messages and the process for changes. They are study aids, and not text of the standard.

[nist]: https://airc.nist.gov/airmf-resources/airmf/5-sec-core/
