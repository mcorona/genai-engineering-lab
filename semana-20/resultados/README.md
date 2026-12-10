# Week 20 results (recorded evidence)

[Glossary](../../docs/glossary.md) · [Week 20 plan](../Fas5Sema20.md)

The evidence of week 20, cost and performance of LegacyBridge on AWS. Activity 1 set the baseline: the corrected rerun
of week 19's eval, the regression gate, the Price List prices and the quotas. Activity 2 measured the cost of a query
three ways: from the agent's spans, from the EMF metrics and from Cost Explorer. Activity 3 measured, offline, how much
of the prompt could be cached. Activities 1 and 2 have an English report (`*.md`). Next to the reports are the raw
files their scripts wrote. Week 20 has no README yet; its plan and Log are in [Fas5Sema20.md](../Fas5Sema20.md).

**Recorded evidence:** the JSON and JSONL files are the raw outputs of the runs and of the AWS calls, kept exactly as
recorded: not edited, not translated. The scripts that wrote them are listed below. The English summary of the
results is in [linea_base.md](linea_base.md) (activity 1) and [atribucion.md](atribucion.md) (activity 2). This README
does not restate the results.

The run scripts read every `crudo*.json` file in their output folder to add up the spend against the cap, so do not
rename, move or delete them.

## Files

Script paths are relative to `semana-20/`.

