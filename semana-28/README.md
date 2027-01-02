# Week 28: ISO/IEC 42001 Lead Implementer, and the close of the governance phase

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

How an organization directs its AI, and not only one system: the preparation for the PECB ISO/IEC 42001 Lead Implementer exam, with what weeks 25 to 27 built as the worked
example. The plan, with its decisions and log, is [Fas6Sema28.md](Fas6Sema28.md).

> **Not legal advice, and not a certification.** Nothing here says that LegacyBridge, the lab or the invented company conforms to ISO/IEC 42001.

**Status: complete,** except for the exam, which is Manuel's. Criterion 28 is met, with the notes under [Limitations](#limitations).

## The result

- **The exam, from PECB's own documents:** 80 questions in 3 hours, 70% to pass, open book. Domains 1, 3 and 4 hold 55 of the 80 questions. There are three ways to it: alone, with a
  course, or with self-study through a partner ([exam and sources](results/exam_and_sources.md)).
- **A map of its 47 competencies,** each with a file that backs its status and what is missing ([map](results/exam_map.md)).
- **An example management system for AI,** in eight pages, for an invented company. It fills the six gaps that week 26 left ([company](company/README.md)).
- **A practice audit of it** by a separate agent: 2 major findings, 13 minor ones and 5 chances to improve. The five clauses that were gaps conform in the example. Both major findings
  stay open, because they need a real company ([audit](results/internal_audit.md)).
- **Six study guides and 80 original questions,** with the weight that each domain has in the exam ([guides](study/domain1.md)).
- **The governance offer on one page** ([offer](offer/governance_offer.md)).

## What is here

| Document | What it answers |
|---|---|
| [Exam and sources](results/exam_and_sources.md) | The rules, the fees, the levels of the certificate, and where each fact comes from |
| [Exam map](results/exam_map.md) | What the lab can show for each competency |
| [Example company](company/README.md) | Scope, processes, leadership, risks, goals, audit program, review by management and nonconformities |
| [Practice audit](results/internal_audit.md) | What an auditor would find in those documents, and what was corrected |
| Guides: [1](study/domain1.md), [2](study/domain2.md), [3](study/domain3.md), [4](study/domain4.md), [5](study/domain5.md) and [6](study/domain6.md) | What each domain asks, and how to choose between similar answers |
| [Governance offer](offer/governance_offer.md) | What a client gets, with an example of each piece |
| [Review](results/review.md) | What an independent review corrected, and what is left |

## Study

1. Read the guide of a domain. Start with 3, 4 and 1, which have more questions.
2. Practice with the lab's own questions:

```bash
uv run --no-sync python semana-28/study/practice.py --questions 20 --domain 3
```

3. With no options it asks the 80 questions, with the weights of the exam. It compares the score with 70% and lists the competencies to review. The results stay in
   `~/.local/share/iso-42001/`, outside this public repository.

**What the bank is not:** the questions are original, and none comes from PECB. The same author wrote the guides and the questions, so a high score shows recall. The quizzes of a
course, or an official practice, say how ready you are.

## Run it

Free and offline:

```bash
uv sync --locked --only-group semana21
uv run --no-sync python semana-28/exam/build_exam_map.py
uv run --no-sync python -m pytest -q semana-28/tests
```

`uv sync --only-group` replaces the packages of the active environment. Set `UV_PROJECT_ENVIRONMENT` to another folder to keep it.
[`eval-semana-28`](../.github/workflows/eval-semana-28.yml) runs the same on pull requests, with no credentials and no model.

## Cost

No model and no cloud, apart from the `regresion` check, which calls a paid model on each pull request.

## Limitations

- **The standard was not read.** It is sold and was not bought. Every verdict, guide and question rests on the topic of each clause. In the guides, "(to confirm)" marks what no public
  page confirmed.
- **The company is invented,** and its records describe things that did not happen. They are not evidence of anything, and week 26's verdicts did not change because of them.
- **The audit and the review were done by AI agents,** not by auditors. They read documents, and talked with nobody.
- **The exam has no date yet,** and this is why: the three ways to it have different prices, two of them are not published, and the standard is not bought. Manuel asks for the quotes first.
  The recommendation is to take it by the end of March 2027, before the AWS exam of May.
- **Passing does not give the title by itself.** The level of the certificate depends on years of work and on project hours that somebody else confirms.

## The close of phase 6, and the hand-off

Weeks 25 to 28 have their criteria met, each with notes. The certificate closes the phase, by May 2027 at the latest.

- **Manuel, for the exam:** quotes for the course and for self-study, the purchase of the standard, the date, and two references.
- **Manuel, for the offer:** its price.
- **Week 24** goes on with the [AWS exam](../semana-23/README.md#hand-off-to-week-24), whose two gaps were user feedback and fairness. Week 27's [fairness test](../semana-27/results/fairness_live.md) helps
  with the second one.
- **Dates:** on 2027-01-18, the Colorado entries of [week 25's register](../semana-25/README.md#the-register); on 2027-03-31, those of the CCPA and New York.
- **With no date yet:** a deployment that shows the notice, the filters and the rules of the agent, and the treatments that week 26 asks for before a real client.
