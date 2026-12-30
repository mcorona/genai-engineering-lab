# The three defects that the assessment found

Found on 2026-12-28 by reading week 19 to 21's runs again, and fixed in the code the same day.

> **Fixed and verified live on AWS on 2026-12-30.** The [live run](live_aws.md) closed all three. The tests with a simulated model and a simulated AWS remain in the repository. The run was measured on one day with synthetic data; the ratings it supports are in the [assessment](impact_assessment.md).

| Defect | Where it was seen | Cause | Fix |
|---|---|---|---|
| **The approver could not see the order** | In every AWS run | The API had a route to decide and none to read. The record that waits for approval kept the order's number, and not the product, the quantity or the reason | A route that shows the order, `GET /aprobaciones/{id}`. An order that nobody could see no longer waits for approval |
| **English questions answered in Spanish** | 3 of 10 English tasks in week 20, and 4 of 10 in week 21 | The code took every question as Spanish. The rules and the tools' messages are in Spanish, and nothing checked the answer | The language comes from the question. An answer in the other language goes back to the model once, and only its text can change |
| **A list that left out a critical product** | 2 of 5 runs, both in week 20 | Two orders that contradict each other. The business rule says "total stock" and the prompt says to apply a rule exactly as written. The question was about "at least one warehouse" | The rule now says when it applies: if the question speaks of each warehouse, they are not added up |

## Result on AWS

The run of 2026-12-30 closed the three. The approver read the order and then approved it; all 10 English tasks were answered in English with the pass rate unchanged; and the reorder question gave the three right products 6 times out of 6. The evidence, the costs and the limits are in [the live results](live_aws.md).

## Why the tests did not see them

- **The approver was a script** that sent "approve". It never needed to read anything. The live check now reads the order first, and does not approve if it is not
  the one that was asked for.
- **The pass rate compares figures,** not the language of the text.
- **The list was a warm-up question,** outside the 20 that count.

Each run now names both cases apart, in `avisos` ("warnings"). The pass rate keeps its definition, so new runs can still be compared with the old ones.

## Who can see an order

Somebody with an approval level who did not ask for it. The answer has the product, the quantity, the amount, the reason, the warehouse, the dates and the level that it
needs. It never has the internal token or the account of who asked.

Orders stored before this change lack those details. The API returns `409 orden_sin_detalle` for a view or an approval. An authorized approver can still reject the order with a reason. Before updating a running stack, pause new requests and let in-flight writes finish. Updating the writer first does not change the data already in a running workflow.

**What is still missing:** the queries behind the proposal, the name of the product next to its code, and a list of pending orders. Today the approver needs the
request's number. The assessment asks for the queries before purchase orders are turned on.

## Language coverage and limitations

The fixed AWS model path asks for English explicitly and can retry once within the time and cost limits. If a correction is incomplete or changes figures or SKU codes, the first answer stays. This check cannot verify the meaning of a translation. Short or mixed questions may not provide enough evidence to choose a language; the default is Spanish.

The optional AWS router uses its own language signal. In the [week 22 comparison](../../semana-22/resultados/corrida_gcp_comparacion.json), nine English tasks returned Spanish text and one hit its limit. The Google Cloud worker now uses the same retry as the fixed AWS route. Model Armor checks the final answer before storage. A live comparison is still pending on both clouds.

## What the live run showed

| Defect | The defect is closed if | Result on 2026-12-30 |
|---|---|---|
| The approver's view | The approval check passes from start to end, with the order read before it is approved | **Closed**: all six steps passed |
| The language | No answer in the other language in the 20 tasks, and the pass rate is not lower than week 20's by the lab's own rule | **Closed**: 0 wrong answers, 16 of 20, no regression |
| The list | The question gives the three products in several runs. One run is not enough: it was already right in 3 of 5 | **Closed**: 6 of 6 gave the three right products |

A correction costs one more call to the model, only when the language is wrong. In this run no correction was needed: the explicit request was enough. The retry is tested offline only. [The live results](live_aws.md) have the figures, and [the plan](live_run.md) has the steps.

The code is in [aprobacion.py](../../semana-19/computo/aprobacion.py), [idioma.py](../../semana-19/agente/idioma.py) and
[catalogo13.py](../../semana-19/herramientas/catalogo13.py).