| File(s) | What it is | Written by / Read by |
|---|---|---|
| `*.md` | The English reports: [linea_base.md](linea_base.md) (activity 1: baseline, regression gate, prices and limits), [atribucion.md](atribucion.md) (activity 2: cost attribution), [cache.md](cache.md) (activity 3) and [ruteo.md](ruteo.md) (activity 4: model routing) and [batch.md](batch.md) (activity 5: batch inference) and [capacidad.md](capacidad.md) (activity 6: capacity) and [trazas.md](trazas.md) (activity 7: traces), [tablero.md](tablero.md) (activity 8: the dashboard, the alarms and their firing test), [optimizado.md](optimizado.md) (activity 9: the optimized run and quotation v3/v4), [costo_semana.md](costo_semana.md) (activity 10: the week's cost and the final inventory) | Written by hand from the raw files |
| `costo_semana.json` | Activity 10: the one Cost Explorer call (2026-12-10) over 2026-11-24 to 2026-12-10 UTC, the whole account, by service and record type: usage (gross), Support, credits and net | `cierre/costo_semana.py --si` / [costo_semana.md](costo_semana.md) §1 |
| `costo_semana_llamadas.json` | Activity 10: the ledger of that call, written before it was made; the script refuses a second call while it holds one | `cierre/costo_semana.py --si` |
| `inventario_final.json` | Activity 10: the read-only inventory after the week's last teardown (2026-12-10): counts per category, what is allowed to remain and why, `"quedan": "nada"`; key IDs cut to 8 characters, gone resources counted, no account | `semana-19/infra/inventario.py --perfil semana19-lectura`, redacted / [costo_semana.md](costo_semana.md) §3 |
| `corrida_corregida/crudo_eval.json` | Activity 1: the raw corrected run of week 19's 20 gold-set tasks against the deployed endpoint, with the per-task budget raised to its ceiling | `linea_base/corrida.py --si` / `linea_base/verificar.py`, `cache/medir.py` |
| `corrida_corregida_detalle.jsonl` | Activity 1: one row per task of the corrected run (20 tasks and 2 warm-up rows), in the same schema as week 19's `eval_aws_detalle.jsonl` | `linea_base/corrida.py` (`--informe` rewrites it from the raw file) / `tests/test_atribucion_corrida.py` |
| `linea_base_verificacion.json` | Activity 1: the checks of the baseline, the regression gate and its decision, and the handoff items from week 19 | `linea_base/verificar.py` / `tests/test_linea_base.py` |
| `precios.json` | Activity 1: the Price List prices, the Service Quotas and the Bedrock prompt routers | `linea_base/precios.py` / `linea_base/verificar.py`, `atribucion/corrida.py` |
| `etiquetas_costo.json` | Activity 1: the one `ListCostAllocationTags` call, with its authorization and its result | Cost Explorer API (no script); cited in `linea_base.md` |
| `atribucion/crudo.json` | Activity 2: the raw run of four tasks through an application inference profile | `atribucion/corrida.py --si` / `atribucion/corrida.py --metricas`, `--cost-explorer`, `--informe` |
| `atribucion/emf.json` | Activity 2: the sums of the `LegacyBridge` EMF metrics over the run's window | `atribucion/corrida.py --metricas` |
| `atribucion/cost_explorer.json` | Activity 2: the Cost Explorer query, grouped by the `componente` tag, and its result | `atribucion/corrida.py --cost-explorer` |
| `cache_medicion.json` | Activity 3: the offline measurement ($0) of the cacheable prompt prefix, per task of the corrected run. Token counts are estimated from characters, with a characters-per-token ratio fitted to each task's real input tokens | `cache/medir.py` / `tests/test_cache_medicion.py` |
| `cache_prediccion.json` | Activity 3: the caching prediction (quote v3), written and committed before the live run so the run can be scored against it | `cache/prediccion.py` / `cache/corrida.py`, `tests/test_cache_prediccion.py`, [cache.md](cache.md) |
| `optimizado_prediccion.json` | Activity 9: the optimized run's prediction (v3 per query, v4 per hour and per month, the alarms expected to fire), committed before the live run (ADR 0021) | `optimizado/prediccion.py` / `tests/test_optimizado_prediccion.py` |
| `optimizado/crudo_eval.json` | Activity 9: the raw optimized run (2026-12-09, 21:35 to 21:45 UTC) of the 2 warm-up and 20 gold-set tasks against the deployed endpoint with ADR 0021's configuration (cache on, routing off), redacted as it was written | `optimizado/corrida.py --si` / `optimizado/corrida.py --informe`, [optimizado.md](optimizado.md) |
| `optimizado_detalle.jsonl` | Activity 9: one line per task of the optimized run: activity 3's columns plus `modelos`, each model call's model from the chat spans | `optimizado/corrida.py` / [optimizado.md](optimizado.md) |
| `optimizado_comparacion.json` | Activity 9: the optimized run task by task against the corrected run, activity 3 and the prediction: the saving split into cache, routing and the rest, success and week 10's rule, the silently-wrong tasks, latency | `optimizado/corrida.py --informe` / [optimizado.md](optimizado.md) §2 to §4 |
| `optimizado/cost_explorer.json` | Activity 9: the one Cost Explorer call (2026-12-10) for 2026-12-09 UTC, tag `proyecto=semana19`, by `componente` and usage type, and its result | `optimizado/corrida.py --cost-explorer --si` / [optimizado.md](optimizado.md) §7 |
| `tablero/mitad/*` | Activity 9: the dashboard's 9 metric widgets drawn by CloudWatch (`GetMetricWidgetImage`, read-only) in the middle of the run (21:30 to 21:40 UTC), one PNG per widget, and `imagenes.json` (the window, the metrics, the cost); no account shown | `tablero/imagen.py --momento mitad --si` / [optimizado.md](optimizado.md) §5 |
| `tablero/final/*` | Activity 9: the same after the last task (21:30 to 21:46:35 UTC) | `tablero/imagen.py --momento final --si` / [optimizado.md](optimizado.md) §5, [tablero.md](tablero.md) §7 |
| `cache/crudo_eval.json` | Activity 3: the raw cache run (2026-11-26) of the 2 warm-up and 20 gold-set tasks against the deployed endpoint with `CACHE_PROMPT=historial`, redacted as it was written | `cache/corrida.py --si` / `cache/corrida.py --informe`, [cache.md](cache.md) |
| `cache_detalle.jsonl` | Activity 3: one line per task of the cache run: the corrected run's columns plus each model call's tokens (input, output, cache read and written), cost and duration, and its cache hits | `cache/corrida.py` / `cache/corrida.py`, [cache.md](cache.md) |
| `cache_comparacion.json` | Activity 3: the cache run task by task against the corrected run and against the prediction, with the hit rate, latency, success and week 10's rule | `cache/corrida.py` / [cache.md](cache.md) |
| `cache/cost_explorer.json` | Activity 3: the Cost Explorer query for the cache run's day (2026-11-26), grouped by the `componente` tag and usage type, and its result | `cache/corrida.py --cost-explorer` / [cache.md](cache.md) |
| `ruteo/r0_local.json` | Activity 4, R0: the raw local run (2026-11-27) of the 20 CI gold tasks on Haiku 4.5 through Bedrock, with week 17's harness. Ids and numbers only: no prompt, SQL, answer or row | `ruteo/r0_local.py --si` / `ruteo/r0_local.py --informe` |
| `ruteo/r0_comparacion.json` | Activity 4, R0: the local run against week 17, the corrected run and the cache run, task by task, with week 10's rule, the silently-wrong answers, the model's and the port's effect, and what R1 is measured against | `ruteo/r0_local.py --informe` / [ruteo.md](ruteo.md) |
| `ruteo/r1_prediccion.json` | Activity 4, step 4: the R1 prediction, versioned before the live run ($0): routes the router can take, priced on activity 3's per-step tokens at each candidate's Price List prices with ADR 0015's cache per model; the break-even mix and the run's bound and cap. No success figure (N) | `ruteo/prediccion.py` / [ruteo.md](ruteo.md) §2 |
| `ruteo/r1/crudo_eval.json` | Activity 4, step 5: the raw R1 run (2026-11-28, second attempt) of the 2 warm-up and 20 gold-set tasks against the deployed router (`RUTEO=r1`, `CACHE_PROMPT=historial`), redacted as it was written | `ruteo/corrida.py --si` / `ruteo/corrida.py --informe`, [ruteo.md](ruteo.md) §3 |
| `ruteo/r1/crudo_eval_descartada_1.json` | Activity 4, step 5: the first R1 attempt (2026-11-28, 0/20: Nova Lite refused the history cache point), kept because its spend counts toward the run's cap | `ruteo/corrida.py --si` / [ruteo.md](ruteo.md) §3 |
| `ruteo/r1_detalle.jsonl` | Activity 4, step 5: one line per task of the R1 run: the corrected run's columns plus each model call (call number, loop step, model, discarded or not, the route's reason, tokens, cost, duration) and the task's route | `ruteo/corrida.py --informe` / [ruteo.md](ruteo.md) §3 |
| `ruteo/r1_comparacion.json` | Activity 4, step 5: the R1 run task by task against the cache run (week 10's rule) and week 17, and against the prediction: cost, routes, escalation reasons, latency | `ruteo/corrida.py --informe` / [ruteo.md](ruteo.md) §3 |
| `ruteo/r3_local.json` | Activity 4, step 7: the raw R3 run (2026-11-29) of the 20 CI gold tasks on OmniRoute's `free-mix` combo (six OpenRouter `:free` models) from the Mac, with R0's harness: rows, one segment per task with each call's served model, tier, failed attempts, time and tokens. The rows' `usd` is the task budget's price at Haiku 4.5, not a charge. Ids, model names and numbers only | `ruteo/r3_local.py --si` / `ruteo/r3_local.py --informe` |
| `ruteo/r3_comparacion.json` | Activity 4, step 7: the free-mix run against R0 and week 17: success, week 10's rule, silently-wrong tasks, calls per model, failed attempts, latency, task by task | `ruteo/r3_local.py --informe` / [ruteo.md](ruteo.md) §5 |
| `ruteo/cost_explorer.json` | Activity 4: the one Cost Explorer call (read 2026-12-05 UTC) over 2026-11-28 and 2026-11-29 UTC, tag `proyecto=semana19`, by `componente` and usage type, per day: model and infrastructure apart, and every row | `ruteo/costo_infra.py --si` / [ruteo.md](ruteo.md) §6 |
| `ruteo/cost_explorer_llamadas.json` | Activity 4: the ledger of that call, written before it was made; the script refuses a second call while it holds one | `ruteo/costo_infra.py --si` |
| `ruteo/r3_best_free.json` | Activity 4, step 7: the same run on OmniRoute's `auto/best-free` combo (one free candidate per call, no tier) | `ruteo/r3_local.py --si --combo auto/best-free` |
| `ruteo/r3_best_free_comparacion.json` | Activity 4, step 7: the best-free run against R0 and week 17, as above | `ruteo/r3_local.py --informe --combo auto/best-free` / [ruteo.md](ruteo.md) §5 |
| `lote/hechos.json` | Activity 5, step 2: the facts of the 46 columns and 9 tables sent to the batch inference job: the week 16 audit's meaning, type, keys, unit and personal data, the rules and risks that cite them, and the counts and samples of the local seed 42 database (personal data masked, the injected notes withheld) | `lote/hechos.py --escribir` / `lote/construir.py`, `tests/test_lote_construir.py` |
| `lote/entrada.jsonl` | Activity 5, step 2: the 101 batch records (`recordId` and the Converse `modelInput`), uploaded as is by the batch run and sent one by one by the on-demand run | `lote/construir.py --escribir` / `lote/correr.py`, `lote/on_demand.py`, `tests/test_lote_construir.py` |
| `lote/prediccion.json` | Activity 5, step 3: the prediction of the on-demand and batch runs, versioned before them: input tokens from activity 3's fitted ratios, 300 output tokens per record (assumption) and 700 at most, the Price List prices, the hours of the `--solo-lote` stacks (`modelo.py`), Cost Explorer; S3 and KMS requests N | `lote/prediccion.py --escribir` / `tests/test_lote_prediccion.py`, [batch.md](batch.md) |
| `lote/on_demand.jsonl` | Activity 5, step 4: the 101 records sent one by one on demand (2026-11-29): per record its `recordId`, attempts, retries, client latency and the Converse `modelOutput` (text, stop reason, usage, model latency); no ARN, no account; an email shape in the model's text is written with `(at)` (`salida.sin_forma_de_correo`, one record) | `lote/on_demand.py --si` / `tests/test_lote_correr.py`, [batch.md](batch.md) |
| `lote/calidad_on_demand.json` | Activity 5, step 5: the deterministic check of the 101 on-demand answers: per rule the passes, failures and records it does not apply to, and per record its verdict (rules fixed in #392 before the answers were read) | `lote/calidad.py resultados/lote/on_demand.jsonl` / `tests/test_lote_calidad.py`, [batch.md](batch.md) |
| `lote/juez.json` | Activity 5, step 5: the week 19 judge (Nova Pro, a Bedrock evaluation job over existing answers) on a sample of 30 on-demand answers (2026-11-30): the job's state and duration, the estimate, the mean of Faithfulness and Correctness, and per record its scores, the judge's explanation and the deterministic verdict; no ARN, no account | `lote/juez.py --si` / `tests/test_lote_juez.py`, [batch.md](batch.md) |
| `lote/cost_explorer.json` | Activity 5: the one Cost Explorer call (read 2026-12-05 UTC) over 2026-11-30 UTC, tag `proyecto=semana19`, by `componente` and usage type: model and infrastructure apart, and every row | `lote/cost_explorer.py --si` / [batch.md](batch.md) §7 |
| `lote/cost_explorer_llamadas.json` | Activity 5: the ledger of that call, written before it was made; the script refuses a second call while it holds one | `lote/cost_explorer.py --si` |
| `batch_detalle.jsonl` | Activity 5, step 6: one line per batch record (101): the on-demand measures (attempts, retries, latencies, tokens, USD, stop reason, code fence, failure), the deterministic verdict, the judge's scores where sampled, and the batch side, pending | `lote/publicar.py --escribir` / `tests/test_lote_publicar.py`, [batch.md](batch.md) |
| `diccionario_enriquecido/*` | Activity 5, step 6: the enriched data dictionary (JSON and Markdown) for Manuel's review, not loaded into the KB or the loader without his OK; its own [README](diccionario_enriquecido/README.md) | `lote/publicar.py --escribir` / `tests/test_lote_publicar.py` |
| `capacidad/cuotas.json` | Activity 6, step 1: the quotas read from Service Quotas on 2026-12-02 (Haiku 4.5 cross-Region requests and tokens per minute, Lambda concurrency, API Gateway rate and burst), with the documented rules for counting tokens and unreserved concurrency; no account | read-only operator, `aws service-quotas` (no script) / `capacidad/limites.py`, `tests/test_capacidad_limites.py` |
| `capacidad/aprovisionado_precios.json` | Activity 6, step 6: Haiku 4.5 prices on demand (regional and global) and in the Reserved tier (1 and 3 months), each with its Price List SKU, read 2026-12-02; the tier's documented rules with their link; which models offer provisioned throughput by model units; nothing bought | read-only operator, `aws pricing get-products` and `aws bedrock` (no script) / `capacidad/aprovisionado.py` |
| `capacidad/aprovisionado.json` | Activity 6, step 6: monthly cost of each option at 10, 100 and 1,000 queries a day, break-even of each reservation (8 h day and even 24 h), and the recommendation | `capacidad/aprovisionado.py` / `tests/test_capacidad_aprovisionado.py`, `resultados/capacidad.md` section 7 |
| `capacidad/vivo/rafaga.json` | Activity 6, step 7, live 2026-12-05 (H1): 12 requests in one burst against `POST /consultas` with the agent in forced `crash` mode: 5 admitted (the burst), 7 answered 429, each admitted one ended in `error` by `crash`, 0 agent spans, 0 tokens | `capacidad/vivo.py rafaga --si` / `tests/test_capacidad_vivo.py` |
| `capacidad/vivo/timeout.json` | Activity 6, step 7, live 2026-12-05 (H4): one question with the agent in forced `timeout` mode: `error` by `timeout` at 130.89 s, before the GET safety net's 210 s; 0 spans, 0 tokens | `capacidad/vivo.py timeout --si` |
| `capacidad/vivo/h2.json` | Activity 6, step 7, live 2026-12-05 (H2): the access checks (401 without a token, 403 on another's approval) and the two tasks r05-es and s06-en through the normal agent with its Knowledge Base: per-task spans, tokens, USD and verification; 57,875 tokens, 0.08 USD under the 0.30 USD cap | `capacidad/vivo.py h2 --si` |
| `capacidad/vivo/evidencia.json` | Activity 6, step 7, read-only after the h2 window: the deployed throttling against the profile, the guardrail's metric sums (this guardrail's and the account's per operation, no account), the KMS events as counts, and H2's verdict with the passages the guardrail checked (6) | `capacidad/vivo.py evidencia --si` with `semana19-lectura` |
| `capacidad/vivo/costo.json` | Activity 6: the second Cost Explorer call (2026-12-06), UTC days 2026-12-04 to 2026-12-06, `UnblendedCost` by service and record type: 0.978169 USD of usage, of which activity 6 is 0.918169, all covered by credits | `capacidad/vivo.py costo --si --desde 2026-12-04` / [capacidad.md](capacidad.md) §8 |
| `capacidad/vivo/costo_llamada_1.json` | Activity 6: the first Cost Explorer call (2026-12-05, 21:57 GDL) over 12-05 and 12-06 only, before 12-05 was complete; kept as the record of why a second call was needed | `capacidad/vivo.py costo --si` |
| `capacidad/vivo/cost_explorer.json` | Activity 6: the ledger of both calls, each written before it was made; the script refuses a third | `capacidad/vivo.py costo --si` |
| `capacidad/vivo/cifrado.json` | Activity 6, H10 and H14, read-only on 2026-12-06 over the 2026-12-05 deploy (CloudTrail's creation events and the deployed templates): 33 project resources, each on its own key: the vector bucket, the state machine, the KB data source, the docs bucket, 15 log groups and the functions with variables on the base key; the assets bucket on the bootstrap's key; no key ID, no account | `capacidad/vivo.py cifrado --si --desde 2026-12-05T20:00:00+00:00` with `semana19-lectura` |
| `trazas/preguntas.json` | Activity 7, live 2026-12-06 (22:28 GDL): the questions run with `TRAZAS_OTLP=on` and the gateway path, one row each (1 answered, 3 `no_corrida` by the whole-run cap at 0.5016 USD projected), the spend (9,731 tokens, 0.013564 USD), the caps, the stack's start and the questions' texts (used only to check that no span carries them) | `trazas/en_vivo.py preguntas --si` / `trazas/en_vivo.py trazas` |
| `trazas/trazas.json` | Activity 7, read-only after the questions: the window, the trace summaries in it (20), each question's traces judged (`raices`, `huerfanos`, `saltos`, `sin_contenido`, `inicios_ms`, `bytes_por_span`) and the indexing rule read back (1%). `inicios_ms` is `[]` here, written before #434 taught the judge `Init/…` spans; [trazas.md](trazas.md) §5 recomputes it from the example | `trazas/en_vivo.py trazas --si` with `semana19-lectura` |
| `trazas/ejemplo_traza.json` | Activity 7: the proposal's trace as retrieved from `aws/spans` in OTEL form, 26 entries (19 spans, 7 listed twice), redacted (the account, also inside each ARN, as `<account>`; tokens, emails, user IDs) | `trazas/en_vivo.py trazas --si` / `trazas/svg.py` |
| `trazas/ejemplo_traza.svg` | Activity 7: the same trace drawn as a waterfall, one row per span in tree order, the orphan marked | `trazas/svg.py trazas/ejemplo_traza.json …` / [trazas.md](trazas.md) §2 |
| `trazas/costo.json` | Activity 7, the one Cost Explorer call (2026-12-08 05:16 UTC, read-only profile): DAILY `UnblendedCost` by service and record type for 2026-12-06 and 2026-12-07, Usage 0.488353 USD covered by credits, per service, and the estimate (0.35, cap 0.50) | `trazas/en_vivo.py costo --si` / [trazas.md](trazas.md) §8 |
| `trazas/cost_explorer.json` | Activity 7: the Cost Explorer ledger, the request written before the call (at most 1) | `trazas/en_vivo.py costo --si` / [trazas.md](trazas.md) §8 |
| `tablero/disparo.json` | Activity 8, the firing test's ledger (2026-12-08 06:50:22 UTC, admin): the deployed thresholds, the 2 writes (`PutMetricData` `CostoUSD` 2.0 and `TokensEntrada` 100,000; `SetAlarmState` of throttling) and the alarms' state before | `tablero/disparo.py disparar --si` / [tablero.md](tablero.md) §4 |
| `tablero/historial.json` | Activity 8, read-only: each alarm's history since the ledger's start (to ALARM, back to OK, notifications executed and failed), redacted; ends in `"todas": true` | `tablero/disparo.py historial --si` / [tablero.md](tablero.md) §4 |
| `tablero/tablero.png` | Activity 8: the dashboard's nine metric widgets, the last 3 hours, drawn by CloudWatch (`GetMetricWidgetImage`, read-only) and tiled; no account shown | a one-off script, described in [tablero.md](tablero.md) §2 |
| `tablero/alarmas_overview.png` | Activity 8: Manuel's console capture of CloudWatch's Overview during the firing test (one alarm still in ALARM), metadata removed; no account shown | by hand / [tablero.md](tablero.md) §2 |

## Keys

| Key | Meaning |
|---|---|
| `fecha` | Date of the run or the call |
| `filas` | Rows: one per task |
| `resumen` | Summary of a run |
| `exito` | Success (per language and in total) |
| `gasto`, `tope` | Spend so far, and the spending cap |
| `presupuesto_del_agente` | The per-task budget the deployed agent ran with (`techo_semana20` = week 20's ceiling) |
| `modelo` | Model id; in `atribucion/crudo.json`, the application inference profile the run went through |
| `idioma` | Language (`es`, `en`) |
| `fase` | Phase of a detail row: `principal` (a measured task) or `calentamiento` (the warm-up) |
| `estado`, `estado_esperado` | Final status, expected status |
| `latencia_s` | Latency in seconds |
| `trayectoria_ok` | The trajectory passes week 17's graders |
| `veredicto_juez` | The LLM judge's verdict |
| `compuerta` | The regression gate: successes, tasks, whether it regresses, and the decision (`aceptada_sin_pasar` = accepted as the baseline without passing) |
| `fallas` | The failed tasks of week 19's run (the baseline before the fix), grouped by cause: `presupuesto_tarea` (stopped by the per-task budget), `abstenida` (abstained), `respuesta_incorrecta` (wrong answer), `tope_del_script` (not run: the script's spending cap) |
| `traspaso` | The handoff items from week 19, each checked |
| `prefijo_cacheable` | The cacheable prompt prefix: its size against the model's minimum for prompt caching |
| `prefijo_fijo`, `minimo_por_punto_haiku45` | The fixed prefix (tool definitions and system prompt), and Haiku 4.5's minimum tokens per cache point |
| `paso_que_alcanza_el_minimo` | The first step whose prefix reaches that minimum, per task and counted over the tasks (`nunca` = never) |
| `razon_por_tarea`, `razon_chars_por_token` | The characters-per-token ratio fitted to each task |
| `precios`, `cuotas`, `enrutadores` | Prices, quotas, prompt routers |
| `fuente` | Source |
| `llamadas`, `operacion`, `autorizacion` | Calls, the API operation, who authorized the call |
| `consulta`, `grupos` | The Cost Explorer query and its result groups |
| `CostoUSD`, `LatenciaMs`, `Pasos`, `Respondida` | EMF metrics: cost in USD, latency in milliseconds, steps, answered tasks |
| `TokensEntrada`, `TokensSalida`, `TokensCacheLectura`, `TokensCacheEscritura` | EMF metrics: input, output, cache read and cache write tokens |
| `costo_usd` | Cost in USD |
