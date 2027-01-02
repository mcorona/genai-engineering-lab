# Domain 6: continual improvement and the certification audit

> **Not legal advice, and not a certification.** This guide rests on the topics of the clauses of ISO/IEC 42001, in our own words, because the standard
> was not bought. ISO/IEC 17021-1 and ISO/IEC 42006 were not read either: what we say about them comes from public pages. "(to confirm)" marks what no page
> that we opened confirmed.

## What the exam asks
**10 of the 80 questions, 12.5%,** over 8 competencies ([exam facts](../results/exam_and_sources.md#the-six-domains)). In the [map](../results/exam_map.md), the four about
improvement are partial. The four about the certification audit are gaps, because the lab has never been through one.

### 6.1 Find the root cause and plan the action
**The idea.** When something does not conform (clause 10.2), there are two jobs. **Correction** repairs what is wrong today. **Corrective action** removes the cause, so
that it does not come back. Between them there is a question: why did it happen?

| Method | Use it when | Be careful |
|---|---|---|
| **Five whys** | One problem with one chain of causes | Five is not a fixed number. Stop at a cause that you can act on, and check each answer with facts |
| **Cause and effect diagram** (fishbone, Ishikawa) | There can be many causes, and a group looks for them by family: people, method, tools, data | It gives possible causes. Test them |
| **Pareto** | There are many failures, and you must choose where to start: count them by type, from most to least | The most frequent is not always the most harmful |

NQA, a certification body, names the diagram and the five whys as [tools for this step][nqa-nc]. When to use each method is our summary of common practice (to confirm).

**Five whys, with a cause that is not technical (invented).** An employee trusted a wrong figure. Why? She did not know that the answers can be wrong. Why? She had not
taken the course. Why? Her account was opened before it. Why? Whoever opens accounts does not see who took the course. Why? The process for access has no step that asks
for it: that is the **root cause**. The correction: give her the course, and check what she decided. The corrective action: no account without the record of the course.

**How to decide.**
- **"Human error" is rarely the root cause.** Ask what let the error happen or pass. "Train them again" is often only a correction.
- **Look for the same problem elsewhere** before you close the analysis. The size of the action fits the effect: not every lapse needs a project.
- **The lab's example:** of the [11 failures of week 19](../../semana-20/resultados/linea_base.md), five came from one budget set for another model: a small Pareto. The
  [three defects](../../semana-26/results/defects.md) also say why the tests missed them, which is a cause in the process and not in the code.

### 6.2 Follow each nonconformity until it closes
**The idea.** An action that is done is not yet an action that worked, so the register keeps both dates apart. The order: **correct** and deal with the effects; **analyze**
the cause, and whether it exists elsewhere; **act**, with an owner, a date and evidence; **check**, after enough time, that the problem did not come back; and **close**, with
any change to the risks or to the management system. It is better if the owner of the action is not the one who checks it.

**How to decide.**
- **"The procedure was updated" is only the action,** so it closes nothing. If the problem comes back, open the analysis again. A new date needs a written reason.
- **The lab's example:** the [threat model](../../semana-19/seguridad/threat_model.md) has findings with severity, action and status. Some say "fixed" and "verified live" with a
  date, and others are still open. It covers security, and not the management system.

### 6.3 Advise an organization on how to keep improving
**The idea.** Clause 10.1 is about getting better over time, also when nothing fails. Advice to an organization, and not to a project:
- **Use what it already has.** Audits, measures, complaints, incidents and ideas go to one list. **Choose few,** by the harm they avoid and the effort they need.
- **Ask for a decision, with an owner and money,** in the review by top management. **Measure before and after,** or nobody knows whether it improved.

**How to decide.**
- **The consultant proposes, and the organization decides.** Advice that it can keep up alone is better than advice that needs the consultant every month.
- **The lab's example:** [what to do first](../../semana-26/results/statement_of_applicability.md#what-to-do-first) separates what the lab can close alone from
  what needs a client.

### 6.4 Put the improvement process in place
**The idea.** Plan, do, check, act, and start again. The routine covers the whole system, and not only the software. The rhythm is our proposal:

| What | When | Question |
|---|---|---|
| Errors, concerns and harms | Every month, and at once if serious | Which error repeats? Is there a harm that the impact assessment does not name? |
| Training | Every quarter | Which mistakes do trained people still make? |
| The policy, the roles, the goals and this routine | Every year | Do they still fit? How many ideas ended in a change that worked? |

**The lab's example:** [one full turn in week 27](../../semana-27/results/fixes_live.md). Tests found errors, new rules corrected them, and the same questions were asked
again. The agent invented a profit margin in 3 of 6 answers before, and in 0 of 6 after. The sample is small, and one turn is not a routine.

### 6.5 The steps, from the application to the renewal
| Step | What happens |
|---|---|
| 1. Get ready | The system has run for some time, with an internal audit and a management review done. NQA asks for [at least three months][nqa-process] |
| 2. Apply and agree | The organization describes its activity, its size, its sites and the scope. The body sends a proposal, and both set the dates |
| 3. Stage 1, then stage 2 | Is the organization ready? Then, does the system work and conform? |
| 4. Correct | The organization answers the nonconformities. A major one stops the certificate [until the action is taken and verified][nqa-process] |
| 5. Decide | The auditors recommend, and the body decides. It should be somebody who did not do the audit (to confirm) |
| 6. Yearly visits | Smaller audits, on a part of the system, to see that it is kept up and improves |
| 7. Renew | The certificate [lasts three years][nqa-process]. A full audit starts a new cycle |

**How to decide.**
- **Who certifies?** The certification body, and never ISO, the consultant or the accreditation body.
- **What is certified?** The management system of an organization, within its scope. Not an AI system, a product or a person.
- **Is it required?** Not by the standard: an organization can [use it with no outside audit][pecb]. A customer or a contract can ask for the certificate.
- **Something large changed between visits?** Tell the body, for example about new sites, new activities or a different size.

### 6.6 Choose the certification body
**The idea.** A **certification body** audits organizations. An **accreditation body** audits the certification bodies.

| Standard | For whom | What a public page confirms |
|---|---|---|
| ISO/IEC 42001 | The organization | It is what the audit compares with |
| ISO/IEC 17021-1 | Bodies that certify any management system | Accreditation bodies [audit them against it][pecb] |
| ISO/IEC 42006:2025 | Bodies that certify AI management systems | First edition, July 7, 2025. It [adds requirements to ISO/IEC 17021-1][iec], and can be used for accreditation |

**How to check a body,** following [UKAS][ukas-check], the accreditation body of the United Kingdom:
1. **The accreditation body:** is it on the list of those who signed the international agreement of mutual recognition?
2. **The certification body:** look for it on the website of the accreditation body. **Its accreditation must cover ISO/IEC 42001.** One for ISO 9001 is not enough.
3. **A certificate:** ask the body that issued it. The global database, IAF CertSearch, [is not complete][ukas-faq], so a missing certificate is not always false.
4. **Then compare** knowledge of your sector and of AI, competence of the auditors, languages, places, dates, and the price of the **three years**.

**How to decide.**
- **A name that changed:** on January 1, 2026, [Global Accreditation Cooperation Incorporated][iaf] replaced IAF and ILAC, the two international groups for accreditation.
  The old marks stay valid until the new one is fully in use. Study material can still say IAF.
- **Warning signs:** it promises the certificate, its price leaves no time for an audit, or it offers to write your documents and then certify you. Consultancy and
  certification have to stay apart, so that the audit is impartial. The exact rule is in ISO/IEC 17021-1 (to confirm).
- **No accreditation?** It is not illegal by itself, but [nobody impartial has checked the competence of the body][ukas-faq]. Start with accreditation, and then look at the price.

### 6.7 The stages of the audit
| | Stage 1 | Stage 2 |
|---|---|---|
| Question | Are you ready? | Does it work, and does it conform? |
| Looks at | The scope, the policy, the method for risks, the statement of applicability | The work itself: interviews, records, samples of processes and controls |
| Result | Areas of concern, and the plan for stage 2 | Nonconformities, ideas to improve, and a recommendation |
| What follows | Close the concerns. Those left open can become nonconformities | Correct, and then the body decides |

**How to decide.**
- **The time between them** is for closing the concerns. Schellman, a certification body, speaks of [4 to 12 weeks, and no more than six months][schellman]: after
  that, stage 1 may have to be repeated. Ask your body for its own rule.
- **The scope is not clear, or a document is missing:** stage 1. **The document is right and people do something else:** stage 2.
- **Stage 1 is not the internal audit.** Somebody from outside does it, and it does not replace yours. A visit before it, to find gaps, is optional.

### 6.8 Prepare the people
**The idea.** The auditor wants to see how the work is done. People should be able to say what they do, show it, and find the document that they use. NQA
[says something similar][nqa-checklist]. Explain that the audit looks at the system, and not at the person, and practice with a colleague.

| Who | What they may be asked | What to have at hand |
|---|---|---|
| Top management | Why this system, which goals, and what they decided in the last review | The policy and the minutes |
| Owner of an AI system | The risks, the harms to people, and who approved the last change | The assessments and the record of changes |
| Operator | What you do when an alarm goes off. Show me the last one | The procedure and the record |
| User | What the system must not be used for, and where to report a problem | The notice and the training |

**How to decide.**
- **Answer what was asked, with the truth, and show it.** "I do not know, but this person does" is a good answer. Do not guess.
- **A problem that is already known** is shown with its corrective action, and not hidden. If you do not agree with a finding, bring evidence, and then use the appeal of the body.
- **Discard any option that** changes records, gives people a script or keeps somebody away from the auditor. A record with a false date is fraud, and not preparation.
- **The lab's example for 6.5 to 6.8:** none. [Week 26](../../semana-26/results/statement_of_applicability.md) explains why the records cannot be written the week before.

## Pairs that are easy to confuse
| This | Is not this | How to tell them apart |
|---|---|---|
| Correction | Corrective action | Repairs the case, against removes the cause |
| Certification | Accreditation | For the organization, against for the body that certifies |
| Area of concern | Nonconformity | Stage 1, with time to close it, against a requirement not met |
| Yearly visit | Renewal | A part, each year, against the whole, every three years |
| Certificate of a person | Certificate of an organization | After an exam, against after an audit |

## Sources
Read on 2027-01-01 by a tool that answered questions about each page. Each deadline is that of one body.
- [IEC store, ISO/IEC 42006:2025][iec]; [PECB, certification and accreditation][pecb]; UKAS, [checks][ukas-check] and [questions][ukas-faq]; [IAF, its replacement][iaf].
- NQA: [the process][nqa-process], [nonconformities][nqa-nc] and [the checklist][nqa-checklist]. Schellman: [the ISO/IEC 42001 process][schellman].
- [Clause topics](../../semana-26/toolkit/references.json), read on 2026-12-28.
- **Could not be read:** ISO's page on ISO/IEC 42006, and the pages of ANAB, the accreditation body of the United States. Both sites refused the automated reading. Look by hand.

[iec]: https://webstore.iec.ch/en/publication/108460
[pecb]: https://pecb.com/en/article/iso-compliance-certification-and-accreditation-explained
[ukas-check]: https://www.ukas.com/accreditation/about/validating-ms-certificates/
[ukas-faq]: https://www.ukas.com/faqs/
[iaf]: https://iaf.nu/en/news/global-accreditation-cooperation-incorporated-launch-unifies-international-accreditation-organisations-and-strengthens-worldwide-trust/
[nqa-process]: https://www.nqa.com/en-gb/resources/knowledge-hub/certification-process
[nqa-nc]: https://www.nqa.com/en-us/clients/non-conformities
[nqa-checklist]: https://www.nqa.com/en-us/resources/blog/october-2026/iso-implementation-and-audit-preparation-checklist
[schellman]: https://www.schellman.com/blog/iso-certifications/iso-42001-certification-processs
