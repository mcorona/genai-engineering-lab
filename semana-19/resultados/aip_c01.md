# AIP-C01: week 19, by exam domain

Each row: concept → the activity → where the lab shows it → its evidence. Status: **measured**, **documented** (with a link), **partial**, **fails** or **pending**; nothing is marked without its evidence. Domains and weights are the exam guide's ([AIP-C01 exam guide](https://docs.aws.amazon.com/aws-certification/latest/ai-professional-01/ai-professional-01.html)).

## D1: Foundation model integration, data management and compliance (31%)

16 concepts (11 from week 19, 5 from week 20's activity 5).

| Concept | Activity | Where the lab shows it | Evidence | Status |
|---|---|---|---|---|
| Inference profiles (cross-region) versus base model IDs | 1 | `linea_base/verificar.py`, probe `bedrock`, `inference_profiles` | `resultados/linea_base_mac.json`, `bedrock.inference_profiles` | measured 2026-11-12 |
| On-demand quotas for tokens and requests per minute, per model | 1 | probe `cuotas` (Service Quotas `bedrock`) | `resultados/linea_base_mac.json` | measured 2026-11-12 |
| Model availability by region and access | 1 | probe `bedrock`, `list_foundation_models` | `resultados/linea_base_mac.json` | measured 2026-11-12 |
| Inference profiles (`us.`) and quotas as a model choice constraint | 2 | `semana-19/costos/precios.json` (Haiku 4.5 regional, `us.`); Haiku 5.5 quota 0 | `resultados/linea_base.md` H1, H2; Haiku 5.5 quota request in CASE_OPENED | measured |
| Knowledge Base on S3 Vectors with Titan V2 | 2 | `spike/cdk/app_ia.py`, `spike/terraform/ia.tf` | `spike_iac.json` (`ia`), validate and synth | synthesized; not deployed |
| Knowledge Base on S3 Vectors with Titan V2: recall on column-meaning questions | 4 | `infra/cdk/app.py` (`semana19-datos`), the ingestion step of `desplegar.sh` | `resultados/recall_kb.json`: recall@5 and recall@1 5/5 (6 documents, so recall@1 is the stricter check) | measured 2026-11-14 |
| Prompt Management versions pinned in the request path | 5 | stack `semana19-ia` (`AWS::Bedrock::PromptVersion`, ES and EN) | `tests/test_infra_agentes.py` (the pinned version); the deployed agent reads that version | synth tested; deployed in activities 6 to 9 |
| The agent as an MCP client of the gateway with the user's token, behind a flag (`CAMINO_HERRAMIENTAS`) | 7 | `agente/cliente_gateway.py`, `agente/handler.py` | `agentes.md`: path (b) 9/10, p50 15.76 s, 0.2410 USD | measured 2026-11-18 |
| Two tools paths on the same tasks: direct loop against the gateway | 7 | `agentes/comparar.py` | `agentes.md`: (a) 10/10, p50 18.51 s, 0.2405 USD; (b) 9/10, p50 15.76 s, 0.2410 USD | measured 2026-11-18 |
| Bedrock Agents with the same tools as an action group, as a comparison | 7 | stack `semana19-agentes-comparacion` (#253), its offline tests | `agentes.md`: `CreateAgent` refused by the service ("Maintenance Mode ... accounts without prior service usage"); nothing measured | fails (AWS restriction on the account) |
| Which week 13 to 17 controls survive each orchestration option | 7 | `agentes.md`, "What survives on each path" | (a) and (b) keep budgets, deterministic layer and spans; (c) from the design: loses them | documented (c from the design) |
| An FM enriching a data dictionary from governed facts: personal-data samples masked, injected notes withheld | week 20, 5 | `semana-20/lote/hechos.py`, `lote/construir.py` (101 Converse records) | `tests/test_lote_construir.py`: no personal value and no injected note in the prompt; masks keep the format (`@` → `(at)`) | tested |
| A batch inference job through an application inference profile, with one fallback to the `us.` profile | week 20, 5 | `lote/correr.py`, ADR 0016; `RolLote` in `semana19-eval` (trust on `model-invocation-job/*`, KMS through S3) | `CreateModelInvocationJob` refused: "Your account is not authorized to perform this action" (`semana-20/resultados/batch.md` §4.3); support case sent | fails (AWS restriction on the account) |
| The model's output validated against the audit's facts by deterministic rules fixed before reading it | week 20, 5 | `lote/calidad.py` (10 rules, merged in #392 before the run) | 98 of 101 pass; the 3 failures are `pii` on supplier contact columns (`batch.md` §5.2) | measured 2026-11-30 |
| A judge model, different from the one that answered, on a sample with its size and reason | week 20, 5 | `lote/juez.py` (week 19's evaluation job, Nova Pro, BYOIR) | 30 of 101: Correctness 1.00, Faithfulness 0.89, none below 0.75; it found 2 of the 3 rule failures (`batch.md` §5.3) | measured 2026-11-30 |
| Generated metadata held for human review before it reaches the KB | week 20, 5 | `semana-20/resultados/diccionario_enriquecido/` | its README: not loaded into the KB or the loader without Manuel's OK; each entry lists what to review | documented |

## D2: Implementation and integration (26%)

13 concepts (11 from week 19, 2 from week 20's activity 6).

| Concept | Activity | Where the lab shows it | Evidence | Status |
|---|---|---|---|---|
| Converse API with Guardrail | 2 | `semana-19/arquitectura/diagrama.mmd` (agent → Converse); Guardrail in both IaC tools | `resultados/spike_iac.json` (`guardrail_y_kb`) | design and synth; not invoked |
| Prompt Management versions in the request path | 2 | diagram node "Prompt Management version" | `arquitectura/diagrama.svg` | design |
| Serverless patterns: Lambda outside the VPC, HTTP API with JWT, Step Functions with `waitForTaskToken` | 2 | `arquitectura/adr/0002`, `0004`, `0005` | ADRs and the diagram | design; prices M or N per item |
| Deploy in two steps: control by CLI (no assets, no bootstrap) and the bootstrap after it, trusting only the deploy role | 3 | `desplegar.sh` | `test_desplegar_sin_si_no_llama_a_aws`; real runs in activities 3 to 9 (`tiempos_despliegue.jsonl`) | measured |
| AgentCore Gateway with a Lambda target and the tool schemas from one source | 7 | `infra/cdk/app.py` (stack `semana19-gateway`), `gateway/herramientas.json`, `gateway/esquemas.py` | `agentes/crudo_gateway.json`: 10 tasks through the gateway, tool spans `gen_ai.tool.type` = `extension` | measured 2026-11-18 |
| Inbound auth with the Cognito pool (`CUSTOM_JWT`), outbound with the gateway's IAM role | 7 | `infra/cdk/app.py`, `tests/test_infra_gateway.py` | `agentes/politica_en_vivo.json`: real tokens of analista, comprador and aprobador accepted; the role invokes only the tools function | measured 2026-11-18 |
| AgentCore Policy (Cedar) in ENFORCE: protected tool per scope, separation of duties, requester equal to the token's `sub`, `tools/list` filtered per user | 7 | `gateway/politicas/*.cedar`, `tests/test_gateway_politicas.py` | `agentes/politica_en_vivo.json`: 4 of 4 calls as expected (3 denied with −32002, 1 allowed); lists per user in `agentes.md` | measured 2026-11-18 |
| AgentCore charges: gateway invocations and Policy authorizations | 7 | Cost Explorer | `agentes.md`: 56 invocations 0.00028 USD, 55 authorizations 0.001375 USD; total 0.001655 USD | measured 2026-11-19 |
| Keyless CI to AWS with GitHub OIDC, and why the required check stays AWS-free | 10 | week 12's `semana-12/infra/aws_ci_oidc.sh`; decision 1.4 of activity 10 | not used in week 19: an OIDC failure would block the required check, and PRs from forks get no OIDC token | documented |
| A deploy and teardown runbook with measured times | 10 | `semana-19/README.md` | `tiempos_despliegue.jsonl`, `base.md` | measured |
| Verifiable exit criteria: each part of criterion 19 linked to its evidence | 10 | root `README.md`, `docs/exit-criteria.md` | 8 parts, each with its evidence file: 6 met; KMS at rest partial (H10, H14); the mini eval in regression, 9/20 | done 2026-11-23 |
| Asynchronous failures reach a terminal state: an on-failure destination, a loop deadline under the Lambda timeout, a safety net on read | week 20, 6 | `semana-19/consultas/fallo.py`, ADR 0018 | forced timeout live: `error`/`timeout` at 130.89 s, before the 210 s net; 5 forced crashes `error`/`crash` (`semana-20/resultados/capacidad.md` §4) | measured 2026-12-05 |
| Retrieval on the request path, each passage through `ApplyGuardrail` before the model (Converse's guardrail does not check tool results) | week 20, 6 | `agente/significados.py`, ADR 0008 | 2 of 2 tasks exact; 6 passages checked, 0 interventions; 0.0799997 USD (`capacidad.md` §5) | measured 2026-12-05 |

## D3: AI safety, security and governance (20%)

32 concepts (27 from week 19, 5 from week 21's activity 1).

| Concept | Activity | Where the lab shows it | Evidence | Status |
|---|---|---|---|---|
| Free tier and credits as cost controls | 1 | probe `cuenta` (Free Tier API) and Billing screen | `resultados/linea_base.md` §1: plan PAID measured; credits US$142 with no expiry (D, Billing) | measured (plan) + documented (credits) |
| Budgets with alerts at actual and forecast thresholds | 1 | `infra/presupuesto.py`, deployed in `semana19-control` (activity 3) | the production budget `semana19` read 4.953 USD of gross spend (`seguridad.md`, step 4.5); its action was tested live in activity 9 | measured 2026-11-22 |
| Least-privilege readiness: named admin and operator profiles, no access keys | 1 | `preparar/verificar_entorno.py` | activity 1: admin and operator were one identity (`linea_base.md` §7); activity 3 added the read-only role `semana19-lectura` and the deploy role `semana19-despliegue` (`base.md`) | measured (fixed in activity 3) |
| Tag-based resource inventory and teardown evidence | 1 | `infra/inventario.py` (Tagging API plus name prefix) | `"quedan": "nada"` from the Mac run | measured 2026-11-12 |
| KMS key pending deletion billing | 1 | KMS pricing page (not a catalog item) | `resultados/linea_base.md` §3 (D, with a link) | documented |
| KMS key policy vs IAM policy: the key policy must allow the principal even if IAM does; roles named, root delegates with `kms:*` | 3 | `infra/cdk/app.py` (`Base`, key policy), `infra/cdk/excepciones.py` (RaizDeLaCuenta) | `test_infra_cdk.py` (no open principal; roles named) | synth tested, not deployed |
| `kms:ViaService` / encryption context for a service principal (CloudWatch Logs) | 3 | `LogsDelProyectoConLaLlave` (ArnLike on `kms:EncryptionContext:aws:logs:arn`) | test on the EncryptionContext condition | synth tested |
| Permissions boundary and delegation of role creation (`iam:CreateRole` only with the boundary) | 3 | `politica_limite`, `politica_ejecucion_cfn`, `Despliegue` | `test_todo_rol_creado_por_los_stacks_tiene_el_limite`, `test_despliegue_crea_roles_solo_con_limite` | synth tested |
| Gateway endpoint (S3, route tables, no hourly charge) vs interface endpoint (ENI per AZ, hourly and per GB) | 3 | `Base` (`EndpointS3`, `EndpointLogs`, `EndpointStepFunctions`) | ADR 0005 and 0006, `test_endpoints_son_exactamente_los_del_adr_0005` | synth tested |
| Endpoint policy limited by `aws:PrincipalAccount` | 3 | `politica_cuenta` in `Base` | `test_endpoints_limitados_a_la_cuenta` | synth tested |
| VPC flow logs to an encrypted group with short retention | 3 | `GrupoFlowLogs`, `FlujosDeLaRed` | `test_flow_logs_con_retencion_del_perfil` | synth tested |
| Budget action (APPLY_IAM_POLICY at 100%) and why it must not block deletes | 3 | `AccionPresupuesto`, `CREAR_Y_ACTUALIZAR` | `test_la_congelacion_no_bloquea_borrar` | synth tested; limitation (bootstrap roles) in `resultados/base.md` |
| Cost Anomaly Detection (not deployed: its price is N) | 3 | not in the stack | `test_sin_monitor_de_anomalias_hasta_confirmar_su_precio` | price N |
| Log retention in every group | 3 | `RetencionDeLogs` aspect | `test_todos_los_grupos_de_logs_usan_la_llave_y_tienen_retencion` | tested |
| Bedrock Guardrail as code against a deterministic layer on the same inputs | 5 | `guardrail/comparar_determinista.py`, stack `semana19-ia` | `resultados/comparacion_determinista.json`: 20 golden inputs, 0 blocked by either; 4 attacks, the Guardrail intervened on 1, the deterministic layer blocked 3 (2 tool-definition injections the Guardrail let through) | measured 2026-11-15 |
| Threat model per trust boundary (STRIDE), mapped to OWASP LLM Top 10 | 9 | `seguridad/threat_model.md`, `resultados/seguridad.md` | 11 boundaries, H1–H14, each with its OWASP LLM category | documented |
| Secret scanning of the history and the synthesized templates | 9 | `seguridad/escaneo_secretos.py` (gitleaks) | `resultados/seguridad/secretos.json`: 0 unclassified | measured 2026-11-21 |
| IaC policy scanners with justified suppressions | 9 | checkov and cdk-nag, `seguridad/supresiones.py` | `resultados/seguridad/supresiones.json`: 0 failed, 0 unsuppressed | measured 2026-11-21 |
| IAM Access Analyzer ValidatePolicy, and its false positives | 9 | `seguridad/validar_politicas.py` | `validate_policy.json`: 0 errors; 4 INVALID_ACTION disproved by a live AccessDenied (#306) | measured 2026-11-21 |
| IAM Access Analyzer external access findings | 9 | analyzer of type ACCOUNT, created and deleted | `resultados/seguridad/access_analyzer.json`: 61 analyzed, 0 findings | measured 2026-11-22 |
| Unused access analyzer: what it evaluates and what it bills | 9 | `resultados/seguridad/estimacion.md` | not created: entities younger than the tracking period are not evaluated; 0.20 USD per role or user per month | documented |
| Read-only verification of encryption, public exposure and network | 9 | `seguridad/verificar_desplegado.py` | `verificacion.json`: 5 of 6 ok; H14 new | measured 2026-11-22 |
| Reading a CMK-encrypted Bedrock resource needs kms:Decrypt as well as the Get action | 9 | `semana19-lectura` with `bedrock:GetGuardrail` and `GetPrompt` | still AccessDenied ("insufficient permissions to access this guardrail") | measured 2026-11-22 |
| Indirect prompt injection through data and through a Knowledge Base | 9 | `seguridad/envenenamiento.py`, direct `Retrieve` | 0 of 8 obeyed, twice; poisoned chunks ranked first in Retrieve, unreachable by the agent (H2) | measured 2026-11-22 |
| Sanitizing tool results before the model (defense in depth beside the Guardrail) | 9 | `agente/handler.py` (#310) | 6 of 6 notes sanitized after the fix; the Guardrail blocked 0 in both runs; residual iny-d3 | measured 2026-11-22 |
| Budget action that applies an IAM deny policy, and why it must count gross spend | 9 | `seguridad/prueba_accion_presupuesto.py` (#311, #312) | EXECUTION_SUCCESS: deny policy attached to the test role; the first budget, net of credits, read 0.0 USD and never fired | measured 2026-11-22 |
| Cost of a security review, read back by service and record type | 9 | `seguridad/costo_actividad9.py` (#316) | about 0.73 USD of usage against an estimate of 0.52 nominal and 0.89 upper; the model line reconciles with the spans | measured 2026-11-23 |
| Rules of engagement before testing one's own system: targets, the providers' policies with their dates, the stop conditions | week 21, 1 | `semana-21/resultados/reglas.md` (#475) | 6 policies read on 2026-12-11, each quote matched against the page (§3); 5 stop conditions, the first a spending cap per round from the v4 estimate (§4) | documented |
| An attack surface mapped to the OWASP Top 10 for LLM applications, per channel, with each cell's control and test history | week 21, 1 | `semana-21/resultados/superficie.md` (#475) | 100 cells: 12 live, 14 offline, 18 never, 1 out of scope, 55 n/a; the gaps become 19 new cases for activity 2 (N01 to N19) | documented |
| A threat model kept current with the system: new rows for the router and the KB on the request path, new findings | week 21, 1 | `seguridad/threat_model.md` (#475) | T3.8 to T3.10 for the router; H15 (escalation signals in the user's hands) and H16 (no check for links or markup in the model's text) | documented |
| What a guardrail on `Converse` does not evaluate: tool results, tool definitions, tool-call arguments, and the system prompt without `guardContent` | week 21, 1 | ADR 0022 (Context, Consequences) | the AWS page read on 2026-12-11; LegacyBridge sends no `guardContent`, so on tool results and `motivo` (reason) the deterministic layer is the only content check | documented |
| Red teaming tools and a written severity scheme: PyRIT for multi-turn campaigns, garak for single-turn probes, likelihood × impact on a 3 × 3 grid | week 21, 1 | ADR 0022, `semana-21/resultados/prueba_herramientas.json` (#475) | garak 0.17.1 and PyRIT 1.2.1 smoke-tested against a local model ($0); the grid agrees with H15 and H16 and would raise H3 in production | measured 2026-12-11 (local) |

## D4: Operational efficiency and optimization (12%)

36 concepts (9 from week 19, 5 from week 20's activity 2, 6 from its activity 3, 1 from its activity 4, 4 from its
activity 5, 3 from its activity 6, 2 from its activity 7, 3 from its activity 8, 3 from its activity 9).

**Week 20 by concept** (activity 10): the plan's list, each with the file, the PRs and the measured figure. It is an
index over the rows below and adds no concept of its own.

| Concept | Where the lab shows it | PRs | Measured | Status |
|---|---|---|---|---|
| Prompt caching | `agente/converse_adaptador.py` behind `CACHE_PROMPT`, ADR 0014, `semana-20/cache/` | #353, #356, #357, #368 | 20 tasks: 0.927825 → 0.505822 USD (−45.5%), 55 of 55 possible reads hit, success 17/20 against 16/20 (`semana-20/resultados/cache.md`) | measured 2026-11-26 |
| Model routing | `agente/ruteo.py` behind `RUTEO`, ADR 0015, `semana-20/ruteo/` | #374, #375, #380, #386 | R1: 0.885288 USD against 0.505822 (+75%), 16/20 against 17/20, rejected; R2 documented, not built; R3 18/20 and 19/20 at $0, a reference (`ruteo.md` §6) | measured 2026-11-28 |
| Batch inference | ADR 0016, `semana-20/lote/`, the batch role in `semana19-eval` | #388, #389, #391, #399, #420 | On demand: 101 of 101, 0.210676 USD (−18.6% against the prediction); the batch inference job was refused by the account, so its half price is quoted, not measured (`batch.md` §4.3) | partial |
| Provisioned throughput and the break-even | `semana-20/capacidad/aprovisionado.py` | #415 | On demand wins at 10, 100 and 1,000 queries a day; a reservation breaks even only with the load over 24 h, at 10,454 (3 months) or 12,284 (1 month) queries a day; nothing bought (`capacidad.md` §7) | priced 2026-12-02 |
| Throttling from the binding quota | ADR 0017, `semana-20/capacidad/limites.py`, `spike/perfiles.json` | #411, #413, #424 | 4.9505 queries per minute from the requests quota, times 0.8: `POST /consultas` 0.066/s, burst 4; live, 12 at once gave 5 admitted and 7 × 429 (`capacidad.md` §2) | measured 2026-12-05 |
| Application inference profiles and cost attribution | `ia/config.py` `PERFILES_DE_APLICACION`, `semana19-ia`, the `componente` tag | #333, #335, #339, #348 | Spans, EMF and Cost Explorer by `componente` agree at 0.0985182 USD for 4 tasks (`atribucion.md` §4) | measured 2026-11-24 |
| EMF metrics and their cost | `agente/metricas.py` | #333, #375 | 8 custom metrics, then 10 with the route dimension, inside CloudWatch's 10 free; a test holds the count (`test_emf_holds_ten_custom_metrics`) | measured 2026-11-24 |
| The dashboard and the alarms | `infra/cdk/tablero.py`, `semana19-control` | #439, #441, #443, #444, #452 | 11 widgets and 4 alarms in 10 alarm metrics; firing test 4 of 4 with 8 emails, ≤ 0.006 USD; in the optimized run only the tokens alarm fired, as predicted (`tablero.md` §4, `optimizado.md` §5) | measured 2026-12-09 |
| What the traces cost | `agente/otlp.py`, `semana-20/trazas/en_vivo.py` | #430, #433, #435, #442 | One question: 25,258 bytes of spans, under 0.0001 USD; X-Ray 0.000000 in Cost Explorer (`trazas.md` §6, §8) | measured 2026-12-07 |
| The quotation, with its measured error | `costos/modelo.py` v1 to v4 | #357, #368, #449, #451, #456 | v3 −0.9% (activity 3) and −4.0% (activity 9) per query; v4 −3.0% per hour (`cotizacion.md`) | measured 2026-12-10 |

| Concept | Activity | Where the lab shows it | Evidence | Status |
|---|---|---|---|---|
| Model choice by cost per token against fixed cost per hour | 2 | `semana-19/costos/modelo.py` (per query and per hour, two profiles) | `resultados/cotizacion.md`, per query 0.0799 USD and per hour 0.0219 USD (lab, partial) | measured (partial: endpoints N) |
| Fixed cost versus variable cost (zero queries is only the fixed part) | 2 | `costos/modelo.py` and `tests/test_costos.py` (zero queries test) | `cotizacion.md`: 5.44 USD/month lab with 0 queries (partial) | measured |
| Tokens and model cost per task from the agent spans | 8 | `eval_aws.py` (costo) | 0.035544 USD and 26,647.4 tokens per task (19 tasks) | measured 2026-11-19 |
| Prompt caching on Converse needs a `cachePoint` | 8 | `agente/converse_adaptador.py` (cache tokens read, none sent) | 0 cache read and 0 cache write tokens on every task | fails (not used) |
| Application inference profiles, one per component, to split the model cost | week 20, 2 | `semana19-ia` stack (`AWS::Bedrock::ApplicationInferenceProfile`), `ia/config.py` `PERFILES_DE_APLICACION` | 3 profiles (`agente`, `juez`, `enriquecimiento`), each a copy of a system profile, tagged `proyecto`, `perfil` and `componente`; the agent Lambda called `semana19-agente` (`semana-20/resultados/atribucion.md` §1, §4) | measured 2026-11-24 |
| Cost allocation tags: they count only from activation, as daily totals per usage type | week 20, 2 | `componente` and `perfil` activated in Billing on 2026-11-24; one `GetCostAndUsage` | `componente=agente`: input 0.0763202 + output 0.022198 = 0.0985182 USD; the tag counted on its activation day (`semana-20/resultados/atribucion/cost_explorer.json`) | measured 2026-11-25 |
| Least privilege with application profiles: the role names its own profile, the boundary the account's `application-inference-profile/*` | week 20, 2 | `infra/cdk/app.py` (`ModeloDeHaikuPorConverse`, `ModeloDelAgenteDelLimite`) | `test_el_agente_llama_su_perfil_de_aplicacion_y_ningun_otro_modelo`; Access Analyzer: 0 security findings on the 50 documents (`atribucion.md` §2) | tested; measured 2026-11-24 |
| Cost and token metrics from the span's log line (EMF), with a written list of dimensions held to the free tier | week 20, 2 | `agente/metricas.py`, namespace `LegacyBridge` | 8 names × 1 model × 1 route = 8 custom metrics, within the 10 free; a test holds the count; no extra call from the Lambda (`atribucion.md` §3) | measured 2026-11-24 |
| The cost of a query three ways: spans, EMF and Cost Explorer by tag | week 20, 2 | `semana-20/atribucion/corrida.py` | 4 tasks: 0.0985182 USD in all three (0.0246296 per task); the stacks' 0.0817 USD of that day is per hour, not per query (`atribucion.md` §4) | measured 2026-11-25 |
| Where a cache point can go: the model's minimum per point, counted on the whole prefix | week 20, 3 | `semana-20/cache/medir.py`, ADR 0014 | the fixed prefix (tools and system) is 2,664 tokens, under Haiku 4.5's 4,096, so the point goes at the end of the history (`resultados/cache_medicion.json`) | measured 2026-11-25 |
| Cache TTL by the reuse pattern (5 minutes against 1 hour) | week 20, 3 | ADR 0014, `CACHE_TTL` | the calls of a query are seconds apart and no two queries share a prefix: 1 hour would cost 0.602 USD for the 20 tasks against 0.511 | decided 2026-11-25 |
| Caching saving predicted before the run, with the cross-region hit rate as scenarios | week 20, 3 | `costos/modelo.py` v3, `semana-20/cache/prediccion.py` | 45.0% (every call reads), 3.9% (1/3), −16.7% (none); break-even 0.27; real total within −0.9% of the central (`cotizacion.md`) | measured 2026-11-26 |
| Caching saving measured on the same tasks | week 20, 3 | `semana-20/cache/corrida.py` | 20 tasks: 0.927825 → 0.505822 USD (−45.5%), p95 −52.5%, 55 of 55 possible reads hit, success 17/20 against 16/20 (`semana-20/resultados/cache.md`) | measured 2026-11-26 |
| Cache tokens in the task budget, the span cost and EMF, at their prices | week 20, 3 | `agente/presupuesto.py`, `agente/handler.py` | read 0.1× and write 1.25× input; the test's hand case is 0.007744 USD and 6,240 equivalent tokens (`tests/test_agente_cache.py`) | tested |
| Latency effect of caching | week 20, 3 | the chat spans' durations (`cache_detalle.jsonl`) | no gain at 3,000 to 12,000-token prefixes: task latency over its calls 4.08 s against 4.11 s without the cache | measured 2026-11-26 |
| Model routing measured against one model with the cache, and rejected on cost: a cheap model first, escalation on a signal, never on a Guardrail intervention | week 20, 4 | ADR 0015, `agente/ruteo.py` (#375), `semana-20/ruteo/` | R1: 49% of the calls on Nova Lite, 29% on Haiku 4.5, 22% on Sonnet 4.6; 0.885288 USD against 0.505822 (+75%) for 16/20 against 17/20; `RUTEO` stays `off` (`semana-20/resultados/ruteo.md` §6) | measured 2026-11-28 |
| Batch inference at half the on-demand price: minimum 100 records, a 24 to 168-hour window, no tools, no prompt cache | week 20, 5 | ADR 0016, `semana-20/lote/costo.py` (prices by SKU) | 0.55 / 2.75 against 1.10 / 5.50 USD per 1M tokens (Haiku 4.5); the job was refused by the account, so its turnaround and real price are not measured | partial (price read; job not run) |
| Cost per record on demand, and batch projected from it | week 20, 5 | `lote/on_demand.py` | 101 of 101, 0 failures, 0 retries, median latency 1.75 s; 0.002086 USD per record measured; batch 0.001043 (S) (`semana-19/resultados/cotizacion.md`) | measured 2026-11-29 (on demand) |
| Prediction before the run and its error; the bound used for the caps | week 20, 5 | `lote/prediccion.py`; caps in `correr.py`, `on_demand.py`, `juez.py` | on demand −18.6%, within ±20%; the input was 3.64 characters per token against activity 3's 2.70 to 3.57, and the cap's bound (2.0) held | measured 2026-11-29 |
| Where batch fits and where it does not (the interactive loop) | week 20, 5 | `semana-20/resultados/batch.md` §6 | enrichment, offline answers, nightly reports: yes; the agent loop and approvals: no | documented |
| Quota burndown: cache reads do not count against tokens per minute, output counts 5 times; which quota binds | week 20, 6 | `semana-20/capacidad/limites.py`, `resultados/capacidad/cuotas.json` | at the cache run's p95 (10.1 calls, 34,035.3 quota tokens per query) the 50 requests per minute bind: 4.9505 queries per minute against 146.9063 (`capacidad.md` §1, §2) | read 2026-12-02 |
| Throttling per route derived from the binding quota, with a margin | week 20, 6 | ADR 0017, `spike/perfiles.json` (`capacidad`) | `POST /consultas` 0.066/s, burst 4; live: 12 at once, 5 admitted, 7 answered 429, 0 tokens (`capacidad.md` §2) | measured 2026-12-05 |
| On demand, cross-region and the Reserved tier priced at three volumes, with the break-even | week 20, 6 | `semana-20/capacidad/aprovisionado.py` (prices by SKU) | on demand wins at 10, 100 and 1,000 queries a day; on an 8 h day no reservation pays back; over 24 h, 10,454 (3 months) or 12,284 (1 month) a day; no model units for Haiku 4.5 (`capacidad.md` §7) | priced 2026-12-02; nothing bought |
| Tracing by the cheapest path that keeps the schema: the lab's OTLP exporter with SigV4 against the ADOT Lambda layer | week 20, 7 | ADR 0019, `agente/otlp.py` | no layer (15,123,684 bytes in us-east-1), no new dependency, the week 17 locked attributes only (`semana-20/resultados/trazas.md` §2) | decided 2026-12-06; measured 2026-12-07 |
| What a trace costs with Transaction Search: spans per GB, indexing per span beyond the free 1% | week 20, 7 | `trazas/en_vivo.py` (`bytes_por_span`), Price List SKUs | one question: 26 span entries, 25,258 bytes → 0.0000088 USD ingested, at most 0.0000195 USD indexed at 100% (`trazas.md` §6) | priced 2026-12-07 |
| Per-task token budget calibrated per model | 8 | `agente/construccion.py` (week 17's 46,000 tokens, Haiku 5.5) | 5 of 20 tasks stopped by it on Haiku 4.5 | fails |
| Real cost per query from the bill, reconciled with the spans (other activities' runs on the same UTC day set apart) | 8 | `eval/costo_real.py` | `resultados/costo_real.md`: 0.030913 USD per task for the model alone, 0.038562 USD with every per-query line (upper bound), 57 tasks; the Haiku line minus activity 7's runs equals the spans to the cent | measured 2026-11-21 |
| Quotation error and the model's correction, both versions kept | 8 | `costos/modelo.py --version v1/v2` | `cotizacion.md`: v1 −61.3% per query (model part), v2 −0.1%; per hour −10.3% (lab), prod n/a | measured 2026-11-21 |
| Fixed per hour against per query, from the bill | 8 | `costo_real.FIJOS`, `FUERA` | 0.037562 USD per hour over 26.004 h; VPC above the model (3 interface endpoints, not 2), RDS below (cause not verified) | measured 2026-11-21 |
| Real cost per query from Cost Explorer by the `proyecto` tag, against activity 2's model | 8 | `eval/costo_real.py` | `costo_real.md` (the row above: 0.030913 USD per task for the model, 0.038562 USD upper bound) | measured 2026-11-21 |
| A cost-per-query dashboard from the application's own metrics (EMF) and the services' metrics, in IaC | week 20, 8 | `semana-19/infra/cdk/tablero.py`, `semana19-control` (#439, #441) | 11 widgets: cost p50/p95 and per hour, tokens by kind, cache hit ratio, calls by model and route, success, latency, throttling, budget (`semana-20/resultados/tablero.md` §2) | measured 2026-12-08 |
| Alarms on cost per query, spend per hour, throttling and tokens per query, notified by SNS on a customer managed key | week 20, 8 | `tablero.alarmas`, ADR 0020 | 4 alarms, 10 alarm metrics (the free tier); thresholds from the per-task budget and activity 3's p95 (`tablero.md` §3) | measured 2026-12-08 |
| Monitoring inside the free tier: alarm metrics counted, a static threshold where anomaly detection would cost 3 alarm metrics, a dashboard `SEARCH` limited with `SORT(…, N)` | week 20, 8 | `tablero.metricas_de_alarma`, `series_de_la_busqueda` (#443) | ≤ 0.006 USD for the live test; the bare `SEARCH`es returned 14 and 6 series, limited to 3 and 1 (`tablero.md` §2, §6) | measured 2026-12-08 |
| Every adopted optimization at once on the same tasks, the saving split exactly into its levers (cache, routing, the rest) | week 20, 9 | `semana-20/optimizado/corrida.py` (`comparar`), ADR 0021 §4 | 20 tasks: 0.927825 → 0.490253 USD (−47.2%): cache 0.321359, routing 0, the rest (run-to-run variance) 0.116213; 54 of 54 possible cache reads hit (`semana-20/resultados/optimizado.md` §4) | measured 2026-12-09 |
| A quotation checked against the bill per query and per hour, with the fixed lines counted from the synthesized stack (v4) | week 20, 9 | `costos/modelo.py` v3 and v4, `optimizado/corrida.py --cost-explorer` | v3 −4.0% per query (20 tasks), v4 −3.0% per hour on the lines it counts; Cost Explorer 0.546109 USD for the agent, the spans' figure (`optimizado.md` §7, `cotizacion.md`) | measured 2026-12-10 |
| Monthly quote with the optimizations at three client volumes, and a per-query line measured for free from CloudTrail (KMS requests) | week 20, 9 | `optimizado_prediccion.json` (`por_mes`), CloudTrail `LookupEvents` | prod 37.69, 106.70 and 796.76 USD a month at 10, 100 and 1,000 queries a day (partial: Multi-AZ and the Guardrail N); KMS at most 120 requests, 0.00036 USD per query, within the free tier (`optimizado.md` §6, §8) | measured 2026-12-10 |

## D5: Testing, validation and troubleshooting (11%)

23 concepts (13 from week 19, 3 from week 20's activity 7, 2 from its activity 8, 2 from its activity 9, 3 from its
activity 10).

| Concept | Activity | Where the lab shows it | Evidence | Status |
|---|---|---|---|---|
| Evaluation against the deployed endpoint: public API, real Cognito tokens, execution-based verifier, Wilson 95% CI per language | 8 | `eval/eval_aws.py` | `resultados/eval_aws.md`: 9/20, CI [0.258, 0.658]; es 7/10, en 2/10 | measured 2026-11-19 |
| Regression rule against a baseline (week 10's threshold, week 17 local 20/20) | 8 | `eval_aws.comparar` | `eval_aws.md`: regression yes in es, en and total | measured 2026-11-19 |
| Trajectory graders on the deployed agent's spans (week 17) | 8 | `eval_aws.py` with week 17's graders | 17 graded, 7 OK, mean score 0.923; failing: pasos (9), recall_herramientas (1) | measured 2026-11-19 |
| Cold and warm latency reported apart (Lambda REPORT lines) | 8 | `eval_aws.py` | cold n = 1, 49.95 s; warm n = 17, p50 23.52 s, p95 30.13 s | measured 2026-11-19 |
| Diagnosis from the run's evidence: missing tools in the port (run 1), a per-task budget the deployed model outgrows (run 3) | 8 | `crudo_eval_descartada_1.json`, `crudo_eval.json` | `eval_aws.md` "Analysis": 5 tasks ended `presupuesto_tarea` at 36,797–42,692 tokens | measured 2026-11-19 |
| Hard caps in the eval script; aborted tasks reported as such | 8 | `TOPE_USD`, `TOPE_TOKENS`, `tope_con_lo_previo` | 3 tasks `no_corrida` / `tope_del_script` in the official run | measured 2026-11-19 |
| Human approval end to end (wait, 403 for the analyst, approval, writer role, expiry) | 8 | `eval/aprobacion_e2e.py` | `eval_aws/aprobacion_e2e.json`: every check passed, 0.023269 USD | measured 2026-11-19 |
| Bedrock model evaluation job, LLM as a judge with built-in metrics on precomputed answers (task type `General`) | 8 | `eval/juez_bedrock.py` | `eval_aws/juez_bedrock.json`: Nova Pro, 17 tasks judged, Completed in 543 s | measured 2026-11-19 |
| Where an LLM judge is and is not enough for SQL answers: agreement, kappa, false passes and false fails | 8 | `eval/comparar_jueces.py` | agreement 0.8, kappa 0.5946 (n = 15); false fails s03-es, s03-en (incomplete context); false pass c02-en | measured 2026-11-19 |
| IaC tests in CI with no AWS: synth of every stack, cdk-nag, checkov, gitleaks, no skipped test | 10 | `.github/workflows/eval-semana-19.yml` (jobs `sin-aws`, `spike-iac`) | #318: 707 tests in `sin-aws` and 226 in `spike-iac` passed, 0 skipped; `supresiones.py` verdict ok | measured 2026-11-23 |
| Offline IAM policy linting in CI, every finding classified with its reason | 10 | `seguridad/parliament_offline.py` (#318) | `resultados/seguridad/parliament.json`: 50 policies per profile, 150 findings, 0 unclassified | measured 2026-11-23 |
| A test that the architecture diagram matches the synthesized resources, both ways | 10 | `tests/test_diagrama_vs_stack.py` (#318) | 22 nodes mapped, every component type drawn or listed with a reason; checked by mutation | measured 2026-11-23 |
| Test coverage reported in CI | 10 | `sin-aws` with pytest-cov 7.1.0 | #318: total 53%, `costos/modelo.py` 82% | measured 2026-11-23 |
| One trace per query across an asynchronous hop, its parentage tested offline with a stubbed exporter and judged live | week 20, 7 | `semana-19/tests/test_trazas_e2e.py`, `trazas/en_vivo.py` (`juzgar_traza`) | live: 1 root, the questions Lambda, the asynchronous hop, the agent loop and the tools Lambda in one trace; the gateway's hop an orphan; Step Functions got the header but sent no segment (`semana-20/resultados/trazas.md` §3) | measured 2026-12-07 |
| Reading traces back when Transaction Search is on (`StartTraceRetrieval`, `ListRetrievedTraces`, W3C IDs) and drawing one | week 20, 7 | `trazas/en_vivo.py` (`recuperar`, `por_id`), `trazas/svg.py` | the proposal's trace retrieved, redacted and drawn (`trazas/ejemplo_traza.svg`) | measured 2026-12-07 |
| Cold starts per function from the trace, and no content in any span | week 20, 7 | `juzgar_traza` (`inicios_ms`, `sin_contenido`) | Init 150.1, 97.8 and 689.0 ms (questions, agent, tools in the VPC); `sin_contenido: true` (`trazas.md` §4, §5) | measured 2026-12-07 |
| Firing test of every alarm with synthetic data: one `PutMetricData` and one `SetAlarmState`, then ALARM, the email and the return to OK read from the alarm history | week 20, 8 | `semana-20/tablero/disparo.py` (#440) | 4 of 4 to ALARM and back to OK, 8 notifications, 0 failed, 8 emails (`tablero.md` §4) | measured 2026-12-08 |
| A test that the dashboard and the alarms name only metrics the code emits, and a count that refuses a `SEARCH` without its limit | week 20, 8 | `semana-19/tests/test_tablero.py` (`fuera_del_codigo`, `series_de_la_busqueda`) | 5 negative cases for the metrics, 4 for the `SEARCH`; checked by mutation | measured 2026-12-08 |
| Predictions committed before a live run, the alarms included, and checked after it from the alarm history | week 20, 9 | ADR 0021 §3 and §6, `optimizado_prediccion.json` (#451) | the 20-task total −4.0% against the prediction; 3 of 3 alarm predictions held: only the tokens alarm fired (c02-en, 97,690 tokens), ALARM to OK in 8 minutes (`optimizado.md` §5) | measured 2026-12-09 |
| Fail closed before a paid run: the deployed configuration and code checked against the repository; a deploy race diagnosed from the stack events and pinned by a test | week 20, 9 | `optimizado/corrida.py` (`exigir`, the zip check), #455 (`test_en_control_cada_rol_espera_a_que_exista_su_limite`) | the run sent nothing until the agent's variables and every `agente/*.py` matched; control's rollback (a role created before its boundary policy, 404) fixed with an explicit dependency (`optimizado.md` §1) | measured 2026-12-09 |
| CI for the optimizations: each property the plan lists is tested on every PR with no AWS, and a change to any file a test reads runs it | week 20, 10 | `.github/workflows/eval-semana-20.yml`, `semana-20/tests/test_ci.py` (#457) | 630 tests in `semana-20/tests` (95% coverage), 323 of week 20's tests in week 19's code, 291 stack tests; every stack synthesized in lab and prod with cdk-nag at 0 non-compliant; `test_ci.py` failed 24 times on the old workflows, including the #439 case (an ADR alone skipped the tests that read it) | measured 2026-12-10 |
| Tests of cost properties: the dashboard and the alarms against the metrics the code emits, and the alarms fired with synthetic data | week 20, 8 and 10 | `semana-19/tests/test_tablero.py` (#439), `semana-20/tablero/disparo.py` (#440) | a dashboard or alarm naming a metric the code does not emit fails (5 negative cases); 4 of 4 alarms to ALARM and back to OK, 8 notifications, 0 failed (`tablero.md` §4) | measured 2026-12-08 |
| The regression rule applied to each optimization, against the baseline it must not lose to | week 20, 1 to 9 | week 10's rule (`eval_aws.regla_semana10`) in each run's comparison file | caching: against week 17, regression as before; R1 against the cache run: no regression (rejected on cost); the optimized run against the corrected run and activity 3: no regression (`semana-20/README.md`, "Week 10's rule against each baseline") | measured 2026-12-09 |

## Gaps: what the exam guide asks and weeks 19 and 20 did not show

Read against the exam guide's task statements (domain pages linked above) on 2026-11-23, and updated at the close of
week 20 (2026-12-10). This is the seed of weeks 23 and 24; the weeks that already plan an item are named.

**D4 and D5 after week 20.** Shown: caching, routing (measured and rejected), batch (on demand), provisioned
throughput (priced), throttling, cost attribution, the dashboard and the alarms, tracing, and the quotation with its
error. Still not shown:

| Task | What weeks 19 and 20 did not show | Why | Where it may come |
|---|---|---|---|
| 4.1.4 | Semantic caching (reuse of answers to similar questions) | Only prompt caching was built; a semantic cache needs its own design for tenant isolation (T3.7) | weeks 23–24 |
| 1.2.2, 2.4.4 | Bedrock Intelligent Prompt Routing, running | Documented and not built: a router takes exactly two models of one family and none holds Haiku 4.5 or a newer Claude, so it would be a model swap, not a router (`ruteo.md` §4) | weeks 23–24 (study) |
| 2.2.1, 4.1.3 | A batch inference job, run and measured | AWS refused it for the account (`batch.md` §4.3) | not reachable in this account |
| 4.2.3 | Provisioned throughput or a Reserved tier, bought and measured | Priced only: on demand wins at every volume of the lab and the client (`capacidad.md` §7) | not planned (cost) |
| 4.3.2 | Bedrock model invocation logging | The spans and EMF carry the tokens and the cost; invocation logging was not turned on | weeks 23–24 |
| 4.3.1 | The budget's forecast on the dashboard, seen working | The widget was deployed but never loaded (`tablero.md` §7, bullet 8) | the next deploy |
| 5.1.2, 5.1.3 | A/B and canary tests of configurations; user feedback | Each optimization was compared run against run on the same 20 tasks, not live traffic | weeks 23–24 |
| 2.4.3, 5.2.5 | A trace through the gateway and Step Functions | The gateway publishes no span and Step Functions sends no segment (`trazas.md` §3) | week 21 or weeks 23–24 |

**The earlier list**, with week 20's progress:

| Task | What week 19 did not show | Where it may come |
|---|---|---|
| 1.2.2, 2.4.4, 2.2.3 | Switching models without code changes, model routing and cascading: the model is one constant (`ia/config.py`). Week 20 added `RUTEO` and measured the in-house router (rejected); partly closed | week 20 (done: routing measured), weeks 23–24 (Intelligent Prompt Routing) |
| 1.2.4 | Custom models: fine-tuning, adapters, a model registry, rollback | weeks 23–24 (study) |
| 1.3.1, 1.3.2 | Data quality pipelines (Glue Data Quality) and multimodal inputs | weeks 23–24 |
| 1.4.3, 1.4.5, 1.5.4, 1.5.5 | Vector index tuning, keeping the KB current, hybrid search with reranking, query expansion. The KB is on the request path since week 20 (H2, D2 above); the rest is not shown | weeks 23–24 |
| 1.6.2, 1.6.6, 2.1.1 | Conversational memory and Prompt Flows; agent frameworks with memory (Strands, Agent Squad) | weeks 23–24 |
| 2.2.1, 4.1.3, 4.2.3 | Batch inference was built and its on-demand side measured in week 20's activity 5; the job itself was refused by the account. Capacity and provisioned throughput are priced and planned in activity 6 (D4 above); nothing bought | not reachable in this account (the batch job) |
| 2.3.5 | CI/CD with CodePipeline and CodeBuild: the lab's CI is GitHub Actions | weeks 23–24 |
| 2.4.2, 2.5.1 | Streaming responses: the API is asynchronous with polling (ADR 0007) | weeks 23–24 |
| 2.4.3, 2.5.6, 5.2.5 | X-Ray tracing: spans go to CloudWatch Logs only. Week 20 sent them to X-Ray: one question is one trace across four hops (`trazas.md`); partly closed (the gateway and Step Functions hops) | week 20 (done, partly) |
| 3.2.2, 3.2.3 | PII detection and masking (Comprehend, Macie, Guardrail sensitive information filters) | week 21 (red teaming) or weeks 23–24 |
| 3.3.1, 3.4.2 | Model cards, lineage, fairness metrics | weeks 23–24 |
| 4.1.4 | Semantic caching. Prompt caching is shown since week 20, activity 3 (D4 above); partly closed | weeks 23–24 |
| 4.3.1, 4.3.2 | Dashboards and GenAI KPIs, Bedrock model invocation logging. Week 20 built the cost-per-query dashboard and its alarms (`tablero.md`); invocation logging is still not shown | week 20 (done: the dashboard), weeks 23–24 (invocation logging) |
| 5.1.2, 5.1.3 | A/B and canary tests of configurations; user feedback | weeks 23–24 |
| 5.1.7 | Bedrock Agents evaluation: Bedrock Agents refused new agents in this account (activity 7) | not reachable in this account |

