# Week 29: discovery for the capstone project

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

The start of phase 7: a project from end to end, from the first conversation to the report on its return. This week finds out what the problem costs and what would count as
success, before anything is built. The plan, with its decisions and log, is [Fas7Sema29.md](Fas7Sema29.md).

> **The client is simulated.** No company asked for this work. The orders are public data of the State of Iowa, which has no part in it. **Not legal or financial advice.**

## The result

- **The problem has a size.** In one year of real orders, with 3,731 items and 146 customers, **179.7 items a week** need a look: 112.5 rise sharply and 67.2 stop selling.
- **Hours alone may not pay for the pilot in its first year.** The central case ends at −8,520 USD in the first year and recovers the cost in 23 months. The low case never does, and the
  high case does in 3 months. The difference is one number that nobody has measured: the minutes that a buyer spends on each item ([baseline and ROI](results/roi.md)).
- **Part of the problem does not need AI.** Simple arithmetic finds those items. The pilot has to be better than a report, and not only better than today ([client](discovery/client.md)).
- **The success criteria and the stop rule are written** before the pilot exists ([scope](pilot/scope.md)).
- **The data has holes, and they stay visible.** Almost half of the sampled rows have no cost ([data](discovery/data.md)).

## What is here

| Document | What it answers |
|---|---|
| [Data](discovery/data.md) | Where the orders come from, their license, what is wrong with them, and how to download them again |
| [Interview guide](discovery/interview_guide.md) | What to ask a possible client in the first call, and when not to start |
| [Client and problem](discovery/client.md) | Who the simulated client is, what is measured and what is invented |
| [Baseline and ROI](results/roi.md) | The size of the problem, and three cases with every assumption marked |
| [Scope of the pilot](pilot/scope.md) | What it does, how it succeeds and when it stops |
| [Statement of work](pilot/statement_of_work.md) | A model of the agreement, for a lawyer to review |
| [Review](results/review.md) | What an independent review corrected, and what is left |

## Run it

Free and offline:

```bash
uv sync --locked --only-group semana21
uv run --no-sync python semana-29/baseline/roi.py
uv run --no-sync python -m pytest -q semana-29/tests
```

`uv sync --only-group` replaces the packages of the active environment. Set `UV_PROJECT_ENVIRONMENT` to another folder to keep it. To repeat the baseline, download the orders first
([steps](discovery/data.md#do-it-again)).

## Limitations

- Nobody was interviewed. A simulated client cannot disagree, and the guide has not been tried.
- The minutes, the share of time saved, the hours of the pilot and the support are assumptions.
- The ROI compares the pilot with the work by hand, and not with a report. It also leaves out lost sales and excess stock, because the data has no stock on hand.
- The orders are from a state wholesaler of liquor. Its volumes are real, and its margins do not apply to a private distributor.
- The definition of an exception is a choice of this lab. Another limit gives another number.

## Hand-off to week 30

1. **The assessment of the opportunity:** the report without AI against the pilot, for step 3 of the [process](discovery/client.md#the-process-today-invented).
2. **The assessment of the risk,** with the blank forms of [week 26](../semana-26/template/README.md) and [week 27](../semana-27/checklist/blank.md).
3. **The data that the pilot lacks:** stock on hand and delivery times have to be synthetic, and marked.
4. **From Manuel:** one real call with the guide would be worth more than any of the assumptions here.
