# Week 20, activity 7: traces (X-Ray and CloudWatch generative AI observability)

[Glossary](../../docs/glossary.md) · [Week 20 plan](../Fas5Sema20.md) ·
[ADR 0019](../../semana-19/arquitectura/adr/0019-trazas-a-x-ray.md)

## 1. What ran

- **Live run, 2026-12-06 to 2026-12-07.** The stack went up at 16:06 GDL (22:06 UTC). The agent ran with
  `TRAZAS_OTLP=on` and `CAMINO_HERRAMIENTAS=gateway` (path b). Transaction Search indexing was at 100% for the run,
  then set back to 1%.
- **The tool:** [`trazas/en_vivo.py`](../trazas/en_vivo.py) (#433, fixed in #434). It has three phases:
  - `preguntas`: the questions, behind hard caps in code;
  - `trazas`: read-only;
  - `costo`: one Cost Explorer call.
- **Questions** ([preguntas.json](trazas/preguntas.json)): 1 of 4 ran.

  | Task | User | Status | Latency | Steps | Tools | Tokens in / out | USD |
  |---|---|---|---|---|---|---|---|
  | `propuesta` (a purchase order proposal) | `comprador` | answered, proposed | 44.27 s | 3 | `proponer_orden_compra` | 9,081 / 650 | 0.0135641 |
  | `s06-en`, `r05-es`, `c06-en` | `analista` | `no_corrida` | | | | | |

  - **Why the other three did not run:** the whole-run cap refused them, because the projection was 0.5016 USD,
    over 0.5.
  - The projection counts the stack's clock from 16:06 to the teardown, the model already spent, one more question
    at its full limit (46,000 tokens, 0.0693 USD) and the Cost Explorer call.
  - By the first question, the stack had been up about 6.4 hours (deploy, gateway phases, users, indexing), so its
    hours took most of the 0.50 USD.
  - The cap worked as written. It also left one question where the plan asked for several.
- **Traces** ([trazas.json](trazas/trazas.json)):
  - 20 trace summaries fell in the questions' window (04:27:34 to 04:34:18 UTC);
  - the proposal's trace, `1-6b1635f2-2f43b4de2966dee943ec4834`, was read back from `aws/spans` with
    `StartTraceRetrieval` and `ListRetrievedTraces` (OTEL form), then judged.
- **Teardown:** it ended at 00:11 GDL on 2026-12-07. The read-only inventory ends in `"quedan": "nada"`.

## 2. The example trace

Redacted (the account, also inside each ARN, as `<account>`; tokens, emails and user IDs) and drawn from the JSON by [`trazas/svg.py`](../trazas/svg.py):

![The proposal's trace as a waterfall](trazas/ejemplo_traza.svg)

The JSON is [ejemplo_traza.json](trazas/ejemplo_traza.json).

- **Spans:** 26 entries.
  - Transaction Search lists 7 spans twice: once complete, and once without `endTimeUnixNano`. That leaves 19
    unique spans.
  - The image keeps the complete copy of each.
- **Judgment** (`juzgar_traza`, recomputed offline on this JSON with #434's fix):
  - 1 root (`0d8e9b…`, listed twice);
  - 1 orphan (`1fe275…`, listed twice; section 3);
  - no content (`sin_contenido: true`).

| Span | Kind | ms |
|---|---|---|
| Questions Lambda (`AWS::Lambda`, root) | SERVER | 7,997.0 |
| Questions Lambda function | SERVER | 7,382.2 |
| Agent Lambda: `Dwell Time` (the asynchronous queue) | INTERNAL | 97.0 |
| Agent Lambda: `Attempt #1` | INTERNAL | 34,268.0 |
| Agent Lambda function | SERVER | 33,662.7 |
| `invoke_agent legadobridge` | INTERNAL | 21,788.6 |
| `chat claude-haiku-4-5-20251001` × 3 | CLIENT | 1,601.6; 2,308.9; 2,376.0 |
| `execute_tool proponer_orden_compra` | CLIENT | 15,043.0 |
| Tools Lambda (`AWS::Lambda`, orphan) | SERVER | 13,422.0 |
| Tools Lambda function | SERVER | 12,279.5 |

The three `chat` spans carry 2,805 + 3,047 + 3,229 = 9,081 input and 154 + 167 + 329 = 650 output tokens. Those are
the question's own totals in [preguntas.json](trazas/preguntas.json): the trace and the run agree.

## 3. One trace per query: each hop

| Hop | In the trace | Evidence |
|---|---|---|
| API Gateway | Not applicable | The HTTP API has no X-Ray tracing, so the trace starts at the questions Lambda. ADR 0019 records this ([http-api-vs-rest](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-vs-rest.html)) |
| Questions Lambda | ✅ | the root, `0d8e9b…` |
| Asynchronous invocation (ADR 0007) | ✅ | The agent Lambda's service span `6df545…` hangs from the questions function `8ddea0…`, with `Dwell Time` (97.0 ms) and `Attempt #1` under it |
| Agent loop | ✅ | `invoke_agent` (`91ab99…`), parent `8ddea0…`: the context crossed the hop inside the event (`traza`), as designed. The 3 `chat` and the `execute_tool` spans hang from it |
| Gateway (path b) | ⚠️ same trace, no span | The tools Lambda joined the question's trace (same Root), but its parent `ed3c49…` is in no span of `aws/spans`. The gateway passed on the Root with a parent of its own and published no span to this account, so the tools Lambda is an orphan |
| Tools Lambda | ✅ | `1fe275…` and its function `7766eb…`, cold start included |
| Step Functions | ❌ header sent, no segment | The execution's `traceHeader` had the question's Root, with `Parent=7766eb54cb972d19`, the tools function's span (read with `DescribeExecution`, 2026-12-06). The state machine has tracing on, but no Step Functions segment arrived, even about 2.5 h later |

**Parentage across the asynchronous hop, offline:** `semana-19/tests/test_trazas_e2e.py` (#431) runs the
following for real, with the model, the tools and the OTLP transport stubbed:

- `POST /consultas`;
- the event;
- the worker;
- the agent's handler.

It checks three things:

- the event carries the API's trace;
- the agent's spans hang from it;
- a malformed header starts a new trace.

This is where week 17 lost the context. Live, the same parentage holds: `invoke_agent` → `8ddea0…`.

## 4. Content capture stays off

- **Offline:**
  - `test_ni_la_pregunta_ni_la_respuesta_ni_el_sql_salen_en_la_traza` (`test_trazas_e2e.py`): the question, the
    answer and the SQL are in no byte of the OTLP request.
  - `test_atributo_de_texto_libre_se_omite_y_se_cuenta` (`test_agente_exportador.py`): a free-text attribute is
    dropped and counted.
- **Live:**
  - The judge found no content key (`gen_ai.prompt`, `gen_ai.input.messages`, …) and none of the four questions'
    texts in any span value.
  - The agent's attributes are the locked shape only:
    - tool arguments as a length and an HMAC (`lab.tool.args.chars`, `lab.tool.args.hmac`);
    - the user as a keyed hash (`user.id`, 16 hex).
- **Unchanged:** Bedrock model invocation logging stays off, and no OpenTelemetry auto-instrumentation runs.

## 5. Cold starts and span size

- **Cold starts**, from the `Init/LambdaExecutionEnvironment` spans (recomputed with #434's fix; the live
  `trazas.json` has `inicios_ms: []` from before it):

  | Function | Init, ms |
  |---|---|
  | Questions | 150.1 |
  | Agent | 97.8 |
  | Tools (in the VPC) | 689.0 |

  `Overhead/LambdaExecutionEnvironment` spans (0.6 to 19.5 ms) are not cold starts and are left out.
- **Bytes per span** (`bytes_por_span`):
  - 349 to 1,537 per span, 971.5 on average;
  - 25,258 for the question's 26 entries.

## 6. What the traces cost

Read on 2026-12-07 from the Price List with the read-only operator, us-east-1:

| Item | Price | SKU | This question |
|---|---|---|---|
| Spans ingested (`USE1-Application-Signals-Bytes`) | 0.35 USD per GB, first 10 TB | 4DAN5Z24DZ67DTM2 | 25,258 bytes → 0.0000088 USD |
| Spans indexed as trace summaries (`USE1-XRay-Spans-Indexed`) | 0.00000075 USD per span | FBU5ADNKR93A95EP | at most 26 at 100% indexing → 0.0000195 USD |
| Traces retrieved (`USE1-XRay-TracesAccessed`) | 0.0000005 USD per trace | 3TP6FV8W3FH2HE28 | 1 trace |

- **Pricing pages:**
  - Spans are priced per GB under `Application-Signals-Bytes`, and the per-span indexing charge "still applies for
    trace summaries indexed beyond the first 1% free tier" ([CloudWatch pricing FAQ](https://aws.amazon.com/cloudwatch/omni/pricing/),
    read 2026-12-07).
  - The free tier gives Transaction Search "3 months of free usage, per account or if you reach the limit below
    first: 100GB data ingested … 1 million Spans Indexed". For X-Ray, "the first 1,000,000 traces retrieved or
    scanned each month are free" ([CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/), read
    2026-12-07).
- **Free tier:**
  - The pages do not say when the three months start. Transaction Search has been on since 2026-10-09.
  - Cost Explorer (section 8): AWS X-Ray 0.000000 USD on both days; CloudWatch, whose pricing page lists Transaction
    Search, 0.000071 USD for all of 2026-12-07, every CloudWatch use included. The traces were within the free tier.
  - Either way, the traces cost under 0.0001 USD.

## 7. CloudWatch generative AI observability

- **Prerequisite:** Transaction Search was already on (ADR 0019 §7). Nothing was turned on for this view, and
  model invocation logging stays off (section 4).
- **What AWS made of the spans, measured** (attributes AWS added at ingestion, in
  [ejemplo_traza.json](trazas/ejemplo_traza.json)):
  - `aws.genai.span_kind`:
    - `AGENT` on `invoke_agent`;
    - `LLM` on each `chat`;
    - `TOOL` on `execute_tool`.
  - `aws.genai.token_count_total`: 2,959, 3,214 and 3,558 per `chat` (9,731 in all, the run's tokens).
  - `aws.remote.resource.type: GenAI::Model`, with the model as identifier.
  - So the lab's plain OTLP spans, without ADOT, are recognized as generative AI spans. ADR 0019 left this as **N**.
- **`UnknownRemoteService` × 4:** the three `chat` spans and `execute_tool` are CLIENT spans with no `rpc.*` or
  `aws.service` attribute, so Application Signals cannot name the service they call.
- **What the traces show that the metrics do not:** the EMF metrics (activity 2) and activity 8's dashboard are
  totals per query. The trace shows where one question's time went:
  - 15.0 of the agent's 21.8 s were the purchase order tool through the gateway;
  - the model calls took 6.3 s;
  - the asynchronous queue took 97 ms;
  - each function's cold start is visible.
- **Cost:** no charge of its own. It reads the spans already paid for in section 6 ("Traces are charged at
  CloudWatch pricing for the spans that Transaction Search ingests and stores",
  [Bedrock observability](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-managed-agents-bedrock-observability.html),
  read 2026-12-07).
- **The same question in the console** (CloudWatch → GenAI Observability → Agent Observability, us-east-1, last day,
  read 2026-12-07 through Manuel's console session, read-only):
  - **Agents tab: empty** (0/0 agents, 0 sessions, 0 traces, total token cost "-"). It lists AgentCore agents only;
    the lab's agent is a Lambda function, so the trace shows `Agente: -`.
  - **All traces tab: 20 traces.** The question's trace (26 spans, the 7 duplicates of section 2 included) and 19
    traces of the questions function alone: 5 spans, 0 tokens, 226.67 to 300.89 ms each, at 04:28 and 04:29 UTC,
    consistent with the client polling for the answer.
  - **The question's trace:** 26 spans, latency 34,268.00 ms, 9,731 tokens, 0 system errors, 0 client errors,
    0 throttles. Input and output are `-`: no content was captured (section 4).
  - **What the console adds to the dashboard:**
    - one tree that joins the lab's spans with the Lambda platform's own: `LambdaService`, `Dwell Time` (0.10 s on
      the asynchronous queue), `Attempt #1` (34.27 s), `Init/LambdaExecutionEnvironment` (0.15, 0.10 and 0.69 s);
    - a trajectory graph: the agent function, `invoke_agent`, `chat` ×3, then the tools function;
    - input → output tokens on each `chat` (2,805 → 154, then 6,276 → 496 for the other two together);
    - each span's attributes as JSON, the lab's `lab.*` ones included.
  - **What it lacks:** cost. Total token cost is `-`; the cost lives in the lab's `lab.cost.usd` and
    `lab.run.cost_usd` attributes and on the dashboard. The orphan tools span and Step Functions stay as in section 3.
- **Decision: kept.** It adds the per-question view above at no charge of its own; the dashboard stays the place for
  totals and cost.

## 8. Cost of the run

| | USD | Source |
|---|---|---|
| Estimate (Manuel's OK, 2026-12-06) | 0.35, hard cap 0.50 (model 0.20 and 150,000 tokens in code) | `en_vivo.ESTIMACION`, `topes` in [preguntas.json](trazas/preguntas.json) |
| Model, from the spans | 0.013564 (9,731 tokens) | `gasto` in [preguntas.json](trazas/preguntas.json) |
| Stack, upper bound | 0.414: 16:06 to 00:11 GDL, 8.1 h × 0.051108 per hour (the stacks were deleted one by one from 22:57) | `costo_pila_usd_h` in `topes` |
| Traces | under 0.0001 | section 6 |
| Real, Cost Explorer (2026-12-06 and 2026-12-07 UTC, `Usage`) | 0.488353, all of it covered by credits (`Credit` −0.488353) | [costo.json](trazas/costo.json); the call is in [cost_explorer.json](trazas/cost_explorer.json) (2026-12-08 05:16 UTC, the only one) |
| Real, without Cost Explorer's own line | **0.468353**: +33.8% over the 0.35 estimate, under the 0.50 cap | the 0.020000 of AWS Cost Explorer is dated 2026-12-06, when this run made no call; the ledgers hold two calls on 2026-12-05 (activity 6), the same 2 × 0.01 USD. The date offset is **N** |
| Model, in Cost Explorer | 0.013564, the same as the spans | Claude Haiku 4.5 (Amazon Bedrock Edition), 2026-12-07 |

Two limits of the real figure:
- The window counts every use of the account on those two UTC days, not only this run's; no other stack was up
  (read-only inventory before the run and `"quedan": "nada"` after it).
- The call ran at 05:16 UTC, five hours after 2026-12-07 ended. Cost Explorer may still add to that day; the call is
  not repeated (one call, Manuel's OK; Manuel asked for it right away on 2026-12-07).

## 9. Validation per bullet

Each item of the plan's activity 7 ([Week 20 plan](../Fas5Sema20.md#7-traces-x-ray-and-cloudwatch-generative-ai-observability)):

| # | Bullet of the plan | Status | Evidence |
|---|---|---|---|
| 1 | Decision (ADR): ADOT layer or OTLP with SigV4 to X-Ray with Transaction Search, by cold start, package size, price per trace and the effort to keep the schema | ✅ | [ADR 0019](../../semana-19/arquitectura/adr/0019-trazas-a-x-ray.md) (#429): the lab's OTLP/JSON exporter signed with SigV4, no layer (15,123,684 bytes avoided), no new dependency |
| 2 | One trace per query: API Gateway, the asynchronous invocation, the agent loop, the gateway (b), the tools Lambda, Step Functions | ⚠️ 4 of 6 | Section 3. The questions Lambda, the asynchronous hop, the agent loop and the tools Lambda are in one trace. API Gateway is not applicable (HTTP API). The gateway carries the Root but publishes no span (orphan). Step Functions gets the header but sends no segment |
| 3 | A test with a stubbed exporter checks parentage across the asynchronous hop | ✅ | `semana-19/tests/test_trazas_e2e.py` (#431); live, `invoke_agent` → `8ddea0…` |
| 4 | CloudWatch generative AI observability: on for the lab, the same queries read there, what it shows that the dashboard does not, its cost, kept only if it adds something | ✅ | Section 7: on (Transaction Search); AWS labels the spans `AGENT`, `LLM` and `TOOL`; the question read in the console (26 spans, 9,731 tokens, platform segments and a trajectory the dashboard lacks; no cost column); no charge of its own; kept |
| 5 | Content capture stays off, with a test | ✅ | Section 4: two offline tests; live `sin_contenido: true` |
| 6 | Deliverable: `resultados/trazas.md`, one redacted example trace as an image and as JSON | ✅ | This report; [ejemplo_traza.svg](trazas/ejemplo_traza.svg), [ejemplo_traza.json](trazas/ejemplo_traza.json) |
| 7 | AIP-C01: D5, D4 | ✅ | [aip_c01.md](../../semana-19/resultados/aip_c01.md): D5 +3 concepts, D4 +2 |
| 8 | Time: ~2 h | ❌ | Step 1 and the code on 2026-12-06 (#429 to #433); the stack alone was up 8.1 h; results on 2026-12-07 |
| 9 | Cost: cents (traces within the free tier, verified), estimated first | ⚠️ | Estimated first (0.35 USD, cap 0.50, Manuel's OK). Real 0.468353 USD (section 8): under the cap but not cents, and +33.8% over the estimate, mostly the stack's 8.1 h (VPC 0.25, RDS 0.169113). Traces within the free tier, verified: X-Ray 0.000000 in Cost Explorer (section 6). The model matches the spans to the cent fraction (0.013564) |

**Findings:**

| Finding | Status |
|---|---|
| The gateway (path b) passes on the Root but publishes no span, so the tools Lambda's parent is missing | recorded; whether AgentCore Gateway can publish its spans to this account is **N** |
| Step Functions receives the `traceHeader` with the question's Root but sends no segment | recorded; cause **N** |
| The whole-run cap counts the stack's hours: a long deploy leaves room for fewer questions | recorded; the cap held |
| Transaction Search lists a span twice, once without its end | handled: the judge and the image keep the complete copy (#434, `svg.py`) |
| OTEL retrievals name traces in W3C form; Transaction Search names cold starts `Init/…` | fixed in #434 |
