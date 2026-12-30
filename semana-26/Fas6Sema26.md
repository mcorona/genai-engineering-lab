# Phase 6 · Week 26: The impact assessment of LegacyBridge (ISO/IEC 42001, 42005 and 23894, model cards)

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-26/`. Eight activities in four pull requests, each one merged on green checks before the
next one is merged.

- **Topic:** ISO/IEC 42001 (the AI management system), ISO/IEC 23894 (AI risk management), ISO/IEC 42005 (AI system impact assessment), and model
  cards.
- **Practice:** **a complete impact assessment of LegacyBridge.**
- **Criterion 26 (root README):** a complete impact assessment of LegacyBridge: who it affects, the benefits and harms, the foreseeable misuse, the
  measures and the residual risk, each claim with a file that shows it or a stated gap; a model card; a verdict for each of the 38 controls of
  ISO/IEC 42001, Annex A; the governance documents that week 25 left open; and a blank version of the assessment that a client can use.
- **Why it matters for clients:** week 25 answers "which rules reach us?". The next question is "show us that you thought about the harm before you
  switched it on". An impact assessment is that answer, and it is the central piece of the **AI Opportunity & Risk Assessment** offer.

> **Not legal advice, and not a certification.** Nothing here says that LegacyBridge or the lab conforms to an ISO standard. Only an accredited
> body can certify against ISO/IEC 42001, and it certifies an organization, not a system.

## What week 26 receives and leaves

| Week | What it gives or takes |
|---|---|
| 25 gives | The [register](../semana-25/README.md#the-register) of 74 obligations, LegacyBridge's [classification](../semana-25/results/legacybridge_classification.md), and the level of its 12 NIST risks |
| 25 left open | An AI literacy plan, a list of forbidden uses, an AI policy with roles, an impact assessment, a model card, an incident procedure with a way to switch the agent off, and an estimate of energy use |
| 27 takes | The harms about bias, privacy and suppliers, with their measures; the notice that it is AI and the mark on generated text stay there |
| 28 takes | The statement of applicability and the clause index, as study material for the ISO/IEC 42001 Lead Implementer exam |

## Default decisions

- **The ISO texts are sold, so they are cited and never copied.** The repository holds clause numbers and a topic in our own words. What confirms
  each number is recorded: a seller's free preview, or a crosswalk that NIST hosts. No full copy found on the web is used.
  With a purchased copy, activity 6 can be re-read against the full wording.
- **ISO/IEC 42005 gives the shape of the assessment.** It is the standard about impact assessments; 42001 asks for one and 23894 gives the risk
  process. Its table of contents is public, and the assessment follows it.
- **The assessment is data, the page is a view.** One checked file per system, as in week 25. The page is generated from it, and so is the blank
  template for clients.
- **People first, then the company.** A risk to the company and an impact on a person are kept apart. The assessment starts from who is affected.
- **One scale.** Likelihood and impact use the lab's grid ([ADR 0022](../semana-19/arquitectura/adr/0022-red-teaming.md)), the one that week 25 used.
- **A measure counts only with evidence.** A control that was designed and not measured does not lower a rating. A likelihood that nobody knows is
  rated medium, never low.
- **Decisions belong to a person.** The policy, the acceptance of each residual risk and the decision to go ahead or not are written as proposals
  until Manuel signs them.
- **Not harmonised in the EU.** ISO/IEC 42001 gives no presumption of conformity with the EU AI Act. EN 18286:2026 does, for the quality system of
  high-risk providers ([sources.md](results/sources.md)). The pages must not suggest otherwise.
- **No cloud, no paid model run, no new package.** The checks use week 25's locked packages. The one cost is the required `regresion` check,
  [up to 0.07 USD per push](../semana-21/resultados/cierre.md), estimated: about 0.28 USD at most for four pull requests with one push each.

## Pull requests

| PR | Activities | Contents |
|---|---|---|
| 1 | 1 | This plan, the sources, the clause index with its checks, and CI |
| 2 | 2 and 3 | The system described, the model card, and the impacts on people |
| 3 | 4 and 5 | The risks and their treatment, the energy estimate, and the governance documents |
| 4 | 6, 7 and 8 | The 38 controls, the client template, the independent review, the READMEs and criterion 26 |

```
1 sources and clause index ──► 2 system and model card ──► 3 impacts on people ──► 4 risks and treatment ──┐
                                                       └──► 5 governance documents ─────────────────────────┤
                                                                                                            ▼
                                                             6 the 38 controls ──► 7 client template ──► 8 review and close
