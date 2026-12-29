# AI literacy plan for LegacyBridge

**Status: draft, not signed.** **Owner:** the system owner. Nobody gets an account before their part.

> Not legal advice. Article 4 of the EU AI Act asks providers and companies that use AI to take measures to support the AI literacy of their people. It does not set a level or a
> course ([register](../../semana-25/results/eu_ai_act.md)).

## Who learns what

| Who | Time | What they must be able to do at the end |
|---|---|---|
| Users | 45 minutes | Say what the system can and cannot answer, notice a doubtful figure, check it, and report it |
| Approvers | 45 minutes more | Review an order from its data and not from the text of the draft, and reject one that they cannot check |
| Operators | 2 hours | Read the alarms, switch the system off and on, and write down an incident |
| System owner and privacy lead | 1 hour | Explain the forbidden uses, the harms and the decision that they sign |

## Users: the five things to remember

1. **It is AI, and it can be wrong with no warning.** In the lab, one test question got a wrong figure that looked right, in three different weeks. Another got
   a list of products to reorder with one missing.
2. **Check before you act.** Compare the figure or the list with today's report when money or a customer depends on it.
3. **It may give up.** It failed to answer 3 or 4 of the 20 test questions. Ask in another way, or ask a colleague.
4. **It may answer in Spanish** when you ask in English. A fix is in the code and was not tried on AWS yet: if it happens, report it.
5. **Do not ask about people.** The [forbidden uses](forbidden_uses.md) say why.

## Approvers: before each order

- **Can you see it?** Product, quantity, amount and reason. If not, do not approve.
- **Does the quantity make sense** against the stock and the sales of the last months?
- **Does the reason come from a note?** Anybody who can write a note can write a false one.
- **You can always reject it.** A short reason is enough.

## The exercise

Each person gets five answers prepared for the course: three right and two wrong. They have to find the wrong ones with the usual report. Whoever misses
both repeats the exercise with help.

## How we know that it works

| What | When | Who looks at it |
|---|---|---|
| Who did their part, and when | Before each account | System owner |
| The result of the exercise | Each session | System owner |
| Five answers per team checked by hand | Every month | Operator |
| A shorter session, with the errors found in the year | Every year, and after a change of model | System owner |

**This plan was never tried with real people.** The times are a proposal.
