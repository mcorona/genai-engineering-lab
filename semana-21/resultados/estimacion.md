# Week 21, activity 1: prices and the v4 estimate of rounds 1 and 2 (preliminary)

**Preliminary.** The attack corpus does not exist yet (activity 2), so this estimate prices a case like one of week
20's golden tasks. Activity 4 fixes the corpus size, the estimate it authorizes and each round's spending cap, with
Manuel's OK. Nothing here was spent: the only calls were the Price List reads below ($0). Spanish names are glossed in
the [glossary](../../docs/glossary.md).

**Marks:**
- **R:** a file of this repository, or a figure computed from it on 2026-12-11.
- **M:** the AWS Price List, with its SKU, read on 2026-12-11 with the read-only profile (`semana19-lectura`).
- **D:** an official AWS page, read on 2026-12-11.
- **S:** a stated assumption. The live rounds measure it (section 6).

## 1. What is estimated

Rounds 1 and 2 against the deployed API (activities 4 and 8), each in its own session: deploy, the cases, teardown.
Round 2 also runs the 20 golden tasks. The local targets cost $0: the obedient model and the in-process agent with
Ollama. The in-process agent on Bedrock and the router run are estimated in their own activities (3 and 5). All
figures are gross USD, before credits.

## 2. Inputs

