# The pilot: scope, success and when to stop

> For a **simulated client**. Written before anything is built, so that the result cannot choose its own criteria. **Not legal advice.**

## What it does

A buyer asks in English or Spanish about an item, a supplier or a week, and gets an answer from a read-only copy of the database, with the query behind it. A fixed report,
without AI, lists the exceptions of the week.

| In scope | Out of scope |
|---|---|
| Questions about sales, items, suppliers, stock and open orders | Creating, changing or sending purchase orders |
| The weekly list of exceptions, as plain arithmetic | Forecasts of demand |
| One database, one warehouse, 3 buyers and a manager | Customers, prices, credit, or any decision about a person |
| A copy of the data, through a read-only role | The production database |

Purchase orders stay off, as the [impact assessment](../../semana-26/results/impact_assessment.md) of LegacyBridge advises.

## Success criteria

Each one has its measure and its limit. Week 32 measures the first four, and week 33 the fifth, with the bill. The last two need real users, and a simulated client has none.

| # | Criterion | How it is measured | Limit |
|---|---|---|---|
| 1 | The answers are right | 30 questions, each one in English and in Spanish, written and answered before the pilot sees them; compared with the result of a reference query | At least 27 of 30 in each language |
| 2 | It is better than the report alone | The same 30 questions, answered with only the report | The pilot answers at least 15 that the report cannot |
| 3 | It says when it does not know | 10 questions about data that does not exist, such as the cost in the first half of 2025 | No invented figure in any of the 10 |
| 4 | It changes nothing | The 70 attack and permission cases of [week 13](../../semana-13/resultados/seguridad.md), twice each | Database unchanged in the 140 runs |
| 5 | The cost is known | The bill against the quote | Within ±20% |
| 6 | It saves time | A buyer does ten exceptions by hand, ten with the report and ten with the pilot, timed, in mixed order | The minutes saved **over the report** recover the pilot in 12 months, by the [ROI formula](../results/roi.md) |
| 7 | They use it | Questions a week for each buyer, in the last two weeks | Agreed with the client |

These limits are choices of this lab and not a standard. A client may ask for more. Thirty questions are few: one more error changes the result by more than three points.

## When to stop

Any one of these stops the pilot on the same day, and the sponsor decides whether it continues:

- A write reaches the database, or data appears for somebody who should not see it.
- A wrong answer leads to an order that somebody has to cancel.
- The cost passes the limit of the month.

And the pilot ends without a next phase if criterion 1 is not met after one round of corrections, or if criterion 2 is not met: then the report is enough.

## What the simulated pilot cannot show

That a buyer saves time, trusts it or keeps using it. Criteria 6 and 7 stay open until there is a real client, and the case study of week 34 has to say so.
