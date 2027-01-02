# Phase 6 · Week 28: ISO/IEC 42001 Lead Implementer, and the close of the governance phase

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-28/`. Each activity closes with a PR, green checks and a merge. This week's files and names are in
English, as in weeks 25 to 27.

- **Topic:** the PECB ISO/IEC 42001 Lead Implementer exam: how an organization plans, runs, checks and improves an AI management system (AIMS).
- **Practice:** a map of the exam's six domains against what weeks 25 to 27 built; the documents of a management system that the lab still lacks, written for
  an invented company; an internal audit of them; study guides and original practice questions; and one page that puts the governance offer together.
- **Criterion 28 (approved by Manuel on 2027-01-01):** every competency of the exam has a status backed by a file of this repository or a stated gap; the five
  clauses that week 26 left as gaps have a worked example that an internal audit has checked; the study guides and the question bank cover the six domains, in
  our own words and with sources; the governance offer fits on one page with links to its evidence; and the exam has a date, or a written reason why not.
- **The certificate is apart.** The phase closes with it, by May 2027 at the latest. The repository cannot pass the exam, so its result is recorded when it exists.
- **Why it matters for clients:** week 26 showed documents about one system. A client that wants ISO/IEC 42001 needs the organization around it: a scope, leaders who
  sign, goals, an audit and a review.

> **Not legal advice, and not a certification.** Nothing in this week says that LegacyBridge, the lab or the invented company conforms to ISO/IEC 42001.

## The exam, as PECB states it

Read on 2027-01-01. Activity 1 read the candidate handbook in full and corrected this table. The [exam page](results/exam_and_sources.md) has the details and the
sources.

| Item | Value |
|---|---|
| Domains | 1 principles and concepts; 2 requirements; 3 planning; 4 implementation; 5 monitoring and measurement; 6 continual improvement and preparation for the audit |
| Questions | 80, multiple choice, one right answer of three, some of them about a scenario |
| Weight by domain | 17, 5, 20, 18, 10 and 10 questions for domains 1 to 6 |
| Time and passing score | 3 hours, 70%. People who take it in a language that is not their own can ask for 30 more minutes |
| Open book | The standard on paper, the course materials and the notes taken in the course |
| Course | 5 days, the last one for the exam. It includes the materials, the exam, one retake within 12 months and the certification fees. It is not required for the exam |
| Level of the certificate | Provisional Implementer: no experience. Implementer: 2 years, 1 in AI management, and 200 hours of AIMS projects. Lead Implementer: 5 years, 2 in AI management, and 300 hours |

Sources: [course page](https://pecb.com/en/education-and-certification-for-individuals/iso-iec-42001/iso-iec-42001-lead-implementer),
[candidate handbook](https://pecb.com/pdf/candidate-handbooks/pecb-candidate-handbook-iso-iec-42001-lead-implementer.pdf),
[certification scheme](https://pecb.com/pdf/brochures/isoiec-42001-certification-scheme.pdf) and [exam rules](https://pecb.com/en/exam-rules-and-policies).

**Passing the exam does not give the Lead Implementer title by itself.** It needs the experience above, with references. Without it, the certificate is the
Provisional one. Only Manuel can say which hours count, and PECB decides.

## What this week receives

| From | What |
|---|---|
| Week 25 | The register of obligations and the crosswalk to NIST and the EU AI Act, for the clauses on context, risk and impact |
| Week 26 | The [38 controls and 27 clauses](../semana-26/results/statement_of_applicability.md): 59 partial, 6 gaps, none covered. The impact assessment, the policy, the literacy plan, the incident procedure and the blank template |
| Week 27 | The [supplier checklist](../semana-27/checklist/checklist.md) as an example for A.10, the [privacy records](../semana-27/results/privacy.md) as documented information, and the [live tests](../semana-27/results/fixes_live.md) as an example of finding, fixing and checking again |

**The five clauses with a gap:** 4.3 scope, 4.4 the system itself, 5.1 top management, 9.2 internal audit and 9.3 review by management. The sixth gap is control A.2.3, how the
AI policy fits the other policies.

## Default decisions

- **An invented company, and it says so on every page.** The five gaps need an organization, and the lab is not one. The example uses the distributor of LegacyBridge's
  synthetic data. Invented signatures and minutes are marked as examples, and week 26's verdicts do not change because of them.
- **No text of the standard, the course or the exam in the repository.** The standard and the course are protected by copyright, and the exam's content is confidential.
  Guides and questions are original. If Manuel buys the standard, it stays outside git, and only clause numbers and our own words come in.
- **Reuse, do not copy.** Week 26's clause list and builders, and week 23's map and drill.
- **Personal results stay outside git,** as in week 23: scores, the exam date, receipts and the certificate number.
- **$0 by default.** No model and no deployment. Each PR runs the paid `regresion` check.

## Activities

"My time" is Claude's working time. It leaves out the checks on GitHub and Manuel's review.

| # | Activity | Tasks | My time |
|---|---|---|---|
| 0 | Preparation | This plan; `semana-28/**` in the required check; the `eval-semana-28` workflow; the row in the README | 8 min |
| 1 | The exam and the sources | Read the handbook and confirm every row marked (*); confirm the edition of the standard; list of sources with dates | 8 min |
| 2 | The coverage map | One row per competency of the six domains, with its evidence, what is missing and the clause; a checker that rejects a path that does not exist | 15 min |
| 3 | The missing documents | For the invented company: scope, map of processes, commitment of management, goals with figures, audit program, agenda and minutes of the review, register of nonconformities; and how the AI policy fits the others (A.2.3) | 20 min |
| 4 | The internal audit | A separate agent audits activity 3 and week 26 against the 27 clauses, with findings, causes and corrections. It is practice, not a real audit | 15 min |
| 5 | The study guides | One page for each domain: what it asks, how to decide, and the lab's own example | 20 min |
| 6 | The question bank | Original questions in the format of the exam, with the reason for each option; the drill of week 23 adapted to three options and 70% | 20 min |
| 7 | The governance offer | One page for a client: what the AI Opportunity & Risk Assessment includes, with a link to each example, what it does not include, and what the client must provide | 8 min |
| 8 | The exam | Manuel decides: course or self-study, the purchase of the standard, the date and the practice | – |
| 9 | The review | A separate agent checks exam facts, clause numbers, questions and the offer against their sources | 10 min |
| 10 | The close | README, criterion 28, the close of phase 6 and the hand-off to week 24 | 8 min |

**Total: about 2 h 15 min of Claude's time.** Activity 8 is Manuel's: the course takes 5 days and the exam 3 hours. How long the study takes depends on the first practice score.

## Order of work

```
0 preparation ──► 1 exam and sources ──► 2 map ──┬──► 3 documents ──► 4 internal audit ──┐
                                                 ├──► 5 guides ──► 6 questions ──────────┼──► 9 review ──► 10 close
                                                 └──► 7 offer ───────────────────────────┘
8 (Manuel) can start at any time. The standard helps most before 3.
```

Activities 3, 5 and 7 can run at the same time.

## Cost

| Item | Cost | Who decides |
|---|---|---|
| Claude's work on the repository | No model and no cloud. About 0.032 USD for each PR (0.132 at most) for the `regresion` check | The usual permission for each PR |
| The standard, ISO/IEC 42001:2023 | [225 CHF at the IEC store](https://webstore.iec.ch/en/publication/90574), read on 2027-01-01 | Manuel |
| The exam without the course | 1,000 USD for the exam and 500 USD for the application. Each retake is paid | Manuel |
| The course, or self-study through a partner | PECB does not publish the prices. Both include the exam, one free retake and the certification fees. Ask for two quotes of each | Manuel |

## Dates

- **2027-01-18:** review the Colorado entries of [week 25's register](../semana-25/register/us.json). It is outside this week, but it falls close to it.
- **2027-03-31:** the same for the entries of the CCPA and New York.
- **Week of 2027-05-03:** the target of the [AIP-C01 exam](../semana-23/Fas5Sema23.md). The phase plan also puts May 2027 as the limit for this certificate. **Recommendation:** take this
  exam by the end of March, so the two do not meet.

## Risks

- **False confidence.** The same author writes the guides and the questions, so a high score shows recall. An official practice, or the quizzes of the course, decide.
- **The standard was not read.** Without buying it, the clauses rest on their topics, as in week 26. For somebody who does not take the course, it is also the only text on AI management allowed in the exam.
- **Examples taken as evidence.** The invented company could look like a real client. Every page of activity 3 will say that it is not, and a test will check it.
- **Old figures.** Fees and rules change. Activity 1 reads them again and gives the date.

## Log

- 2027-01-01: plan written by Claude at Manuel's request, from the hand-offs of weeks 25 to 27 and PECB's public pages. The program plan gives the topic, the PECB certificate, and no
  practice or criterion, so Claude proposed both.
- 2027-01-01: Manuel approved the plan and criterion 28. The choices of activity 8 (the course, the standard and the date) are still open.
- 2027-01-01: activity 1 read the handbook. It confirmed the format, the length, the score, the materials and the fees, and gave the weights of domains 4 and 5. The free retake
  needs a partner's course, and self-study through a partner is a third way to the exam.
- 2027-01-01: Manuel authorized activities 2 to 7, 9 and 10 with their PRs and merges, up to 1.50 USD in checks.
- 2027-01-01: activity 2 made the [map](results/exam_map.md) of the 47 competencies. It gives the work of activities 3 to 6.
- 2027-01-01: activity 3 wrote the [example documents](company/README.md) of an invented company. In the example, purchase orders stay off, as the impact assessment
  advises. Activity 7 wrote the [offer](offer/governance_offer.md). Its price is a decision of Manuel.
- 2027-01-01: activity 4 was a [practice audit](results/internal_audit.md) by a separate agent: 2 major findings, 13 minor ones and 5 chances to improve. The five clauses that
  week 26 left as gaps conform in the example. 13 findings were corrected, and 7 stay open with a reason.
- 2027-01-01: activities 5 and 6 wrote the six [study guides](study/domain1.md) and 80 questions (#546).
- 2027-01-01: activity 9, the [review](results/review.md), corrected who accepts a risk, the wait before a retake, who can certify, four corrections of the audit, and the map.
- 2027-01-01: activity 10 closed the week. Criterion 28 is met, with notes. The exam has no date: the quotes and the purchase of the standard come first, and both are Manuel's.
