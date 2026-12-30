# The reviews of week 26

> **The reviewers are AI agents,** not auditors, lawyers or people affected by the system. This is not an internal audit.

On 2026-12-28, five independent reviews read the week's documents against their evidence. No reviewer had written what it checked. The main session checked
the findings that change a conclusion in the raw results and the code before correcting them.

## What was checked

| Review | What it read | Problems found |
|---|---|---|
| 1 | The assessment and the model card, before they were merged | 25 |
| 2 | The treatments and the governance documents, before they were merged | 20 |
| 3 | The 38 controls and the 27 clauses: each verdict against its files, and each number against its public source | 21 |
| 4 | Everything merged before, a second time, and the corrections to week 25's file | 14 |
| 5 | The template, used as a client would, and about 60 attempts to break it | 20 |

All of reviews 1 to 4 is corrected. Review 5 is corrected except for the points under [What was left](#what-was-left).

## What changed a conclusion

- **An error that no document mentioned.** In two of the five AWS runs, both in week 20, a question about critical products below their reorder point left one out with no
  warning. It was a warm-up question, outside the 20 that count, so no pass rate shows it. The harm "a product runs out" was rated as unlikely. It is now medium.
- **A wrong figure cited in the wrong run.** The same task did give a wrong figure in weeks 19, 20 and 21, but not in the week 20 run that the assessment
  cited. In that one, the figures were right and the query that came as evidence did not work. Week 20's own report still calls that answer silently wrong.
- **Week 25 was too kind in two risks.** The environment and bias went from low to medium: every question uses energy, and English questions are sometimes answered
  in Spanish.
- **Approval was counted as a protection.** Week 25 said that a person approves each order, "which limits the damage". On AWS that person cannot see the order.
- **The template could overwrite LegacyBridge's page** with a client's data, if a command left out one option. It cannot any more, and a test checks it.
- **A text could forge a heading** such as "Decision: signed". The check now refuses Markdown in every text, also in week 25's register.

## What was confirmed

- The numbers and topics of the 27 clauses match the seller's preview, and those of the 38 controls match the crosswalk that NIST hosts.
- The English questions answered in Spanish (3 of 10, and 4 of 10), the pass counts and the inputs of the energy estimate, computed again from the raw runs.
- The approval limits, the routes, the limits of the functions and the 24-hour expiry, read in the deployed code.

## What was left

- The checks accept as evidence a file that Git ignores, or a link to another file. The guide asks to commit the evidence.
- Some error messages of the template are technical. The guide explains the three most common ones.
- The check accepts a signature date in the future.

## After the live run

On 2026-12-30, the live run on AWS closed the three defects ([results](live_aws.md)). The main session reviewed the four harms the run measured and lowered
their ratings using the saved evidence. No independent reviewer read that rating change. The rest of the assessment stayed as it was.

## What could not be verified

- Whether a verdict fits the full wording of ISO/IEC 42001. It was not bought.
- Whether an amendment to the three ISO standards exists. ISO's catalog blocks automated reading.
- The switch that turns the agent off, which was never run on the real system.
- The corrections of reviews 3 to 5, which no reviewer has read again. The tests and the checks did run after them.
