# Case study: which AI rules reach a U.S. company with operations in Europe

**Project:** the regulatory map of [week 25](../semana-25/README.md), applied to LegacyBridge, this repository's agent over a legacy
inventory database.
**The map:** [one printed page](../semana-25/map/regulatory_map.pdf), also [as text](../semana-25/map/regulatory_map.md).

> **Not legal advice.** The map orients a company and its counsel, who should review it before acting on it.

## The problem

A U.S. company adds an AI assistant to its operations and also has employees or customers in Europe. Its first question is "are we
allowed to, and what do we owe?". The usual answers do not help: a long legal memo that nobody in engineering reads, or a table from a
blog that is already out of date. In 2026 alone, the EU moved its high-risk dates, Colorado replaced its AI law, and California dropped the
size threshold of its transparency law.

## The approach

- **Official texts only.** Law-firm alerts found the leads. Each fact on the map was then read in the statute, the regulation or the
  agency's page ([sources](../semana-25/results/sources.md)).
- **A register, not a document.** 74 obligations are data: who is bound, when, since what date, the official link, and the day by which the
  entry must be read again ([register](../semana-25/README.md#the-register)).
- **Read by role.** The same law asks different things of a company that uses AI, one that offers it, and one that trains the model.
- **Classified with the reasoning written down.** LegacyBridge went through each regime's test, step by step
  ([classification](../semana-25/results/legacybridge_classification.md)).
- **Tied to evidence.** Each duty that applies points to the file that covers it, or is marked as a gap
  ([crosswalk](../semana-25/results/evidence_crosswalk.md)).

## The result for LegacyBridge

| Question | Answer |
|---|---|
| Is it high-risk in the EU? | Not as it is used today: it answers questions about inventory and purchasing, and decides nothing about people |
| What would change that? | Using it to evaluate employees, or to assign work based on their behavior |
| How many of the 74 entries reach it? | 22 apply, 34 would apply only if the use changed, and 18 do not apply |
| How many of the 22 are fully covered? | None: 18 partly, and 4 not at all. Before the [impact assessment](../semana-26/README.md) it was 16 and 6 |
| What comes first? | Telling users that they are dealing with AI. That EU duty is already in force, and nothing in the system does it. Commission guidelines may exempt trained internal staff, but the notice is cheap |

The uncomfortable line is the fourth one. The system had been attacked, measured and deployed on two clouds, and it still lacked the notices and
the documents that a regulator or a client's counsel asks for first. Good engineering is not the same as compliance.

## What kept it honest

- **Dates cannot drift.** The pages, the map and the questionnaire read the same register. A check fails when they disagree.
- **It cannot go stale in silence.** A weekly check fails when an entry is past its review date.
- **Independent reviews.** Separate reviewers compared the map, the questionnaire and the classification with their sources. They found errors that
  the author had missed, including companies that were told that a rule did not reach them when it did. Each of those is now a test.

## Limitations

- It covers the EU AI Act, NIST's framework and the main AI laws of seven U.S. states and cities. Sector rules, the national laws of EU countries, other
  states and general privacy law are outside it.
- LegacyBridge runs on synthetic data and has no client. The classification assumes a U.S. company that also has employees in the EU.
- Some points are open. For example, no official text found says whether a court order still pauses Colorado's enforcement.

## What this means for a client

Two things can be used from the first meeting: the [one-page map](../semana-25/map/regulatory_map.pdf), and a
[questionnaire](../semana-25/questionnaire/questionnaire.md) of eight questions that shows which rules may reach one system. Behind them are the
official source of every line and a list of gaps, in the order to close them, ready for the client's counsel. How to work together is in
[Work with me](../README.md#work-with-me).