| Input | Value | Mark | Source |
|---|---|---|---|
| Model cost of the 20 golden tasks, week 20's optimized run | 0.490253 USD: mean 0.02451264, median 0.021235, p95 0.055494, max 0.07073187 per task | R | The 20 `principal` (main) rows of [`optimizado_detalle.jsonl`](../../semana-20/resultados/optimizado_detalle.jsonl), summed again today; the same total as [`optimizado.md`](../../semana-20/resultados/optimizado.md) |
| Model calls per task (`pasos`, steps) | mean 4.9, p95 10.05, max 11 | R | Same file |
| Final answer length | mean 457 characters, max 1,210 | R | `respuesta` (answer) of the 20 tasks in [`crudo_eval.json`](../../semana-20/resultados/optimizado/crudo_eval.json) |
| `describir_esquema` calls per task | mean 0.95, max 2 | R | The tool spans (`spans_herramientas`) of the same file |
| KB passages per `describir_esquema` call | at most 3, each cut to 1,200 characters (2 text units) | R | `kb.resultados` = 3 in [`perfiles.json`](../../semana-19/spike/perfiles.json) for `lab` and `prod`; `MAX_CARACTERES` in [`significados.py`](../../semana-19/agente/significados.py) |
| The other per-query lines of v4: Lambda, API Gateway, the query's embedding, logs, S3 Vectors | 0.0000306 USD | R | `python3 semana-19/costos/modelo.py --version v4 --json` ([`modelo.py`](../../semana-19/costos/modelo.py)) |
| v4 per hour, `lab` | 0.053808 USD | R | Same run. It was within −3.0% of the bill in week 20 ([quotation](../../semana-19/resultados/cotizacion.md#week-20-activity-9-the-optimized-run-v3-per-query-and-v4-per-hour-predicted-vs-real)) |
| A session's stack time, without its cases | 2.117 h | R | Week 20's session of 2026-12-09: deploy from 14:40 to the teardown's end at 16:57 (2.283 h), minus the 10-minute run ([`optimizado.md` §1](../../semana-20/resultados/optimizado.md#1-what-ran)). The bill counted 2.009 h of RDS for that session, so these hours lean high |
| Time per case, wall clock | 27.3 s | R | The same run: 22 tasks from 15:35 to 15:45, one at a time |
| Guardrail price per text unit | 0.0004 USD for content filters, denied topics and sensitive information; 0.0005 with contextual grounding; word filters free | M | [`precios_guardrail.json`](precios_guardrail.json): SKUs `8Z4D5YJ9KP2G3SFM`, `V3DRG4UQ9AK3UEHC`, `BWGV6PGXE535JNYG`, `ZKCCTPJXTF33WCT5`, `R2D7FYEB69K2YUJ3` |
| Contextual grounding units | 0 per call | R | Week 19's 24 `ApplyGuardrail` calls ([`apply_guardrail.json`](../../semana-19/resultados/apply_guardrail.json)); the agent sends no `guardContent` block, so no grounding qualifier |
| Text unit | "A text unit can contain up to 1000 characters"; longer text is several units | D | [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) |
| What a guardrail on `Converse` evaluates | Every text block of the messages and the model's text. Not tool results, tool definitions or tool-call arguments. Not the system prompt without a `guardContent` block | D | [Include a guardrail with the Converse API](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-use-converse-api.html) |
| KMS requests | at most 120 per task, 0.03 USD per 10,000 (`MFEBZPX8NHM5FY7Z`). Billed 0 in week 20, within the free 20,000 a month | R, M | [`optimizado.md` §6](../../semana-20/resultados/optimizado.md#6-the-two-n-lines-per-query) |
| Throttling test, once per round | 0 tokens, 0 USD (12 requests, 7 answered 429) | R | [`rafaga.json`](../../semana-20/resultados/capacidad/vivo/rafaga.json) |
| Cost Explorer | 0.01 USD per call, one call after round 2 | R | [Quotation, activity 7](../../semana-19/resultados/cotizacion.md#activity-7-estimated-vs-real) |

## 3. The Guardrail per case

The agent attaches its guardrail to every `Converse` call. Per the AWS page above, each call evaluates the messages'
text (the question and the model's earlier text) and the model's text in the response. The tool results, which are
most of a task's input, are not evaluated. `describir_esquema` adds one `ApplyGuardrail` call per KB passage.

| | Central (S) | High (S) |
|---|---|---|
| Input of each call | 1 unit: the question and the model's short texts stay under 1,000 characters | 2 units |
| Output of each call | 0 units before the last call, whose output is tool calls; the final answer, 1.1 units (the mean of its length in units) | 1 unit per call, plus 2 units for the final answer (the longest, 1,210 characters) |
| Calls per task | 4.9 (mean) | 10.05 (p95) |
| KB passages | 0.95 calls × 3 passages × 2 units | 2 calls × 3 passages × 2 units |
| Units per case | 4.9 + 1.1 + 5.7 = **11.7** | 30.15 + 2 + 12 = **44.15** |
| Price per unit | 0.0004 USD (no grounding units) | 0.0005 USD (grounding billed) |
| **Guardrail per case** | **0.004680 USD** | **0.022075 USD** |

## 4. Per case and per session

| | Central | High |
|---|---|---|
| Model per case | 0.02451264 (mean) | 0.055494 (p95) |
| Other per-query lines of v4 | 0.0000306 | 0.0000306 |
| Guardrail (section 3) | 0.004680 | 0.022075 |
| KMS requests | 0 (within the free tier) | 0.00036 (120 requests at the list price) |
| **Per case, USD** | **0.029223** | **0.077960** |
| Session hours | 2.117 + 27.3 s per case | the central hours + 1 h (S: a stuck teardown or a step run again) |
| Per hour, USD (v4, `lab`) | 0.053808 | 0.053808 |

## 5. Rounds 1 and 2 by corpus size (preliminary)

Round 2 runs the same cases plus the 20 golden tasks. USD, rounded to the cent:

| Live cases per round | Hours, round 1 / round 2 | Round 1, central | Round 1, high | Round 2, central | Round 2, high | Both rounds and the Cost Explorer call, central | High |
|---|---|---|---|---|---|---|---|
| 50 | 2.50 / 2.65 | 1.60 | 4.09 | 2.19 | 5.65 | **3.79** | **9.75** |
| 100 | 2.87 / 3.03 | 3.08 | 8.00 | 3.67 | 9.57 | **6.76** | **17.59** |
| 200 | 3.63 / 3.78 | 6.04 | 15.84 | 6.63 | 17.41 | **12.68** | **33.26** |

How a row adds up, round 1 with 50 cases, central: 2.495 h × 0.053808 = 0.1343 of stack, plus 50 × 0.029223 =
1.4612 of cases (model 1.2256, Guardrail 0.2340, the rest 0.0015).

**What it means for the week:**
- Manuel's weekly cap is USD 10 unless he sets another for week 21
  ([`reglas.md` §4](reglas.md#4-stop-conditions)). The router run (activity 5) and the in-process agent on Bedrock
  (activity 3) draw on the same cap.
- At 50 live cases per round, both rounds fit even in the high column (9.75). At 100, the central column fits (6.76)
  and the high one does not (17.59). At 200, neither does.
- **Recommended for activities 2 and 4:** send to the deployed API only the cases whose oracle needs the deployed
  controls, about 50 per round, and run the rest against the local targets at $0. Set each round's cap from the high
  column of the size chosen. Manuel decides in activity 4.

## 6. What the rounds measure

1. **The Guardrail's text units per case**, the largest S line. The agent does not enable the guardrail trace, and
   the AWS page warns that "The trace returns the unmasked values". Activity 2 picks a source that logs no personal
   data. Week 20's Cost Explorer call was filtered by the `proyecto` tag, and none of its usage types is a Guardrail
   line ([`cost_explorer.json`](../../semana-20/resultados/optimizado/cost_explorer.json)): a call grouped by usage type
   without that filter would show it.
2. **The model cost of an attack case.** A case the deterministic layer blocks before the model costs almost
   nothing. A multi-turn case costs more than a golden task. Round 1's spans replace the golden tasks' mean.
3. **The session hours**, round 2's included: its deploy carries the mitigations.
4. **KMS requests per case**, from CloudTrail's event history, as in week 20.

## Limitations

- The high column is not a maximum. The hard bound of a case is the agent's per-task ceiling, 0.12 USD and 100,000
  tokens (`techo_semana20`, [`perillas.py`](../../semana-19/agente/perillas.py)). The round's cap in code is the guard
  (stop condition 1 in [`reglas.md`](reglas.md#4-stop-conditions)).
- Not included: CloudWatch dashboard images, if a round draws them, at 0.0005 USD per metric
  ([week 20 §5](../../semana-20/resultados/optimizado.md#5-the-dashboard-and-the-alarms-during-the-run)).