```

## Activities

### 1. Sources and clause index
- The status of each standard: edition, whether it was amended, and what it does and does not give under the EU AI Act.
- The clause index: every clause and control that the week cites, with its topic and what confirms it.
- A check that refuses an unknown standard, a source that is not the one its basis names, a repeated clause, and text long enough to be a copy.
- **Deliverable:** `results/sources.md`, `toolkit/references.json`, `toolkit/check_references.py`, the tests, and the `eval-semana-26` workflow.

### 2. The system described, and the model card
- What LegacyBridge is, its purpose, intended and unintended uses, data, models, languages and deployment, following ISO/IEC 42005, clauses 6.2 to
  6.6.
- The model card of the system: models used, measured results by language and cloud, known errors, and limits. It says that it is a card of a
  system built on other companies' models, not of a model.
- **Deliverable:** the first part of `assessments/legacybridge.json` with its schema and check, and `results/model_card.md`.

### 3. The impacts on people
- Who is affected: users, approvers, suppliers named in the data, employees whose work changes, and the client's customers.
- For each one, the benefits and the harms, the failures and the foreseeable misuse, with likelihood and impact (clauses 6.7 and 6.8).
- **Deliverable:** the impacts in the assessment, and `results/impact_assessment.md`, generated.

### 4. Risks and treatment
- For each harm of activity 3, already rated with the measures that have evidence: its treatment (reduce, avoid, share or accept), its owner, and
  what would be left once the treatment has evidence (ISO/IEC 23894, clause 6; ISO/IEC 42005, clause 6.9).
- An estimate of energy use per question, as a range with its assumptions, from the tokens measured in week 20.
- **Deliverable:** the treatment in the assessment, `results/energy.md`, and a decision for Manuel to sign.

### 5. The governance documents
- An AI policy with roles on one page; the list of forbidden uses that a client accepts; an AI literacy plan for users, approvers and operators; and
  an incident procedure with one documented way to switch the agent off, checked against the deployed code.
- **Deliverable:** `governance/`, four short documents.

### 6. The 38 controls of ISO/IEC 42001, Annex A
- For each control: applies or not and why, what covers it, and what is missing, with links to the entries of week 25's register.
- What the management system clauses (4 to 10) would still ask of an organization, in one table.
- **Deliverable:** `assessments/controls.json` and `results/statement_of_applicability.md`, generated.

### 7. The client template
- The blank impact assessment, generated from the same schema, with a line of help per field.
- Tested on one invented client, clearly fictional.
- **Deliverable:** `template/`, a piece of the AI Readiness & Risk Assessment Toolkit.

### 8. Review and close
- An independent review of every claim against its evidence, and of every clause against its source.
- Week 25's file corrected with what activity 3 found: the likelihood of the environmental risk, the English questions answered in Spanish, and the test
  view with an invented customer. Also updated where a gap closed.
- The READMEs, criterion 26, and the hand-off to weeks 27 and 28.
- **Deliverable:** `results/review.md`, `README.md`, the root README and `docs/exit-criteria.md`.

## Risks of the week

| Risk | Answer |
|---|---|
| Copying a licensed text | Numbers and topics in our own words, a length limit in the check, and no unofficial copies |
| A document that sounds like a certificate | The line above on every page, and "gap" wherever there is no evidence |
| Judging our own system too kindly | Measures without evidence do not count, and an independent review |
| Governance on paper | Each procedure names the file, command or person that carries it out |

## Log

- 2026-12-28: plan created. Manuel asked to build the week and work activity by activity. The topic and the practice come from the program plan, week
  26. The design calls above are Claude's, open to correction.
- 2026-12-28: ISO/IEC 42005:2025 was added to the plan's two ISO standards, because it is the one about impact assessments.
- 2026-12-28: activity 1. EN 18286:2026, cited in the Official Journal on 14 October 2026, is the EU's harmonised standard for quality systems, and
  ISO/IEC 42001 is not one. The numbers of the 38 controls come from a crosswalk that cites the final draft, and two secondary lists confirm them.
- 2026-12-28: activities 2 and 3. The harms are rated as the system is today, and activity 4 adds the treatment. LegacyBridge has 18 harms: 4 high, 11
  medium and 3 low. An independent review of the assessment and the model card found 25 inaccuracies, all fixed.
- 2026-12-28: that review found two defects of the AWS deployment that its pass rates hide. On AWS, no route shows an order to the person who approves
  it. And 3 of 10 English tasks in week 20, and 4 of 10 in week 21, were answered in Spanish without counting as a failure.
- 2026-12-28: activities 4 and 5. The proposed decision is not to go ahead with a real client yet. If every treatment worked, 1 harm would stay high, 4
  medium and 13 low. The energy per question is between about 1 and 40 watt-hours, because no figure for this model is published.
- 2026-12-28: the switch sets the limit of four AWS functions to 0. It comes from the deployed code and AWS's documentation, and it never ran.
- 2026-12-28: a second independent review, of the treatments and the governance documents, found 20 problems, all fixed. The first version of the switch
  left the answers already given open to read, and the proposed decision contradicted its own dates.
- 2026-12-28: activity 6. The 38 controls apply and none is fully covered: 37 are partial and 1 is a gap. Of the 27 clauses, 22 are partial and 5 are gaps. The
  full text of the standard was not bought, so the verdicts rest on the topics.
- 2026-12-28: activity 7. The blank form and its guide are made from the schema of the assessment. The example is an invented garden shop.
- 2026-12-28: activity 8. Three independent reviews found 55 problems. Two changed the assessment: a list of products left one out in two of five AWS runs, so
  that harm went from low to medium (now 4 high, 12 medium and 2 low), and a wrong figure was cited in the wrong run ([review.md](results/review.md)).
- 2026-12-28: week 25's file corrected. Two risks went from low to medium, and two gaps became partial.
- 2026-12-28: criterion 26 is met, with notes. The decision waits for Manuel's signature.
- 2026-12-28: after the close, Manuel asked to fix the three defects first. They are fixed in the code of week 19 and tested offline
  ([defects.md](results/defects.md)). No rating changed, because no run on AWS has shown it.
- 2026-12-28: the scripts and the steps of that run are ready ([live_run.md](results/live_run.md)). About 0.92 USD is expected. It waits for Manuel's approval.
- 2026-12-29 and 2026-12-30: Manuel ran the live run on AWS. The three defects are closed: the approver read the order before approving it, all 10 English tasks were in English with the pass rate unchanged, and the reorder question gave the three right products in 6 of 6 answers ([live_aws.md](results/live_aws.md)). The model cost 0.730481 USD. The teardown left nothing. The rating review lowered four harms: the approver's from high to medium and three from medium to low. The counts are now 3 high, 10 medium and 5 low; the target stays 1 high, 4 medium and 13 low.
