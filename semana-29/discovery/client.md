# The client and its problem

> **The client is simulated.** Example Beverage Supply does not exist. Nobody was interviewed, and the answers below were written by Claude. **Not legal advice.**

## The problem in one sentence

Every week, about 180 items sell much more than usual or stop selling, and the buyers of a distributor have to find them by hand in a system that only one person understands.

## What is measured and what is invented

| Statement | Kind |
|---|---|
| 146 customers, 3,731 items, 168 suppliers and 36.4 million USD of sales in 2025 | **Measured** in the [public data](data.md) of another organization |
| 179.7 exceptions a week: 112.5 sharp rises and 67.2 stops | **Measured**, with the definitions of the [baseline](../results/roi.md) |
| The company, its people, its system and its process | **Invented** |
| How long a buyer takes, and how many exceptions are missed | **Unknown.** The ROI uses an assumption |

## Profile (invented)

| Fact | Value |
|---|---|
| Business | Distributor of packaged beverages in the United States, with one warehouse |
| Purchasing team | 3 buyers and a manager |
| System | An inventory database from the 1990s, on PostgreSQL after one migration, with short names such as `artmst` and `vtadia`. They are the names of LegacyBridge |
| Documentation | None. One analyst knows what each column means |
| AI today | No approved tool |

It is not the company of [week 28](../../semana-28/company/README.md), which sells industrial goods and has 120 people.

## The people (invented)

| Role | What they want | What worries them |
|---|---|---|
| Purchasing manager, the sponsor | Fewer surprises on Mondays | Paying for one more report that nobody opens |
| Buyer | To know which items to look at first | An answer that sounds sure and is wrong |
| Analyst who knows the system | Fewer requests for reports | To become unnecessary |
| Database administrator | No risk for the production database | Access that somebody forgets to close |
| Head of finance | A cost that does not grow by surprise | Paying for hours "saved" that nobody can see |

## The process today (invented)

1. On Monday, the analyst exports the sales of the last week to a spreadsheet.
2. Each buyer sorts it and looks for odd numbers, one supplier at a time.
3. For an odd item, the buyer asks the analyst for its history, its stock and its open orders.
4. The buyer decides, and types the order in the old system.

**Where the pilot would help:** steps 2 and 3. **What it does not touch:** step 4. A person decides and a person types the order.

## Would a simpler thing do it?

Partly, and the client should hear it. **The list of exceptions does not need AI:** the baseline finds them with a few lines of arithmetic. A scheduled report would solve step 2.

AI can earn its place in step 3: questions in plain language about an item, over a schema that only one person can read. The pilot has to compare itself with the report alone, and not
with today's process. If the report gives most of the value, the honest advice is to build the report.

## What to ask a real client first

The [interview guide](interview_guide.md) has the questions. These three change the result the most:

1. How long does one exception take? (question 5)
2. How many does a buyer really look at? (question 4)
3. What happened the last time that one was missed? (question 2)
