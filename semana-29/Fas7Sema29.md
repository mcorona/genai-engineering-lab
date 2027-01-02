# Phase 7 · Week 29: Discovery for the capstone project

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-29/`. Each pull request closes with green checks and a merge. This week's files and names are in English,
as in weeks 25 to 28.

- **Topic:** the start of the capstone: a project from end to end, from the first conversation with a client to the report on its return (ROI).
- **Practice:** the discovery. Who the client is, what the problem costs today, which data exists, and what would count as success.
- **Criterion 29 (proposed by Claude):** the client is simulated, and every page says so; the data is public, with its license, its source and the date it was read; the baseline
  comes from that data with a program that anyone can run again; every figure of the ROI is measured, comes from an official source, or is marked as an assumption; and the
  pilot has a scope, success criteria and a stop rule written before it is built.

> **The client is simulated.** No company asked for this work, and nothing here is a result for a real client. **Not legal advice.**

## Phase 7

The program numbers this phase as weeks 31 to 36. The lab numbers it 29 to 34, without the gap. The steps are the ones of the program.

| Week | Step | What it leaves |
|---|---|---|
| 29 | Discovery | Client profile, data, baseline, ROI formula, scope of the pilot |
| 30 | Assessment | The opportunity and the risk, with the tools of weeks 16 and 25 to 28 |
| 31 | Pilot | LegacyBridge on the client's data |
| 32 | Evals | The success criteria of week 29, measured |
| 33 | Deployment | The pilot in the cloud, with its cost and its teardown |
| 34 | Governance and ROI | The governance document, the ROI report and the case study |

Weeks 30 to 34 are an outline. Each one gets its own plan, estimate and permission. A real client can replace the simulated one in any week.

## Default decisions

- **Simulated client, public data.** Manuel approved it on 2027-01-01. The client is not the organization that published the data.
- **The first choice of data is the Iowa liquor sales,** published by the state under CC BY: orders that stores place with a wholesaler. Activity 1 confirms its columns
  and its license before anything depends on it. The second choice is [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (CC BY 4.0), a UK retailer with many wholesale customers.
- **What the data lacks is stated.** Sales records do not show stock on hand or the time a buyer spends. Nobody fills those holes with an invented "measurement".
- **The raw data stays outside git.** The repository keeps the program, the address, the checksum and the totals.
- **The baseline is not a saving.** This week measures the size of the problem. Only weeks 32 and 34 can say what the pilot changed.
- **$0 by default.** No model and no deployment. Each PR runs the paid `regresion` check.

## Activities

"My time" is Claude's working time. It leaves out the checks on GitHub and Manuel's review.

| # | Activity | Tasks | Who |
|---|---|---|---|
| 0 | Preparation | This plan; `semana-29/**` in the required check; the `eval-semana-29` workflow; the row in the README | Claude |
| 1 | The data | Confirm license, columns and size; choose the sample; a program that downloads it, checks it and prints its totals | Claude |
| 2 | The interview guide | Questions for a first call, in the order to ask them, and the signs that a project should not start | Claude |
| 3 | The client and the problem | Profile, people, today's process, and what comes from the data and what is invented | Claude |
| 4 | The baseline and the ROI | The size of the problem, from the data; a calculator with low, central and high cases; each input with its type | Claude |
| 5 | The pilot | Scope, success criteria, stop rule, and a model statement of work | Claude |
| 6 | The review and the close | A separate agent checks figures and claims; README, criterion 29 and the hand-off to week 30 | Claude |
| 7 | Real conversations | Calls with possible clients, the Claude Partner Network, and export invoicing with an accountant | Manuel |

**Total: about 15 to 20 minutes of Claude's time.** Activity 7 is Manuel's, and the others do not wait for it.

Activity 1 goes first. Activity 2 can run beside it; 3 and 4 need the data; 5 needs 3 and 4; and 6 closes.

## Cost

Three to five PRs, about 0.10 to 0.20 USD in `regresion` checks. Manuel's limit for the week is 0.50 USD.

## Risks

- **A simulated client agrees with everything.** It cannot say no, change its mind or hide a problem. The interview guide has to be tried with real people.
- **The ROI can look exact.** The time that a task takes is an assumption until somebody measures it, so the result is a range and not one number.
- **The data describes another business.** A state wholesaler does not buy or sell as a private distributor does. Activity 3 says what carries over and what does not.

## Log

- 2027-01-01: Manuel authorized the week with a simulated client and public data, its PRs and their merges when green, up to 0.50 USD. Claude wrote this plan from the
  program, which gives the steps of the phase and no practice or criterion for each week.
- 2027-01-01: activity 1 confirmed the columns and the license of the Iowa orders, and chose the year 2025 and one county ([data](discovery/data.md)).
- 2027-01-01: activities 2 to 5 wrote the interview guide, the client, the baseline with its ROI, and the pilot with a model statement of work.
- 2027-01-01: activity 6, the [review](results/review.md), changed the baseline from 222.3 to 179.7 exceptions a week and gave each success criterion its number. Criterion 29 is met,
  with notes. Activity 7 is open and is Manuel's.
