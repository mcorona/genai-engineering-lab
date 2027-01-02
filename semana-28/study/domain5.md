# Domain 5: monitoring and measurement

> **Not legal advice, and not a certification.** This guide rests on the topics of the clauses of ISO/IEC 42001, in our own words, because the standard
> was not bought. Check the wording in the standard before you rely on a detail. The examples marked as invented describe no real company.

## What the exam asks
**10 of the 80 questions, 12.5%,** over 6 competencies ([exam facts](../results/exam_and_sources.md#the-six-domains)). In the [map](../results/exam_map.md), four are partial
and two are gaps: the internal audit program and the review by top management. Both need an organization, and the lab is not one.

**The idea that joins the domain:** three looks at the same system. Each one feeds the next.

| Look | Clause | Who | Question it answers |
|---|---|---|---|
| Measurement | 9.1 | Those who run the work | What do the figures say? |
| Internal audit | 9.2 | Somebody impartial | Do we do what the standard and our own rules ask, and does it work? |
| Review | 9.3 | Top management | Is the system still right for us, and what do we change? |

## The competencies

### 5.1 Measure whether the management system works
**The idea.** Decide before you measure: what, how, when, who measures, who judges the result, and against which figure (clause 9.1). A number with no threshold
and no owner changes nothing. The exam can mix two levels:

| Level | Example of a measure | What it does not say |
|---|---|---|
| The AI system | Share of right answers, cost per question, answers in the wrong language | Whether the organization manages its AI |
| The management system | Share of AI systems with a current impact assessment; corrective actions closed on time; people trained before access | Whether a given answer is right |

**How to decide.**
- **Useful beats easy.** Choose the measure that would make somebody act, even if another one is simpler to collect.
- **A count of work is not a result.** "Twelve courses given" says what was done. "Nine of ten people found the wrong answers" says what it achieved.
- **Look at the method too.** If two people measure the same thing and get different results, fix the method before you judge.
- **Use early and late signs.** Overdue actions warn you before the harm. Incidents tell you after it.
- **The lab's example:** the [dashboard](../../semana-20/resultados/tablero.md) has four alarms on cost, spend, tokens and throttling. They watch one system, and none of them
  looks at wrong answers. Nothing there measures a management system.

### 5.2 Say how far the goals were met
**The idea.** Each goal (clause 6.2) needs a figure, a date and an owner, so that the answer is not an opinion. Compare, explain the difference, and decide what to do next.

**How to decide.**
- **Fix the rule before the result.** A threshold chosen after seeing the figure shows nothing.
- **Met, partly met or not met,** each with its evidence. "In progress" is a status, and not a result.
- **A goal not met is not always a nonconformity.** The failure is to notice it and do nothing. Look for the cause, and change the plan, the means or the goal.
- **Changing the goal** is allowed if somebody with authority decides it and writes the reason. Lowering it in silence is not.
- **The lab's example:** the [optimized run of week 20](../../semana-20/resultados/optimizado.md) passed 16 of 20 tasks, with a rule fixed before it. There was no regression
  against the corrected run of the same week. There was one against the local version of week 17, which passed 20 of 20. **Always say against what you compare.** The
  [exit criteria](../../docs/exit-criteria.md) are another example: a box is checked only when its evidence is in the repository.

### 5.3 The program of internal audits
**The idea.** The **program** is the set of audits over a period: which ones, how often, with which method, who does them and how they are reported. The **plan** is for one
audit: its dates, its scope and its criteria. To build the program (clause 9.2):
1. List the processes and the AI systems in the scope.
2. Put first what matters more: higher risk, recent changes and bad results in earlier audits. NQA, a certification body, names [similar points][nqa-internal].
3. Cover the whole system over the period. Not everything needs the same frequency.
4. Choose auditors who know how to audit and are impartial.
5. Report to the managers who can act, keep the records, and check that the corrections worked.

**Independence.** Nobody audits [their own work][nqa-checklist]. The auditor can be an employee. In a small company, two areas can audit each other, or somebody from
outside can do it. A consultant who wrote the documents is not impartial about them.

**How to decide.**
- **Independent or competent?** Both. An impartial person who does not understand the subject finds little.
- **An auditor does not fix.** They report what they found, and the owner of the process decides the correction.
- **First, second or third party?** The organization audits itself; a customer audits its supplier; an outside body with no interest in the result audits for a certificate.
- **The lab's example:** in the [reviews of week 26](../../semana-26/results/review.md), reviewers who had not written the documents compared them with their evidence. That is the
  independence of an audit, but the page says that it was not one: there was no program, and AI agents did it.

### 5.4 Review on a schedule
**The idea.** Between audits, somebody looks at whether the system still fits and still works. The review has dates, and it also starts after an event: a new law, a serious
incident, a change of supplier or a new use of the AI.

| What to look at | Question | A sensible rhythm (our proposal) |
|---|---|---|
| The measures and the open actions | Is a figure outside its threshold? Is an action late, and why? | Every month |
| Risks and impact assessments | Did something change that makes them old? | Every quarter, and at each large change |
| The policy and the goals | Do they still say what the organization wants? | Every year, and after a serious incident |

**How to decide.**
- **Three words are close.** **Suitable:** it fits the organization. **Adequate:** it is enough for the need. **Effective:** it gives the planned result. After the company changes its
  business, a system can be effective and no longer suitable.
- **The lab's example:** the [reviews of week 26](../../semana-26/results/review.md) changed conclusions, but they were done once. The [AI policy](../../semana-26/governance/ai_policy.md)
  asks for a review every year and after any serious incident. It is a draft, and the first review has not happened.

### 5.5 The review by top management
**The idea.** Those who decide the money and the direction look at the whole system and take decisions (clause 9.3). It is not a presentation that they receive.

| What comes in | What goes out |
|---|---|
| What happened with the decisions of the last review | Decisions on what to improve |
| Changes outside and inside, and what interested parties now need | Changes to the management system |
| Results: measures, goals, audits, nonconformities and corrections | People, money or time for those changes |
| Ideas to improve | An owner and a date for each decision |

The left side is close to what [NQA lists][nqa-checklist] for management systems in general. The exact list for AI is in clause 9.3 of the standard (to confirm).

**How to decide.**
- **Who leads it?** Top management. The owner of the management system prepares it and does not replace it.
- **What shows that it happened?** Minutes with decisions, owners and dates. Slides alone show what leaders were told, and not what they decided.
- **How often?** At planned times. A young system, or one with many changes, needs it more often.
- **Before the certification audit?** Yes. NQA asks for a review that was held and documented, and [not only planned][nqa-checklist].
- **The lab's example:** none, because the lab has no top management. [Week 26](../../semana-26/results/statement_of_applicability.md) records the gap.

### 5.6 Nonconformities, and how to report them
**The idea.** A nonconformity is a requirement that is not met (clause 10.2). The requirement can come from the standard, from a law or contract that the system includes, or
from the organization's own rules. With no requirement, there is no nonconformity: it is an opinion, or an idea to improve.

| Grade | What it means, in our words | Example (invented) |
|---|---|---|
| Major | A requirement is missing, or there is serious doubt that the system can give its results | No internal audit was ever done, and none is planned |
| Minor | One lapse in something that works in general | One of thirty users got access before the training |
| Opportunity to improve | Nothing fails. There is a better way | The training could use examples of each area |

**How to decide the grade.** The grades follow what [NQA publishes][nqa-nc], and other bodies can use other words.
- **Ask two things:** is it isolated or does it repeat, and can the system still do its work? The cost of the repair does not decide.
- **Several minor ones on the same requirement** can show that the whole process fails, and become a major one (to confirm with the rules of each body).
- **A past correction that did not work** is a serious sign. NQA calls it a common source of major ones.

**How to write it.** Three parts: the **requirement**, the **evidence** (what, where, when, how many of how many) and the **failure**. An invented example:

> The training plan says that nobody gets an account before the course. Of 30 accounts checked on March 3, one was opened 12 days before its owner took the
> course. The rule was not followed in that case. Minor.

It names no culprit, and it gives no solution. **The whole report** has the goal, the scope, the criteria, the dates, the auditors, what was done well, the findings with their grade,
the conclusion, and what could not be checked. An audit looks at a sample, and the report says so.

**The lab's example:** [three defects](../../semana-26/results/defects.md), each with where it was seen, its cause and its fix. They are good records of errors, and not
nonconformities, because none names the requirement that was not met.

## Pairs that are easy to confuse

| This | Is not this | How to tell them apart |
|---|---|---|
| Monitoring | Measurement | Watching how something goes, against getting a figure |
| Internal audit | Review by top management | Impartial check against criteria, against decisions by those who lead |
| Audit program | Audit plan | Several audits over a period, against one audit |
| Audit criteria | Audit evidence | What you compare with, against what you saw |
| Finding | Nonconformity | Any result of the comparison, good or bad, against only the one that fails |
| Effective | Efficient | It gives the result, against it gives it with few means |

## Sources
The NQA pages were read on 2027-01-01 by a tool that answered questions about each one. NQA is one certification body, and its words are not those of the standard.
- NQA: [nonconformities][nqa-nc]; [internal audits][nqa-internal], about ISO 9001; and [preparation checklist][nqa-checklist], about management systems in general.
- [Clause topics](../../semana-26/toolkit/references.json), read on 2026-12-28, and [exam facts](../results/exam_and_sources.md).
- **Ours:** the advice to decide, the measures, the rhythm of the reviews and the invented examples.

[nqa-nc]: https://www.nqa.com/en-us/clients/non-conformities
[nqa-internal]: https://www.nqa.com/en-gb/resources/knowledge-hub/internal-audits
[nqa-checklist]: https://www.nqa.com/en-us/resources/blog/october-2026/iso-implementation-and-audit-preparation-checklist
