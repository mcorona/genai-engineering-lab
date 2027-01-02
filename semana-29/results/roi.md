# Baseline and ROI, before the pilot

> Written by `baseline/roi.py`; do not edit it by hand. **The client is simulated,** and the orders are public data of another organization.
> The baseline is measured. **The ROI is a calculation with assumptions, not a result,** and it is not financial advice.

## The size of the problem

One year of orders, 2025, from the stores of one county ([the data](../discovery/data.md)):

| Measure | Value |
|---|---|
| Order lines in the year | 211,317 |
| Customers (stores) | 146 |
| Items | 3,731 |
| Items that make 80% of the sales | 551 |
| Suppliers | 168 |
| Sales, USD | 36,387,789 |
| Items ordered in an average week | 1,340.3 |
| Sharp rises a week | 112.5 |
| Stops a week | 67.2 |
| **Exceptions a week** | **179.7** |

- **A sharp rise:** an item sells in one week at least three times the average of its eight weeks before, and at least one case more.
- **A stop:** an item that sold at least one case a week, on average, sells nothing. It counts once, in its first week, however long it lasts.
- An exception is an item that deserves a look. It is not an error, and the data does not say whether a buyer saw it.
- The first eight weeks are only used for the average, so 44 weeks are compared. Three times and eight weeks are choices of this lab.

## What goes into the ROI

| Input | Value (low / central / high) | Kind | Source |
|---|---|---|---|
| Items a week whose demand rises sharply or stops | 179.7 | **measured** | [baseline.json](baseline.json) |
| Minutes that a buyer spends on one of them today | 3 / 5 / 10 | **assumption** | Nobody measured it. Question 5 of the [interview guide](../discovery/interview_guide.md) asks for it. It also assumes that buyers look at every one |
| Share of that time that the pilot saves | 0.2 / 0.4 / 0.6 | **assumption** | Nobody measured it. The pilot has to |
| Median yearly wage of a buyer in wholesale trade, USD | 71,640 | **official** | [BLS, May 2025](https://www.bls.gov/ooh/business-and-financial/purchasing-managers-buyers-and-purchasing-agents.htm), read on 2027-01-01 |
| Wages as a share of what an employee costs | 0.7 | **official** | [BLS, private industry, September 2026](https://www.bls.gov/news.release/ecec.htm), read on 2027-01-01 |
| Hours to build the pilot, paid once | 120 / 100 / 80 | **assumption** | The range in Manuel's study program, which is not in this repository. No pilot has been sold yet |
| Price of an hour, USD | 200 / 175 / 150 | **assumption** | The [published range](../../README.md#work-with-me) and its middle |
| Hours of support a month | 4 / 2 / 1 | **assumption** | Nobody measured it |
| Cloud and model a month, USD, for up to 100 questions a day | 178.85 | **lab quote** | [Week 22](../../semana-22/resultados/cotizacion_multinube.md), AWS, production, always on. It is a partial total |

## Three cases

The low case takes the worst value of every assumption, and the high case takes the best. The cloud cost is the
same in the three. The first year counts twelve months of use, and leaves out the months of building and learning. None of them is a forecast.

| Result | Low | Central | High |
|---|---|---|---|
| Hours a year on these items today | 467 | 779 | 1,557 |
| Hours saved a year | 93 | 311 | 934 |
| Value of those hours, USD | 4,598 | 15,326 | 45,978 |
| Cloud and support a year, USD | 11,746 | 6,346 | 3,946 |
| Pilot, once, USD | 24,000 | 17,500 | 12,000 |
| **First year, USD** | −31,148 | −8,520 | 30,031 |
| Each later year, USD | −7,148 | 8,980 | 42,031 |
| Months to recover the pilot | never | 23 | 3 |

**In the central case, one exception has to take at least 7.8 minutes today for the first year to end at zero.** It is the first number to measure.

## What this does not count

- **What a report without AI would save.** These cases compare the pilot with the work by hand. A report could give part of the same saving for less, so the part that belongs to AI is
  smaller than the table says. Criterion 6 of the [scope](../pilot/scope.md) measures both.
- **Lost sales and excess stock.** They could be worth more than the hours, and the data has no stock on hand, so they have no figure here. They are not zero.
- **The client's own time:** the sponsor, the database administrator, the training and the review of answers.
- **Errors of the system.** A wrong answer that a buyer believes has a cost.
- **Saved hours are not saved money** unless the buyer uses them for something that the company needs.

## The formula

```
hours today = exceptions a week x 52 x minutes / 60
value       = hours today x share saved x (yearly wage / 2,080 / wage share)
first year  = value - 12 x (cloud + support hours x rate) - pilot hours x rate
```
