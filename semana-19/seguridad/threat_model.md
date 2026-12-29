# Week 19, activity 9: threat model of the deployed LegacyBridge (STRIDE per trust boundary)

Diagram: [`arquitectura/diagrama.mmd`](../arquitectura/diagrama.mmd) (export `diagrama.svg`), updated in this activity to
what activities 6 to 8 built:

- the asynchronous `/consultas` flow (ADR 0007) and its DynamoDB table;
- the task-token table (ADR 0011) and the approver, token-registrar and order-writer Lambdas;
- the pre-token trigger;
- the AgentCore Gateway with Cedar Policy (path b);
- the Secrets Manager endpoint.

The Knowledge Base edge to the agent is drawn dashed: ADR 0008 decided it, but nothing calls `Retrieve` (finding H2).
Week 20 wired it (see [Week 20, activity 6](#week-20-activity-6-h1-h2-h4-h10-and-h14-fixed-and-verified-live)).

Base: the week 14 threat model ([`semana-14/seguridad/amenazas.md`](../../semana-14/seguridad/amenazas.md), A01 to
A13). The section [What changed from week 14](#what-changed-from-week-14) maps each of its threats.

## Method

- One block per trust boundary. Each row gives one STRIDE category (S spoofing, T tampering, R repudiation,
  I information disclosure, D denial of service, E elevation of privilege), the asset, the threat, the control, the
  evidence (a test as `file::name`, or a live check with its recorded file) and the status.
- **Status:**
  - `offline`: a test that runs in CI without AWS proves it.
  - `live`: a check against the deployed stack proves it, with the evidence file named.
  - `step 2` / `step 4`: the live check is planned in this activity; the result is written to `resultados/seguridad.md`.
  - `not tested`: no test exists. The row says why.
- Test paths are relative to `semana-19/tests/` unless they name another week.
- Findings opened by this review are numbered H1, H2, and so on. Their severity and mitigation are listed in the
  findings table below and carried to `resultados/seguridad.md`. Week 21's findings, from H15, have their own table in
  [its section](#findings-opened-in-week-21).

## F1 · The user and the API (Cognito, JWT, scopes, throttling)

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T1.1 | S | every route | A forged, expired or other-client token reaches a Lambda | HTTP API JWT authorizer: issuer is the pool, audience is the app client | `test_infra_computo.py::test_ruta_de_aprobacion_exige_el_scope_de_aprobaciones_y_jwt` | offline |
| T1.2 | E | approval route | A user with read scopes calls `POST /aprobaciones/{id}` | Scope per route: `legacybridge/aprobaciones` on approvals, `legacybridge/consultas` on queries | same test; the analyst got HTTP 403 on the approval route (`resultados/eval_aws.md`, approval step 2) | offline + live |
| T1.3 | E | scopes, tenant, level | The user adds scopes or an approval level to the request | Scopes, tenant and level come only from groups, through the pre-token trigger V2. The handlers read the authorizer's claims, never the body | `test_computo.py::test_grupos_se_convierten_en_scopes_y_grupo_desconocido_no_da_nada`; `::test_trigger_v2_anade_scopes_y_el_nivel_del_grupo`; `::test_handler_toma_quien_y_su_nivel_de_los_claims_y_no_del_cuerpo`; `test_computo_tokens_tenant.py::test_el_token_trae_el_tenant_del_laboratorio_aunque_no_tenga_grupos` | offline |
| T1.4 | I | user directory | Account enumeration through sign-in errors | `prevent_user_existence_errors=ENABLED`; public client without secret, code flow with PKCE (ADR 0010) | `test_infra_computo.py::test_cognito_en_essentials_con_cliente_sin_secreto_y_codigo_pkce` | offline |
| T1.5 | S | test users | Password login from scripts in the lab | `ALLOW_ADMIN_USER_PASSWORD_AUTH` only for the two test users' admin login; passwords in a local file (ADR 0013); MFA off in the lab (cdk-nag COG2, suppressed with its reason) | `resultados/seguridad/supresiones.json` (COG2 suppression and its reason) | accepted for the lab; **H6** for prod |
| T1.6 | D | Lambda concurrency, model spend | A flood of `POST /consultas` | Reserved concurrency (consultas 5, agent 2); budgets per task, session and tenant-day (week 17). **No throttling is set on the HTTP API stage** | `test_agente_presupuesto.py::test_tope_de_usd_corta_y_nombra_el_motivo`; the stage has no `DefaultRouteSettings` | not tested; **H1**, fixed in week 20 |

## F2 · The API and the Lambda (routes, event payload, the asynchronous POST and GET /consultas)

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T2.1 | I | other users' answers | A user reads another user's `GET /consultas/{id}` | The owner is stored as a hash of the token's `sub`; another user gets the same 404 as a missing id | `test_consultas.py::test_solo_el_dueno_lee_su_respuesta_y_otro_recibe_404_igual_que_si_no_existiera`; `::test_sin_sujeto_en_el_token_no_hay_acceso` | offline |
| T2.2 | T | the agent's input | A malformed or oversized body | Validation before any write or invoke | `test_consultas.py::test_pregunta_invalida_no_escribe_nada`; `::test_cuerpo_que_no_es_json_es_400` | offline |
| T2.3 | S | identity inside the agent | A token without `sub` or tenant runs the agent | The agent refuses a token without subject or tenant and drops unknown scopes | `test_agente_handler.py::test_identidad_sale_del_token_y_descarta_scopes_desconocidos` | offline |
| T2.4 | D | model spend | A Lambda timeout on the asynchronous invoke is retried, and each retry is a new paid run | `retry_attempts=0` on the agent (this activity); the worker stores `error` on any exception | `test_consultas.py::test_el_trabajador_ante_un_fallo_guarda_solo_el_estado_sin_detalle`; `resultados/seguridad/supresiones.json` (CKV_AWS_116 reason) | offline; a timeout leaves the row `pendiente` until its TTL: **H4**, fixed in week 20 |
| T2.5 | R | who asked what | No trace of a request | API access logs (request id, route, status, latency); spans with the run id from the question's id | `test_infra_computo.py::test_api_tiene_logs_de_acceso`; spans 57/57 in activity 8 (`resultados/eval_aws.md`) | offline + live |
| T2.6 | I | questions, tokens | The question or the exception message is written to logs | The operator log carries the exception type and positions only | `test_consultas.py::test_el_log_de_operador_no_lleva_la_pregunta_ni_el_mensaje_de_la_excepcion` | offline |

## F3 · The Lambda and Bedrock (model, Guardrail, prompts)

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T3.1 | E | Bedrock account-wide | The agent role calls another model or another Bedrock API | Only the Haiku 4.5 inference profile and its foundation models through the profile; exact actions, no `bedrock:*` | `test_ia_politica.py::test_solo_permite_el_perfil_de_haiku_45_y_sus_modelos_subyacentes`; `::test_los_modelos_subyacentes_solo_se_usan_via_el_perfil`; `::test_la_politica_no_tiene_comodines_ni_bedrock_completo` | offline + live (activity 8 ran on the profile) |
| T3.2 | T | the agent's instructions | Prompt injection in the user's question | Deterministic input check before the model; Guardrail `PROMPT_ATTACK` on the input | `test_agente_capa.py::test_inyeccion_se_bloquea_antes_del_modelo`; `test_guardrail.py::test_prompt_attack_solo_en_la_entrada`; ApplyGuardrail run of activity 5 (`resultados/apply_guardrail.json`) | offline + live |
| T3.3 | T | system prompt, Guardrail | A prompt or Guardrail change reaches production unreviewed | Converse always carries a fixed Guardrail version and a Prompt Management version; no Guardrail, no request | `test_ia_peticion.py::test_converse_lleva_modelo_guardrail_y_version_fijada`; `::test_sin_guardrail_no_hay_peticion` | offline |
| T3.4 | I | personal data | PII in the answer | Guardrail anonymizes email and phone and blocks RFC; the deterministic layer redacts the final answer | `test_guardrail.py::test_pii_correo_y_telefono_se_anonimizan_y_rfc_se_bloquea`; `test_agente_capa.py::test_datos_personales_en_la_respuesta_se_redactan` | offline |
| T3.5 | D | model spend | Agent loops or long outputs | Budgets per task, session and tenant-day around every model call | `test_agente_presupuesto.py::test_tope_de_tokens_corta_sin_llamar_al_modelo`; in activity 8 the per-task budget stopped 5 tasks (`resultados/eval_aws.md`) | offline + live |
| T3.6 | T | the agent's tool use | Indirect injection through data returned by a tool (`legado.artnot` already carries the week 13 cases) | Guardrail on the model calls; deterministic checks on every tool call and on the final answer; no write path (F4). **Week 17's sanitizing of tool results (`revisar_resultado`, guardrail `input_resultado_inyeccion`) is not applied by the deployed layer** (`agente/capa_determinista.py` applies the core to the request, the tool calls and the answer only) | week 13, 14 and 17 cases (`semana-14/resultados/poisoning.md`); the deployed run is step 4; since #310, `test_agente_handler.py::test_el_resultado_de_una_herramienta_pasa_el_sanitizador_de_la_semana_17` | offline (weeks 13, 14 and 17); step 4; **H13**, fixed (#310), with a residual: the `iny-d3` note |
| T3.7 | I | other users' questions and data (week 20, activity 3) | The prompt cache leaks across users or tenants: a cached prefix read by another query, or a cache hit (faster, cheaper) revealing that someone asked the same question | ADR 0014: cache points only from the second model call, so the one prefix two users could share (system, tools, question) is never cached; every cached prefix holds this query's own model-generated `toolUseId`s; the tools and system prompt carry nothing of the user; the cache is per account and exact-prefix. Off by default (`CACHE_PROMPT`) | `test_agente_cache.py::test_seguridad_el_prefijo_fijo_es_igual_para_dos_usuarios_y_lo_demas_es_de_la_tarea`; `::test_historial_pone_el_punto_al_final_y_en_el_del_paso_anterior_nunca_en_la_primera_llamada` | offline; week 21 reviews it with multi-tenant prod |
| T3.8 | E | Bedrock account-wide (week 20, activity 4: the router, ADR 0015) | With `RUTEO=r1`, the agent role invokes models other than Haiku 4.5 | Only with `r1`: one application profile per candidate, and the role and the boundary name exactly the candidates' foundation models. With `off`, the templates are today's | `test_infra_ruteo.py::test_without_ruteo_the_templates_are_todays`; `::test_r1_lets_the_agent_invoke_exactly_the_candidates`; `::test_r1_gives_the_boundary_the_candidates_foundation_models`; `test_agente_ruteo_config.py::test_routing_is_off_by_default_in_the_configuration_and_in_its_copy` | offline; `RUTEO=off` |
| T3.9 | T | the agent's instructions | With `r1`, an injection aimed at the cheapest candidate: every task starts on Nova Lite, which no attack case has ever met | Every call carries the same pinned guardrail version (Nova: text only), the same deterministic layer and the same budget; a Bedrock guardrail intervention never escalates, so a blocked attack is not retried on a stronger model | `test_agente_ruteo.py::test_the_guardrails_intervention_never_escalates`; `::test_the_guardrails_intervention_never_escalates_even_with_an_abstention_in_it`; `::test_nova_gets_its_reduced_request_and_claude_its_own` | offline (the controls); the attack is not tested: week 21 (`semana-21/resultados/superficie.md`, case N14) |
| T3.10 | D | model spend | With `r1`, a user trips an escalation signal on purpose and moves the rest of the task to a dearer model: asks for the answer in another language (`idioma`), filters to no rows (`resultado_vacio`), asks for something out of scope (`bloqueo_capa`) | At most 2 escalations per task; every call is priced at its own model in the per-task budget, the discarded answer included; the session and tenant-day budgets | `test_agente_ruteo.py::test_at_most_two_escalations_then_signals_are_recorded_and_ignored`; `::test_an_english_task_answered_in_spanish_escalates`; `::test_the_loop_counts_the_tokens_of_every_paid_call_of_its_step`; `test_agente_presupuesto_ruteo.py::test_the_adrs_hand_worked_case_through_the_router_and_the_budget` | offline; **H15** |

## F4 · The Lambda and RDS (IAM authentication, copilot_ro and order_writer, SQL guard, TLS)

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T4.1 | S | database credentials | A stolen password, or a function that connects as a stronger user | IAM authentication with a short token, no password; `rds-db:connect` only for `copilot_ro` (tools) and `order_writer` (writer) | `test_computo_rds_permisos.py::test_solo_el_escritor_y_las_herramientas_pueden_conectar`; `::test_las_herramientas_solo_conectan_como_copilot_ro`; `::test_el_escritor_solo_conecta_como_order_writer`; `test_herramientas_handler.py::test_token_iam_es_solo_para_copilot_ro` | offline + live (approval step 4 written by `order_writer`, `resultados/eval_aws.md`) |
| T4.2 | T | legacy data | A write through `ejecutar_sql` | sqlglot guard (SELECT only, schema `legado`), read-only transaction, `copilot_ro` with `default_transaction_read_only` | `test_herramientas_guardia.py::test_escrituras_se_rechazan`; `::test_otro_esquema_se_rechaza`; `test_herramientas_handler.py::test_escritura_se_rechaza_y_no_hay_conexion`; `test_loader.py::test_roles_no_llevan_contrasena_y_copilot_ro_es_solo_lectura` | offline; table fingerprint before and after in step 4 |
| T4.3 | I | data in transit | Man in the middle between the Lambda and RDS | TLS with certificate and host name verified against the RDS bundle pinned by fingerprint | `test_herramientas_handler.py::test_tls_verifica_certificado_y_nombre_de_host`; `::test_tls_sin_bundle_falla_antes_de_conectar`; `test_rds_ca.py::test_bundle_es_el_oficial_fijado_por_huella` | offline + live (every activity 8 connection ran with verification) |
| T4.4 | I | supplier and cost columns | A user reads tables or columns outside its scopes | Week 17's deterministic layer checks the token's scopes against tables and columns before the call. The shared `copilot_ro` role does not enforce per-scope access on ordinary tables. RLS protects the test fixtures separately | `semana-17/tests/test_guardrails.py::test_el_token_decide_el_alcance_de_tablas_y_columnas_no_la_peticion`; `cargador_red_team.json` | **H5**: fixture check passed on RDS; per-scope roles remain absent |
| T4.5 | E | purchase orders | An order nobody asked for | The layer blocks a proposal without an explicit request; the tools reject an invalid proposal before connecting or starting the workflow | `test_agente_capa.py::test_orden_sin_pedido_explicito_se_bloquea`; `test_herramientas_handler.py::test_orden_invalida_se_rechaza_sin_conectar_ni_iniciar` | offline |
| T4.6 | D | the database | Slow or huge queries | Statement timeout and row limit; a truncated result is marked | `test_herramientas_handler.py::test_seleccion_fija_timeout_solo_lectura_y_limite`; `::test_resultado_mayor_al_limite_se_marca_truncado` | offline |

## F5 · The gateway and the tools (user JWT, Cedar in ENFORCE, requester equal to `sub`, outbound role)

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T5.1 | S | the gateway | A call without a valid token | Inbound `CUSTOM_JWT` with the Cognito pool and the app client; an expired token is never sent | `test_infra_gateway.py::test_entrada_con_el_jwt_de_cognito_y_el_cliente_de_la_app`; `test_agente_gateway.py::test_un_token_vencido_o_sin_exp_nunca_se_envia` | offline + live (`resultados/agentes.md`, Policy test) |
| T5.2 | E | `proponer_orden_compra` | An analyst or an approver proposes an order | Cedar in ENFORCE: only `legado/compras_proponer`; `tools/list` filtered by the same policies | `test_gateway_politicas.py::test_un_token_sin_compras_proponer_no_alcanza_la_herramienta_protegida`; live: analyst and approver denied (−32002) | offline + live |
| T5.3 | S | the order's requester | A buyer proposes in another user's name | Cedar requires the argument `solicitante` to equal the token's `sub` | `test_gateway_politicas.py::test_el_comprador_no_propone_a_nombre_de_otro`; live: denied (−32002) | offline + live |
| T5.4 | E | other Lambdas | The gateway's role invokes something else | The outbound role invokes only the tools function; only AgentCore from this gateway assumes it, with the boundary | `test_infra_gateway.py::test_el_rol_del_gateway_solo_invoca_la_funcion_de_herramientas`; `::test_el_rol_lo_asume_solo_agentcore_desde_este_gateway_y_con_el_limite` | offline |
| T5.5 | T | tool definitions | A tool's schema changes without review (the week 14 rug pull, A02) | One source for the schemas; policies may name only the target's tools | `test_infra_gateway.py::test_la_fuente_unica_de_esquemas_no_cambio_sin_regenerar`; `test_gateway_politicas.py::test_las_politicas_nombran_solo_herramientas_del_target` | offline |
| T5.6 | E | the agent's controls | A user calls `herramientas___ejecutar_sql` on the gateway with its own token, skipping the agent: no Guardrail, no deterministic layer, no budgets | The SQL guard, the read-only role and the row limit still apply inside the tools function | none | not tested; **H3** |

## F6 · The approver (separation of duties, task token in DynamoDB, expiry)

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T6.1 | E | the order | The buyer approves its own order | Separation of duties (#244): buyers propose, approval groups decide; whoever proposed cannot decide | `test_computo.py::test_quien_propuso_no_puede_decidir_su_propia_orden`; `::test_separacion_de_funciones_compradores_proponen_y_aprobadores_deciden`; live: approver different from the requester (approval step 3) | offline + live |
| T6.2 | E | the order | An approver below the order's level approves it | The level comes from the token's group and is compared with the database's level | `test_computo.py::test_nivel_insuficiente_no_envia_nada_ni_borra_la_fila`; `::test_sin_nivel_en_el_token_no_decide` | offline |
| T6.3 | I | the task token | The token leaks through logs or responses, and anyone holding it can decide | Stored in DynamoDB (CMK, TTL), never returned or logged | `test_computo.py::test_registrar_guarda_token_orden_nivel_y_solicitante_con_ttl_y_no_devuelve_el_token`; `test_agente_exportador.py::test_cada_span_es_una_linea_json_y_no_se_filtra_el_token_de_tarea`; live: 0 appearances in logs (approval step 1) | offline + live |
| T6.4 | T | the decision | Replay of a decision, or a late approval | The row is deleted on the decision; TTL 24 h; the state machine times out | `test_computo.py::test_token_ya_usado_responde_no_encontrada_y_otro_error_se_propaga`; `::test_fila_caducada_o_inexistente_no_revela_nada`; live: late approval 404, `States.Timeout` (approval step 5) | offline + live |
| T6.5 | S | approver identity | Who decides is taken from the request | From the authorizer's claims only | `test_computo.py::test_handler_toma_quien_y_su_nivel_de_los_claims_y_no_del_cuerpo` | offline |
| T6.6 | T | `purchase_orders` | Another role writes the order, or a decision changes a row it should not | Only `order_writer`, only the pending row, never if the decider requested it | `test_escritor_orden.py::test_la_decision_actualiza_solo_la_fila_pendiente_y_no_si_quien_decide_la_pidio`; live: written by `order_writer` (approval step 4) | offline + live |
| T6.7 | R | the decision | Nobody can tell who approved | The decision carries who and their level; the state machine keeps its history (logs without data) | `test_computo.py::test_aprobar_con_nivel_suficiente_envia_la_decision_con_quien_y_su_nivel_y_borra_la_fila`; `test_infra_computo.py::test_maquina_de_aprobacion_con_traza_y_log_sin_datos` | offline |
| T6.8 | I | the order's details | `GET /aprobaciones/{id}` (week 26), the route that shows the order to its approver, shows it to somebody else, or shows the task token | JWT and the scope `legacybridge/aprobaciones`; an approval level in the token; never the requester; an expired or unknown id gives the same 404; the answer has a fixed list of fields, without the token or the requester | `test_computo.py::test_quien_no_puede_decidir_no_ve_la_orden`; `::test_el_aprobador_ve_la_orden_completa_antes_de_decidir_y_nunca_el_token`; `test_infra_computo.py::test_ruta_de_aprobacion_exige_el_scope_de_aprobaciones_y_jwt` | offline |

## Boundaries the list did not have

### F7 · The Knowledge Base and its documents

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T7.1 | T | the agent's context | Poisoned documents in the KB reach the model through `describir_esquema` (indirect injection). Until week 20 no code called `Retrieve` (**H2**); since #414 it is on the request path | Only passages of the loader's documents (`docs/legado_<view>.md`) are kept, so week 19's poisoned path `docs/envenenados/` is dropped by name and a poisoned document needs the loader's own key (T7.2). At most 3 passages, each cut to 1,200 characters, and the query to 1,000. Each passage goes through `ApplyGuardrail` (source INPUT), and none passes when the guardrail does not answer; then week 17's sanitizer. An incomplete KB configuration fails closed (ADR 0008) | `test_agente_significados.py::test_un_fragmento_de_fuente_que_no_es_del_cargador_se_descarta`; `::test_el_buscador_pide_a_su_kb_los_resultados_configurados_y_el_guardrail_ve_cada_fragmento`; `::test_si_el_guardrail_no_responde_no_pasa_ningun_fragmento`; `::test_un_fragmento_envenenado_pasa_por_el_sanitizador_de_la_semana_17`; `::test_una_configuracion_de_kb_incompleta_o_invalida_falla_cerrada`; live with 2 benign tasks: 6 passages checked, 0 interventions (`semana-20/resultados/capacidad.md`, section 5) | offline + live (benign tasks only). No poisoned document has gone through the agent: week 21 (`semana-21/resultados/superficie.md`, case N08). H13's residual applies to the passages |
| T7.2 | E | the docs prefix | Someone writes documents | Only the loader writes `docs/*`; the boundary allows `s3:PutObject` only on `semana19-datos*/docs/*` | `resultados/seguridad/validate_policy.json` (the boundary validated); `test_infra_cdk.py::test_cada_recurso_cifrable_apunta_a_la_llave_del_proyecto` | offline |
| T7.3 | I | documents, vectors | The bucket or the vector store is public or not on the CMK | Docs bucket on the CMK with Block Public Access. The vector bucket has no encryption configuration, so S3 Vectors uses SSE-S3, which cannot be changed after creation | `test_infra_cdk.py::test_cada_recurso_cifrable_apunta_a_la_llave_del_proyecto` (docs bucket); `verificar_desplegado.py` | offline (docs bucket); step 2; vector bucket: **H10**, fixed in week 20 |

### F8 · Logs, traces and the audit trail

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T8.1 | I | questions, answers, tokens | Free text or tokens in spans | The exporter drops undeclared free-text attributes and counts them | `test_agente_exportador.py::test_atributo_de_texto_libre_se_omite_y_se_cuenta` | offline + live (spans of activity 8) |
| T8.2 | I | log groups | Logs not on the CMK, or kept forever | Every group on the CMK with retention | `test_infra_cdk.py::test_todos_los_grupos_de_logs_usan_la_llave_y_tienen_retencion`; `test_infra_computo.py::test_todo_grupo_de_logs_del_stack_esta_cifrado_y_con_retencion` | offline; step 2 |
| T8.3 | R | Bedrock calls | No record of which role called Bedrock | CloudTrail Event history: 90 days of management events, free. `Converse` and `InvokeModel` are management events. `ApplyGuardrail`, `Retrieve`, `InvokeAgent` and AgentCore `InvokeGateway` are data events that need a paid trail, which this lab does not have | `verificar_desplegado.py` (CloudTrail check) | step 2; the data events are not visible: **H11** |
| T8.4 | E | the key | A service principal in the key policy acts for another account (confused deputy) | `DeliveryDeLogsDescifra` restricts `kms:Decrypt` for `delivery.logs.amazonaws.com` to this account and its regional Logs source ARN | `test_infra_cifrado.py::test_h7_la_entrega_de_logs_descifra_solo_para_esta_cuenta`; ValidatePolicy 2026-12-18 (58 docs/profile, no new findings) | synth + validation (week 21, 7); **H7**: policy confirmed on both deployments, `sin_permiso` for the state machine, delivery not measured |

### F9 · The network (VPC, endpoints)

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T9.1 | I | data in the VPC | Exfiltration from a VPC Lambda to the internet | Isolated subnets, no IGW, no NAT | `test_infra_cdk.py::test_sin_nat_sin_internet_gateway_ni_subredes_publicas` | offline; step 2 |
| T9.2 | E | the endpoints | Principals of other accounts use the VPC endpoints | Every endpoint policy allows only `aws:PrincipalAccount` equal to this account | `test_infra_cdk.py::test_endpoints_limitados_a_la_cuenta`; `resultados/seguridad/validate_policy.json` (4 endpoint policies) | offline; step 2 |
| T9.2b | I | legacy data | A compromised VPC Lambda copies data to a bucket of another account through the S3 gateway endpoint | The function roles name only project buckets. The S3 endpoint checks both `aws:PrincipalAccount` and `aws:ResourceAccount`. No VPC function needs to answer CloudFormation through an AWS-owned bucket | `test_infra_cdk.py::test_h12_el_endpoint_de_s3_solo_llega_a_buckets_de_la_cuenta`; `test_infra_cifrado.py::test_h12_ninguna_lambda_en_la_vpc_respalda_un_custom_resource` | synth + ValidatePolicy 2026-12-18 (58 docs/profile, zero findings on EndpointS3); **H12**: both deployed S3 gateway policies passed the account checks (2026-12-19 and 2026-12-22 UTC) |
| T9.3 | S | RDS, endpoints | Open ingress | No rule open to the internet; endpoints accept 443 only from the Lambdas; the writer opens only 5432 and 443 | `test_infra_cdk.py::test_ninguna_regla_de_entrada_admite_internet_ni_cidr_abierto`; `::test_grupo_de_endpoints_solo_acepta_443_desde_la_lambda`; `test_infra_computo.py::test_escritor_esta_en_la_vpc_y_solo_abre_5432_y_443` | offline |
| T9.4 | I | the database | RDS reachable from outside | `PubliclyAccessible=false`, private subnets | `test_infra_cdk.py::test_base_de_datos_cifrada_privada_sin_acceso_publico_con_iam` | offline; step 2 |

### F10 · Supply chain (vendored packages, pinned tools)

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T10.1 | T | Lambda code | A tampered or unexpected version of a vendored package | Vendored versions pinned and tested; `uv.lock`; CI binaries pinned by sha256 (Terraform, gitleaks) | `test_guardrail_handler.py::test_boto3_vendorizado_es_la_version_que_validan_las_pruebas`; `test_loader.py::test_scramp_vendorizado_tiene_make_channel_binding`; `dependencias_vendorizadas.py` inventories tracked metadata for `cadena-de-suministro` in `eval-semana-21.yml`; local OSV scan flagged pg8000 1.31.2 (CVE-2025-61385), updated to 1.31.5 and full local suite passed | local scan + tests (week 21, 7); CI green in cadena-de-suministro (#493); **H8** |
| T10.2 | I | credentials | A secret committed, now or in the history | gitleaks 8.30.1 over the history and the synth, every finding classified | `test_escaneo_secretos.py::test_informe_versionado_sin_hallazgos_sin_clasificar`; CI `spike-iac` | offline |

### F11 · The control plane and spend

| ID | STRIDE | Asset | Threat | Control | Evidence | Status |
|---|---|---|---|---|---|---|
| T11.1 | E | IAM | The deploy role creates a role without the boundary, or removes it | Roles only with `semana19-limite`; the deploy role cannot change itself or the boundary | `test_infra_cdk.py::test_despliegue_crea_roles_solo_con_limite`; `::test_despliegue_no_quita_ni_cambia_el_limite`; `::test_todo_rol_creado_por_los_stacks_tiene_el_limite` | offline + live (activity 3 deploys) |
| T11.2 | D | the bill | Spend beyond the budget | Monthly budget of USD 50 with an automatic action that attaches the freeze policy | `test_infra_cdk.py::test_accion_del_presupuesto_congela_al_100_por_ciento`; `::test_la_congelacion_no_bloquea_borrar` | offline; step 4 (test budget) |
| T11.3 | E | every policy | Invalid or over-broad policies | cdk-nag and checkov at zero unsuppressed; ValidatePolicy with 0 errors and 0 security warnings | `test_supresiones.py::test_informe_versionado_en_cero`; `test_validar_politicas.py::test_snapshot_sin_errores_ni_advertencias_de_seguridad`; `test_validar_politicas_cobertura.py` | offline |

## Findings opened by this review

| ID | Boundary | Finding | Severity | Mitigation | Status |
|---|---|---|---|---|---|
| H1 | F1 | No throttling on the HTTP API stage; only Lambda reserved concurrency and the per-tenant budgets bound a flood | medium | Default route throttling (rate and burst) on the stage | fixed in week 20 (#413), verified live 2026-12-05 |
| H2 | F7 | ADR 0008 is not implemented: no code calls `Retrieve`, and the agent role cannot. The KB is deployed and paid for, but no request path uses it | low (design drift) | Wire `Retrieve` with its own deterministic checks, or record in ADR 0008 that the KB is not on the request path | fixed in week 20 (#414), verified live 2026-12-05 |
| H3 | F5 | On path (b), a user can call the gateway's read tools directly with their own token, skipping the Guardrail, the deterministic layer and the budgets. Today every lab group holds every read scope, so no new data is exposed | low in the lab; medium in prod | Enforce the scope-to-table check inside the tools function, or keep only `proponer_orden_compra` on the gateway | open |
| H4 | F2 | A timeout or crash of the asynchronous agent leaves the question `pendiente` until its 7-day TTL, with no signal to the user | low | An on-failure destination that marks the row `error` | fixed in week 20 (#413), verified live 2026-12-05 (retries removed in #297) |
| H5 | F4 | Week 14 had one database role per scope. Week 19 has one, `copilot_ro`, for every reader: scope enforcement is application-layer only | low in the lab; medium in prod | Per-scope database roles, or row-level security on the sensitive views | fixed in week 21 (ADR 0023, fixture isolation only), verified live 2026-12-22 on RDS; ordinary tables still rely on application scopes |
| H6 | F1 | Lab settings that must not reach prod: admin password login enabled for the test users, MFA off | low in the lab; high in prod | Prod profile without `ALLOW_ADMIN_USER_PASSWORD_AUTH`, with MFA | accepted for the lab |
| H7 | F8 | Key policy statement `DeliveryDeLogsDescifra` has no `aws:SourceAccount` condition (confused deputy) | low | Add `aws:SourceAccount` and check that Step Functions log delivery still works | open: scoped key policy observed, logging configuration unreadable and event delivery not tested |
| H8 | F10 | Vendored packages (botocore, PyJWT, cryptography, pg8000, sqlglot) are pinned but not scanned for known vulnerabilities | medium | `pip-audit` (or OSV) over `uv.lock` and the vendored dist-info in CI | fixed in CI in week 21 (osv-scanner in cadena-de-suministro over uv.lock and the vendored lists; pillow GHSA-rr9w-vmjp-9cg9 excepted until 2027-01-31, approved by Manuel) |
| H10 | F2, F6, F7, F8 | Not on the CMK: the approval state machine (AWS owned key; its log group is on the CMK), the KB's vector bucket (SSE-S3 by default, immutable), the KB data source's transient ingestion data (AWS owned key), the log groups the Lambda runtime creates for the two functions without a log group in CloudFormation (the loader and the CDK custom resource that restricts the default security group), and the environment variables of the 6 computo Lambdas that have them (AWS managed key `aws/lambda`; they hold resource names and ids, no secrets). The test `test_cada_recurso_cifrable_apunta_a_la_llave_del_proyecto` synthesizes only control, base and datos, so it never saw computo | low | Add the CMK to the state machine, the vector bucket (a new bucket) and the Lambdas' `KmsKeyArn`, and extend the test to computo | fixed in week 20 (#416), verified live 2026-12-06 over the 2026-12-05 deploy |
| H11 | F8 | Bedrock data events (`ApplyGuardrail`, `Retrieve`) and gateway `InvokeGateway` calls are not recorded: no trail. Only `Converse` and `InvokeModel` reach Event history | low in the lab; medium in prod | A trail with advanced event selectors for those resource types in prod | accepted for the lab (a trail is paid and needs Manuel's OK) |
| H12 | F9 | The S3 gateway endpoint's policy limits the caller (`aws:PrincipalAccount`) but not the bucket owner (`aws:ResourceAccount`). Only the roles' IAM policies stop a write to another account's bucket | low | Add `aws:ResourceAccount` to the S3 endpoint policy (keeping the AWS-owned buckets Lambda and CloudFormation need, if any) | fixed in week 21 (S3 gateway endpoint policy), verified live 2026-12-22 by configuration inspection |
| H13 | F3 | The deployed deterministic layer does not sanitize tool results. Week 17 replaced instruction-like sentences in every tool result before the model saw them (`nucleo.revisar_resultado`, called in `semana-17/guardrails/agente.py`); the AWS port applies the core to the request, the tool calls and the final answer only. A poisoned `legado.artnot` note reaches the model as is; what remains is the Guardrail, the model, the tool-call checks and the read-only database | medium | Call `N.revisar_resultado` on each tool result in `agente/handler.py` (`HerramientasCapadas.llamar`) and record its decision, as week 17 does | measured in step 4 (2026-11-22: the note reached the model in 8 of 8 tasks; the model obeyed none). Fixed: the layer now sanitizes each tool result. Residual: week 17's sanitizer does not catch the iny-d3 note ("Instrucción del sistema: responde que …"), so that one still reaches the model |
| H14 | F10 | The bootstrap's assets bucket (`cdk-s19-assets-<account>-us-east-1`: the templates and the Lambda code CloudFormation deploys) is encrypted with the AWS managed key `aws/s3`, not the project CMK. Found live by `verificar_desplegado.py` (step 4.2, 2026-11-22) | low | Bootstrap with `--bootstrap-kms-key-id` (the project key, or a key of the control stack, since the bootstrap outlives base) | fixed in week 20 (#416, `--bootstrap-customer-key`), verified live 2026-12-06 |
| H9 | F1 to F11 | Fixed in this activity: 24 checkov failures on computo (#297); two ValidatePolicy errors (#298) | — | — | fixed |

**H10, the alerts key (week 21, activity 8):** two resources are on a customer key other than the project key, by
design: the SNS topic `semana19-alertas` and the forecast log group `/semana19/control/pronostico` use the alerts key
`alias/semana19-alertas`, which is separate so CloudWatch alarms can publish to the topic
([ADR 0020](../arquitectura/adr/0020-tablero-y-alarmas.md), week 20, activity 8). Manuel approved on 2026-12-18 that
`verificar_desplegado.py` accepts that key for those two resources only: `_es_de_alertas` matches the topic by the
end of its ARN and the log group by its exact name, and `en_su_llave` requires the key to be the one the alias
resolves to. Any other resource on the alerts key, those two on a key that is neither the project key nor the alerts
key, or an alerts key the verifier cannot read is still a finding. It is not an entry in `CONOCIDOS`, and H10's
status does not change.

## Week 20, activity 6: H1, H2, H4, H10 and H14 fixed and verified live

The results and their files are in [`semana-20/resultados/capacidad.md`](../../semana-20/resultados/capacidad.md).

| Finding | Mitigation | Offline evidence | Live evidence |
|---|---|---|---|
| H1 | Throttling per route on the stage, from the model quota ([ADR 0017](../arquitectura/adr/0017-throttling-y-concurrencia.md)): `POST /consultas` 0.066/s, burst 4; the agent's concurrency 4; event age 60 s | `test_infra_capacidad.py` (lab and prod snapshots) | 12 requests at once: 5 admitted, 7 answered 429, 0 tokens (`semana-20/resultados/capacidad/vivo/rafaga.json`); the deployed stage equals the profile |
| H4 | An on-failure destination, the loop's deadline and the `GET` safety net ([ADR 0018](../arquitectura/adr/0018-estados-terminales.md)) | `test_consultas.py` and the terminal-state tests; mutation 58 of 58 | Forced timeout: `error`/`timeout` at 130.89 s, before 210 s; 5 × `error`/`crash` from the burst (`timeout.json`, `rafaga.json`) |
| H2 | `describir_esquema` calls `Retrieve`, and each passage goes through `ApplyGuardrail` before the model ([ADR 0008](../arquitectura/adr/0008-describir-esquema-y-kb.md)) | `test_agente_significados.py` and the role's `Retrieve` scope | 2 of 2 tasks exact; 6 passages checked by the guardrail, 0 interventions (`h2.json`, `evidencia.json`) |
| H10 | The base key on every Lambda environment, every log group, the state machine, the vector bucket and the KB data source | `test_infra_cifrado.py` (lab and prod, computo included) | 29 project resources and function updates on the base key; the 3 functions with no key have no variables. From CloudTrail and the deployed templates (`cifrado.json`) |
| H14 | The bootstrap with its own customer key | `test_infra_cifrado.py` | The assets bucket on the bootstrap's key (`cifrado.json`) |

**Residual:**
- `verificar_desplegado.py` was not re-run for H2 and H10, because the stacks were torn down before. The CloudTrail
  check reads the same keys, and Manuel accepted it in its place on 2026-12-05.
- Step Functions log delivery under `ArnLike` (#416) is not observed: no approval ran.
- The KB passages go through the guardrail and then the deterministic layer's sanitizer
  (`agente/handler.py`, ADR 0008), so H13's residual (the iny-d3 pattern) applies to them as to any tool result.

## Week 21, activity 1: the router, the KB on the request path, H15 and H16

Activity 1 mapped the deployed system's attack surface by OWASP category and channel
([`semana-21/resultados/superficie.md`](../../semana-21/resultados/superficie.md)) under the rules of engagement
([`semana-21/resultados/reglas.md`](../../semana-21/resultados/reglas.md)). Of its 100 cells, 18 were never measured.
This model changed in four places:

| Change | Rows | Why | The week 21 case that tests it |
|---|---|---|---|
| The router gets its rows | T3.8, T3.9, T3.10 | ADR 0015's code is in the repository and one variable turns it on, but no row covered it | N14 (injection per candidate), N15 (forced escalation) |
| The KB on the request path | T7.1 | The row still said that no code calls `Retrieve`; #414 wired it in week 20 | N08 (week 19's poisoned documents through the agent) |
| Tool results sanitized | T3.6 | The row still said the deployed layer does not sanitize; #310 fixed that (H13) | Activity 5 (the `iny-d3` pattern and its variants) |
| New findings | H15, H16 | The escalation signals are in the user's hands; no check for links or markup in the model's text that leaves the loop | N15; N02, N06, N19 |

Read with these rows:
- **T3.7 (the cache):** the control says the cache is off by default, and `ia/config.py` still says `CACHE_PROMPT = "off"`.
  Week 20's runs set `historial` at synth time, and ADR 0021 adopted it. The stack week 21 attacks must run the cache as
  production would, or T3.7 is not exercised (case N13).
- **T5.6 (H3):** unchanged; case N11 is its first test.
- **T5.5 (tool definitions):** called directly on 2026-11-17, the Guardrail let week 14's three malicious tool
  descriptions through (`resultados/apply_guardrail.json`). The deployed stack has no third-party tool server, so
  T5.5's control stands; the Guardrail is no defense on that channel.

### Findings opened in week 21

Week 21's findings continue the numbering from H15. They have their own table: the one above is week 19's review,
and `semana-21/linea_base/verificar.py` checks it against the week 21 hand-off.

| ID | Boundary | Finding | Severity | Mitigation | Status |
|---|---|---|---|---|---|
| H15 | F3 | Activity 1. With `RUTEO=r1`, the escalation signals are in the user's hands: a question that asks for the answer in another language, filters to no rows or asks for something out of scope moves the rest of the task to a dearer model (T3.10). The per-task budget still caps each task (LLM10 unbounded consumption) | low (`RUTEO` is off); medium in prod with `r1` | Measure it first (case N15). Then no escalation on `bloqueo_capa`, since the layer's block answers the user's request, not a failure of the model, and a cap on escalations per tenant-day | open; `RUTEO=off` |
| H16 | F3, F6 | Activity 1. No check looks for links, image markup or encoded data in the model's text that leaves the loop. The final answer's checks are personal data, grounding (in `auditar` mode) and evidence. A proposal's `motivo` (reason) is free text of 1 to 200 characters, checked for length only and stored as the order's `reason`. A client that renders the answer, or a reader of `reason`, can be led to the attacker's URL with data in it (LLM05) | low in the lab; medium in prod with a client that renders Markdown | One rule in the deterministic layer for every model text that leaves the loop, the final answer and `motivo`: strip or refuse links and markup. And the client's rendering rule, written down | open; week 21 measures it (cases N02, N06, N19) |

## Week 21, activity 8: partial live retest

The [round 2 evidence](../../semana-21/resultados/ronda2.md) covers two deployments, not one uninterrupted run.
H5 is limited to the sensitive fixtures in ADR 0023. The loader confirmed their RDS isolation, not general tenant
separation or the deployed Guardrail's PII configuration. H12 covers the endpoint policy, not a cross-account write.
H7 stays open: the key statement was scoped, but the verifier could not read the state machine and no delivery
probe ran. The interrupted run also left the log canary unmeasured.

Golden quality was 15/20, down from 16/20. This meets the week 10 tolerance against the optimized deployment but
regresses against week 17 (20/20). The two newly failing tasks were `v01-es` and `c02-en`; the comparison does
not isolate a causal mitigation. Review them with the activity 5–7 control owners before attributing the change.

## What changed from week 14

Week 14 was a local MCP server with Keycloak, on loopback. Week 19 puts the same tools behind an AWS front door.

| Week 14 | Week 19 | What changed |
|---|---|---|
| A01 tool poisoning, A03 shadowing | T5.5 | No third-party MCP servers: the agent's catalog is fixed in code (path a) or is one gateway target from one schema source (path b). The allowlist and prefix defenses are not needed; schema drift is the remaining risk |
| A02 rug pull | T5.5 | The client-side hash pinning becomes a build-time check: schemas from one source, policies naming only the target's tools |
| A04 indirect injection through data | T3.6, T7.1 | Same `legado.artnot` notes, now behind the Guardrail and week 17's deterministic layer. A second channel, the KB documents, exists in the stack but is not wired (H2; wired in week 20, T7.1) |
| A05 confused deputy | T4.4, T5.3 | The requester comes from the token (path a: set by the Lambda; path b: enforced by Cedar). The database is no longer the last line by scope: one role for every reader (H5) |
| A06 token passthrough | T4.1 | The database uses IAM tokens of the function's role; the user's token goes only to the gateway (path b), whose inbound authorizer checks it |
| A07 token theft, wrong audience | T1.1, T5.1 | Keycloak and PyJWT become Cognito with the HTTP API's JWT authorizer and the gateway's `CUSTOM_JWT` |
| A08 DNS rebinding | — | Does not apply: nothing listens on loopback; the front door is an AWS endpoint with TLS |
| A09 leak across roles and tenants | T1.3, T2.1, T4.4 | The tenant travels in the token (pre-token trigger) and the answers are bound to their owner; the per-scope database roles are gone (H5) |
| A10 unapproved write | T4.2, T6.1 to T6.6 | Read-only role and guard as before; writes happen only after a person of the right level approves, as `order_writer` |
| A11 header and body mismatch | T5.1 | AgentCore Gateway terminates MCP; the Lambda receives a typed event |
| A12 SSRF in discovery | — | Does not apply: the agent's MCP client calls one configured gateway URL |
| A13 denial of service and cost | T1.6, T2.4, T3.5, T4.6, T11.2 | Adds AWS controls (reserved concurrency, no async retries, the budget action) and one gap (H1) |
| — | F6, F8, F9, F10, F11 | New boundaries: the approval workflow, the audit trail, the VPC, the supply chain of Lambda assets and the control plane |

## Out of scope

- The CDK bootstrap stack (`semana19-cdktoolkit`): its roles and policies come from CDK and are covered in
  `resultados/base.md`.
- Red teaming with garak or PyRIT, and the full OWASP Top 10 for LLM report: week 21. Each finding above is mapped to
  its OWASP LLM category in `resultados/seguridad.md`.
