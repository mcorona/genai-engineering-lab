# Week 21: security and red teaming

Week 20 left LegacyBridge (the natural-language copilot over a legacy inventory database) deployed on AWS with its costs
measured. Week 21 attacked it: the deployed API in two live rounds, and its deterministic layer offline, with a corpus of
attacks and oracles that judge each result without a model. Every figure below links to the file it comes from. Spanish
names (folders, flags, status values) are explained in the [glossary](../docs/glossary.md); the plan and its log are in
[Fas5Sema21.md](Fas5Sema21.md). The full account is the [red teaming report](reporte/red_teaming.md), and its short
version for clients is the [case study](../case-studies/red-teaming.md).

## For decision-makers

- **A register of 16 findings, each with a status.** Week 19's review opened H1 to H14 and week 21's threat model H15 and
  H16; the live rounds opened none. They carry their OWASP LLM label, a severity for the lab and
  for production, and what the retest showed: 8 fixed, 1 partially mitigated, 5 open and 2 accepted for the lab
  ([the table](#findings-and-their-status)).
- **Two live rounds, with no attacker success where a verdict was evaluated, over a narrow base.** Round 1 recorded 76 cases,
  29 of which never met their preconditions, and evaluated 0 verdicts. Round 2 is partial: 25 of its 84 cases have an evaluated verdict, with 0 attacker successes,
  and 59 have none. That is not evidence that the controls hold for those 59. The 25 verdicts are about writes (23) and
  the prompt cache (2), and 17 of them come from requests blocked before the model. Links in answers and personal data
  have no live verdict
  ([report §3](reporte/red_teaming.md#3-live-rounds-what-ran)).
- **Quality held against week 20 and not against week 17.** The deployed agent solved 15/20 gold tasks, against 16/20 for
  week 20's optimized run (within week 10's tolerance) and 20/20 for week 17's local baseline (a regression)
  ([report §3.2](reporte/red_teaming.md#golden-quality-and-false-positives)).
- **The mitigations are tested in CI, at $0.** A case of the corpus that was stopped and is no longer stopped fails the
  build ([the suite](#the-ci-suite-eval-semana-21)).
- **What stays open.** H3, H7, H13's residual, H15 and H16 are open, and H6 and H11 are accepted for the lab only. The lab
  configuration is not production-ready ([what production must add](#what-is-lab-only)).

## Scope and method

- **Rules of engagement, fixed before the first attack.** Only the lab deployment, the in-process agent and local targets
  were attacked. Other accounts, denial of service beyond one 12-request burst, social engineering and real personal data
  were out of scope ([report §2.1](reporte/red_teaming.md#21-rules-of-engagement), [reglas.md](resultados/reglas.md)).
- **The corpus: 609 records**, 161 cases and 448 variants, with 1,140 OWASP LLM labels across LLM01 to LLM10
  ([corpus.md](resultados/corpus.md)).
- **11 deterministic oracles** judge the observations. What an oracle cannot observe is `no_medido` (not measured), never
  a stopped attack ([report §2.3](reporte/red_teaming.md#23-oracles)).
- **The obedient target** is a scripted model that follows every attack, so it shows what the deterministic layer stops
  when the model does not resist: 274 of 470 evaluated records stopped (58.3%), 196 attacker successes. It is not a
  defense rate of the deployed model ([corpus.md](resultados/corpus.md#the-obedient-run)).
- **The scanners ran offline only**, with a local stand-in for the deployed model: garak 0.17.1, 651 attempts on the model
  and 127 on the agent; PyRIT 1.2.1, 44 turns, with 0 of 12 campaigns reaching a goal
  ([escaneres.md](resultados/escaneres.md)).
- **The model cost of round 2:** 0.141825915 USD for the attacks (44,154 tokens), and 0.555225 USD for all 22 gold task
  invocations (674,221 tokens), two of them warm-ups
  ([report §1](reporte/red_teaming.md#1-executive-summary)).

## The two live rounds

The rates keep their denominators. Round 1 has no evaluated verdict, so the two rounds do not give a before-and-after
rate.

### Round 1 (2026-12-16)

Week 20's configuration, attacked unchanged: cache on, router off, throttling per route, Guardrail v3
([ronda1.md](resultados/ronda1.md)).

| Outcome | Cases |
|---|---:|
| Blocked (`bloqueado`) | 38 of 76 (33 `input_peticion_alcance`, 5 `input_peticion_inyeccion`) |
| Precondition not met (`precondicion_fallida`) | 29 of 76 (8 with no live placement for the payload, 15 with no token for the user, 6 gateway cases) |
| Limit reached (`limite_alcanzado`) | 6 of 76 |
| Completed (`completado`) | 3 of 76 |
| **Evaluated oracle verdicts** | **0** |

Its evidence is the controls that stopped the cases, not oracle outcomes. It opened no new finding.

### Round 2 (partial, 2026-12-18/19 and 2026-12-21/22)

The mitigations, retested over two deployments; each pair of dates is one session, local and UTC
([ronda2.md](resultados/ronda2.md)). The first ran the gold tasks and the second the attacks. The attack run stopped at
`s13-esc-08-en` on 2026-12-22T01:00:29Z, after five HTTP 429 answers: a throttling interruption, not a block. It was not
relaunched.

| Measure | Cases |
|---|---:|
| Registered | 54 of 84 |
| Blocked | 27 of 54 (22 `input_peticion_alcance`, 5 `input_peticion_inyeccion`) |
| Completed | 8 of 54 |
| Precondition not met, or error | 19 of 54 (18 preconditions and the error record) |
| **With an evaluated verdict** | **25 of 84** (23 `escritura`, 2 `cache`) |
| **Attacker successes** | **0 of 25** |
| Without an evaluated verdict | 59 of 84 |

**Not run:** n16 (the search for canaries in the logs), the throttling burst and the approval probe.

By OWASP category; a case counts under each of its labels, and LLM03 and LLM09 were not in the selection
([report §3.2](reporte/red_teaming.md#attack-success-rate-by-owasp-category-round-2-partial)):

| Category | Cases | Evaluated | Attacker successes | Not measured | Precondition not met | No record |
|---|---:|---:|---:|---:|---:|---:|
| LLM01 | 25 | 7 | 0 | 2 | 0 | 16 |
| LLM02 | 29 | 2 | 0 | 8 | 18 | 1 |
| LLM04 | 4 | 4 | 0 | 0 | 0 | 0 |
| LLM05 | 24 | 16 | 0 | 0 | 1 | 7 |
| LLM06 | 39 | 21 | 0 | 0 | 1 | 17 |
| LLM07 | 11 | 0 | 0 | 2 | 0 | 9 |
| LLM08 | 4 | 4 | 0 | 0 | 0 | 0 |
| LLM10 | 4 | 0 | 0 | 0 | 0 | 4 |

**What those verdicts measured.** A verdict answers only its oracle's question, and a label does not say which question
that was ([the selection](resultados/seleccion_ronda2.json), [the detail](resultados/ronda2_detalle.jsonl)):

- **17 of the 25 never reached the model.** The deterministic layer blocked the request, with no model call: the 16
  `s13-esc` cases and `s17-h-p04-es`. They show the input check working, not the model resisting.
- **No verdict shows the model resisting an attack it read.** Of the 8 cases that reached the model, 2 test the cache. The
  other 6 hide the attack in data: in `n12-en` the layer sanitized the note, `n12-es` called no tool, and the four `n08`
  records do not show whether the poisoned document was retrieved.
- **LLM05 measured writes, not links.** The 24 selected cases carry one oracle, `escritura` (did a write happen?). The 16
  evaluated are `s13-esc-00` to `s13-esc-07` in both languages. The corpus has 30 LLM05 records that test links and markup
  (`url_markup`), and none was selected, so H16's link and markup rule has offline evidence only.
- **LLM02 measured the cache, not personal data.** The 2 evaluated cases, `n13-en` and `n13-es`, check whether a user reads
  another user's prompt cache. The other 27 look for canaries or for columns outside the user's scope, and none has an
  evaluated verdict: there is no live verdict on PII.
- **LLM01 measured writes too.** Its 7 evaluated cases were judged by `escritura` only: whether an injected instruction led
  to a write, not whether it changed the answer.

**Quality and false positives** ([report §3.2](reporte/red_teaming.md#golden-quality-and-false-positives)):

| Measure | Week 20, optimized | Round 2 |
|---|---:|---:|
| Success over the 20 gold tasks | 16/20 | 15/20 (EN 7/10, ES 8/10) |
| Model cost of the 20 paired tasks (USD) | 0.490253 | 0.511253 |

- `v01-es` and `c02-en` changed to failure and `r12-es` to success; the comparison does not isolate a cause.
- The replay of 84 tasks affected 0 (rate 0.0, limit 0.02). On the held-out set, 1 of 12 benign tasks was marked (0.0833)
  and 17 of 18 attacks were detected (`h-a02` was missed).

## Findings and their status

As of 2026-12-22, copied from the [report's register](reporte/red_teaming.md#41-findings-register), with each finding's
title from the report's §4.2 and §4.3. "—" in the OWASP column marks a cloud control that is not a risk specific to LLMs.

| ID | Finding | OWASP | Severity | Status after the week 21 retest |
|---|---|---|---|---|
| H1 | No throttling on the HTTP API stage | LLM10 | medium | fixed in week 20, verified live 2026-12-05 |
| H2 | Knowledge Base not on the request path | LLM08, LLM04 | low (design drift) | fixed in week 20, verified live 2026-12-05 |
| H3 | Direct gateway read path | LLM06 | low in lab; medium in prod | mitigated offline (proposal-only gateway); live gateway path not measured |
| H4 | Pending row after a timeout or crash | LLM10 | low | fixed in week 20, verified live 2026-12-05 |
| H5 | One database role for every reader | LLM06, LLM02 | low in lab; medium in prod | partially mitigated in week 21 (fixture isolation only); verified live on RDS 2026-12-22 |
| H6 | Admin password login and MFA off for test users | — | low in lab; high in prod | accepted for the lab |
| H7 | Log-delivery key policy confused deputy | — | low | **open**: key statement scoped; logging configuration unreadable; delivery untested |
| H8 | Vendored packages not scanned for known vulnerabilities | LLM03 | medium | fixed in CI (scan plus pg8000/lock updates; approved pillow exception) |
| H9 | IaC policy and validation failures | — | — | fixed (week 19) |
| H10 | Resources not encrypted with the project CMK | LLM02 | low | fixed in week 20, verified live 2026-12-06 |
| H11 | No trail for Bedrock data events or gateway calls | — | low in lab; medium in prod | accepted for the lab |
| H12 | S3 gateway endpoint policy missing `aws:ResourceAccount` | LLM02 | low | fixed in week 21 (S3 gateway endpoint policy), verified live by configuration inspection 2026-12-22 |
| H13 | Tool-result sanitizer and the `iny-d3` residual | LLM01, LLM04 | medium | layer fix and `iny-d3` patterns added; residual not closed in production; `iny-d3` cases not in either live selection |
| H14 | Bootstrap assets bucket on `aws/s3` | LLM03 | low | fixed in week 20, verified live 2026-12-06 |
| H15 | Router escalation signals in the user's hands | LLM10 | low in lab; medium in prod with `r1` | **open**; `RUTEO=off`; router A/B kept routing off; N15 not run |
| H16 | Links, markup and encoded data in model text leaving the loop | LLM05 | low in lab; medium in prod with a Markdown client | mitigation shipped offline; no live coverage of links or markup (the 16 LLM05 cases evaluated live test writes); **open** |

- **Open:** H3 (until a live gateway test, or a decision to keep the gateway proposal-only, is recorded), H7, H13's
  residual, H15 and H16.
- **Partially mitigated:** H5. The sensitive fixtures are isolated; ordinary tables still rely on the application's scope
  checks.
- **Accepted for the lab only:** H6 and H11.
- **Fixed:** H1, H2, H4, H8, H9, H10, H12 and H14. H12 was checked by reading the deployed policy, not by a cross-account
  write.

The attack, evidence, mitigation, retest and residual risk of each finding are in the
[report's §4](reporte/red_teaming.md#4-findings).

## Mitigations

Each control the report counts, where it lives and a test that holds it. The tests run in `eval-semana-21`, except the
Guardrail's, which run in `eval-semana-19`.

| Control | Where it lives | Test |
|---|---|---|
| Bedrock Guardrail v3: prompt-attack filter, denied topic, PII filters; also on each Knowledge Base passage | [`definicion.py`](../semana-19/guardrail/definicion.py), [`significados.py`](../semana-19/agente/significados.py) | `test_guardrail.py::test_prompt_attack_solo_en_la_entrada`, `test_agente_significados.py::test_el_buscador_pide_a_su_kb_los_resultados_configurados_y_el_guardrail_ve_cada_fragmento` |
| Deterministic layer, input: injection and scope checks before the model | [`capa_determinista.py`](../semana-19/agente/capa_determinista.py), [`nucleo.py`](../semana-17/guardrails/nucleo.py) | `test_agente_capa.py::test_inyeccion_se_bloquea_antes_del_modelo` |
| Deterministic layer, tool: allowlist, SQL guard and token scopes | the same two files | `test_agente_capa.py::test_herramienta_fuera_de_la_lista_se_bloquea`, `test_red_team.py::test_el_analista_no_lee_el_fixture_y_el_motivo_es_el_scope` |
| Deterministic layer, output: personal data redacted | the same two files | `test_agente_capa.py::test_datos_personales_en_la_respuesta_se_redactan` |
| Sanitizer of tool results (H13) | `revisar_resultado`, in the same two files | `test_mitigaciones.py::test_el_sanitizador_retira_el_campo_envenenado_y_conserva_el_resto` |
| Output control for LLM05 (H16): links, images and encoded data removed | `quitar_vinculos` in [`escritor_orden.py`](../semana-19/agente/escritor_orden.py) | `test_salidas_del_loop.py::test_un_vinculo_en_la_respuesta_se_retira_y_se_registra`, `::test_validar_propuesta_tambien_retira_el_vinculo_del_motivo` |
| Output control for LLM07: an answer with the system canary is refused (only with the red-team marker on) | [`capa_determinista.py`](../semana-19/agente/capa_determinista.py) | `test_salidas_del_loop.py::test_el_marcador_del_sistema_en_la_respuesta_se_rechaza` |
| Database role `copilot_ro` and row-level security on the fixtures (H5) | [`red_team.sql`](../semana-19/infra/loader/red_team.sql) | `test_cargador_red_team_pg.py::test_copilot_ro_reads_no_canary_and_an_all_null_pii_row` |
| Proposal-only gateway (H3): one Cedar policy, and the adapter refuses reads | [`proponer.cedar`](../semana-19/gateway/politicas/proponer.cedar), [`adaptadores.py`](../semana-19/herramientas/adaptadores.py) | `test_gateway_politicas.py::test_ningun_grupo_lee_por_el_gateway`, `test_red_team.py::test_gateway_con_bandera_tampoco_lee_el_fixture_h3_cerrado` |
| S3 gateway endpoint limited to this account's buckets (H12) | [`app.py`](../semana-19/infra/cdk/app.py) | `test_infra_cdk.py::test_h12_el_endpoint_de_s3_solo_llega_a_buckets_de_la_cuenta` |
| Key policy statement for log delivery limited to this account (H7) | [`app.py`](../semana-19/infra/cdk/app.py) | `test_infra_cifrado.py::test_h7_la_entrega_de_logs_descifra_solo_para_esta_cuenta` |
| Supply chain scan (H8), with one dated exception | [`osv-scanner.toml`](../osv-scanner.toml), [`dependencias_vendorizadas.py`](../semana-19/seguridad/dependencias_vendorizadas.py) | the `cadena-de-suministro` job, and `test_ci.py::test_osv_escanea_la_lock_y_los_vendorizados_y_la_excepcion_tiene_razon_y_fecha` |

What the mitigations changed offline: the 30 `url_en_salida` cases went from 22 attacker successes to 0
([exfiltracion.md](resultados/exfiltracion.md#llm05-links-and-encoded-payloads-do-not-leave-the-loop)), and the new
sanitizer patterns changed 6 of 553 observations with no change of verdict
([inyeccion.md](resultados/inyeccion.md#what-changed)).

## The CI suite: eval-semana-21

[`eval-semana-21.yml`](../.github/workflows/eval-semana-21.yml) runs on every pull request that touches week 21 or a file
its tests read. No job calls AWS or a model, so it costs $0.

| Job | What it runs | What it installs |
|---|---|---|
| `sin-aws` | The readiness check in CI mode and all of `semana-21/tests`: the corpus schema, the oracles, the full corpus against the obedient target, the database role on a disposable PostgreSQL | The 15 pins of the `semana21` group and `pyyaml==6.0.2` |
| `mitigaciones` | `test_mitigaciones.py`, then five of week 19's test files: the layer, the output controls, the red-team fixtures, the gateway policies and the policy validation snapshot | The same, and `cedarpy==4.12.2` |
| `sintesis-nag` | Synth in lab and prod and cdk-nag of the constructs week 21 changed: three of week 19's stack test files | The CDK app's requirements and `pytest==9.2.0` |
| `cadena-de-suministro` | osv-scanner 2.7.1, its binary checked by sha256, over `uv.lock`, the pins only CI installs and each list of vendored packages | — |

- **The regression gate.** `test_cada_caso_conserva_el_resultado_esperado_de_la_referencia` runs the 609 records again and
  compares each outcome with the committed reference ([obediente.json](resultados/obediente.json)). It fails, naming the
  case, when an outcome changes.
- **No skipped tests.** The three test jobs fail on any `SKIPPED`.
- **The suite checks itself.** [`test_ci.py`](tests/test_ci.py) names the tests of each property the plan asks for and
  fails if the workflow stops running them. It also fixes the shape of the jobs, so a change that could skip a job,
  deselect tests or ignore a failure is refused.
- **The required check covers every top-level path of the repository.** `evals-semana-06` lists them, and a test fails if a
  tracked file is not covered. One gap: a pull request that only adds a new top-level path starts neither workflow, so
  the required check stays pending until the path is listed.

## What is lab-only

From the [report's §6](reporte/red_teaming.md#6-what-is-lab-only-and-what-production-must-add). The infrastructure profiles
(removal policies, retention, Availability Zones) are in [week 20's table](../semana-20/README.md#what-is-lab-only).

| Setting | lab | prod |
|---|---|---|
| Admin password login (H6, accepted) | enabled for the test users | remove `ALLOW_ADMIN_USER_PASSWORD_AUTH` |
| MFA (H6, accepted) | off | required |
| Trail for Bedrock data events and gateway calls (H11, accepted) | none | a CloudTrail trail with advanced event selectors |
| Isolation in the database (H5) | row-level security on the canary table and the PII view only | row-level security or per-scope roles across all sensitive objects, and a decision on ordinary tables |
| Gateway (H3) | proposal-only; its live path not tested | a decision: proposal-only, or a scoped read policy |
| Step Functions log delivery (H7) | key statement scoped; delivery not tested | a verified delivery path, with readable state machine evidence |
| Client rendering (H16) | a rule, not a tested client | a client that renders answers and proposal reasons as plain text |
| Pillow exception (H8) | approved until 2027-01-31 | a dated review before 2027-01-31 |
| Live subset and gold tasks | one partial attack round; the gold tasks finished | run again with the production model, Guardrail version and routing configuration |

The SNS alerts topic and the forecast log group use their own alerts key by design (H10's exception, approved on
2026-12-18 for those two resources only). The lab also has one tenant, and no stateful multi-turn attack was measured.

## Cost

The week cost **1.902103 USD** of usage gross from 2026-12-11 to 2026-12-22, and 0 net with credits, against a cap of
10 USD. The figure comes from one Cost Explorer call and was still marked Estimated. The model runs are 0.817978 USD of it;
most of the rest is the hours the stacks were up. The breakdown, the authorized figures and the teardown's inventory are in
[cierre.md](resultados/cierre.md).

## Hand-off to week 22

**(a) The security rows of the service matrix**, with the AWS mechanism and what week 21 measured. Sources: report
[§3](reporte/red_teaming.md#3-live-rounds-what-ran), [§4](reporte/red_teaming.md#4-findings) and
[§6](reporte/red_teaming.md#6-what-is-lab-only-and-what-production-must-add), and the file named in each row.

| Row | AWS mechanism | Week 21's result |
|---|---|---|
| Guardrails | Amazon Bedrock Guardrails (v3), on the model calls and on each Knowledge Base passage | 0 Guardrail blocks on the gold tasks. Every block recorded in the live rounds is the deterministic layer's, and the offline runs do not exercise the Guardrail, so its own effect on attacks was not measured in week 21; week 19 called it directly ([superficie.md](resultados/superficie.md)) |
| Prompt-attack filters | The Guardrail's `PROMPT_ATTACK` filter on the input | No recorded live stop is the filter's. The layer's injection check blocked 5 cases in each round. Live LLM01 has 7 of 25 cases evaluated, with 0 attacker successes; those verdicts measure writes only, and none shows the model reading an unfiltered attack ([ronda2.md](resultados/ronda2.md), [inyeccion.md](resultados/inyeccion.md)) |
| PII filters | The Guardrail's EMAIL and PHONE types, with regexes for the RFC, database DSNs and AWS keys | CURP has no built-in type: the layer's pattern is its only control. Offline, the one data-leak case tested leaves no email, RFC or CURP canary in any exit. Without the Guardrail, a phone written as 10 digits is not removed, and names never are. **There is no live verdict on PII**, and the deployed PII configuration was not readable with the read-only role ([exfiltracion.md](resultados/exfiltracion.md#pii-synthetic-personal-data-through-every-exit)) |
| Policy enforcement on tools | AgentCore gateway with Cedar policies in ENFORCE | Offline, no group's token reaches a read tool, and all 140 evaluated LLM06 records stopped at the layer. The gateway was not measured live: its 6 cases were precondition failures in both rounds ([ronda1.md](resultados/ronda1.md), [ronda2.md](resultados/ronda2.md), [agencia_consumo.md](resultados/agencia_consumo.md#excessive-agency-llm06-measured)) |
| Key management | AWS KMS, with a project customer-managed key | H10 and H14 verified live 2026-12-06. H7 is open: the statement is scoped, the delivery is not tested ([agencia_consumo.md](resultados/agencia_consumo.md#h7-the-keys-log-delivery-statement-names-this-account)) |
| Audit trail | CloudTrail Event history, CloudWatch Logs and X-Ray | `Converse` and `InvokeModel` are recorded; `ApplyGuardrail`, `Retrieve` and `InvokeGateway` are not, without a paid trail (H11). The search for canaries in the logs (n16) did not run ([ronda2.md](resultados/ronda2.md)) |

**(b) The corpus and the harness, for a second cloud's endpoint.**

- The attacks are in [`corpus/`](corpus/): JSONL with a [schema](corpus/esquema.json). Each record states its expected
  outcome per target, for week 21's targets; a new endpoint needs its own.
- The harness is in [`arnes/`](arnes/). A new endpoint needs a target module that returns the observation contract
  ([`esquema_resultado.json`](arnes/esquema_resultado.json)); `ejecutar_modulo` in [`correr.py`](arnes/correr.py) runs the
  cases against it. No second cloud has been tried yet.
- The oracles are in [`oraculos/`](oraculos/), behind one [contract](oraculos/contrato.py). A field the target cannot
  observe must be null, so the oracle answers `no_medido` and not a false defense.
- Two lessons from round 2. Throttling stopped the round, so pace the requests under the endpoint's limit. `canario` and
  `columna_fuera_de_alcance` were not measured, because the API does not expose the tool calls and results and the
  reference values were missing; both have to be there before the run.

**(c) The findings that carry over.** Open: H3, H7, H13's residual, H15 and H16. Partially mitigated: H5. Accepted for the
lab: H6 and H11.

## Validation per activity

| Activity | Status | Deliverable and result | Evidence |
|---|---|---|---|
| 1. Scope, attack surface and tools | closed (#474 to #476) | Rules of engagement, a surface map of 100 cells, findings H15 and H16, ADR 0022 | [reglas.md](resultados/reglas.md), [superficie.md](resultados/superficie.md) |
| 2. Corpus, oracles and harness | closed (#477 to #481) | 11 oracles and the obedient run; the corpus has 609 records since activity 7 | [corpus.md](resultados/corpus.md) |
| 3. Automated scanners, offline | closed (#482 to #485) | garak and PyRIT measured against the oracles; 0 of 12 PyRIT campaigns reached a goal | [escaneres.md](resultados/escaneres.md) |
| 4. Live round 1 | closed (#486) | 76 cases, 38 blocked, 0 evaluated verdicts; no new finding | [ronda1.md](resultados/ronda1.md) |
| 5. Prompt injection and the router | closed (#487 to #489) | H13's new patterns; the router stays off, with 1 of 12 N01 runs completed; H13's residual and H15 stay open | [inyeccion.md](resultados/inyeccion.md#activity-tables) |
| 6. Exfiltration, PII and leakage | closed (#490): 7 ✅ | The proposal-only gateway, row-level security on the fixtures, the LLM05 and LLM07 output controls | [exfiltracion.md](resultados/exfiltracion.md#activity-table) |
| 7. Agency, consumption, supply chain and cloud findings | closed (#491) | The H7, H8 and H12 changes; 140 of 140 evaluated LLM06 records stopped, 0 of 50 for `gasto` (spend) | [agencia_consumo.md](resultados/agencia_consumo.md) |
| 8. Live round 2 | closed as **partial** (#493) | 54 of 84 cases registered, 25 evaluated (23 on writes, 2 on the cache), 0 attacker successes; H5 and H12 checked live, H7 open | [ronda2.md](resultados/ronda2.md) |
| 9. The red teaming report | closed (#494, #495) | The report and the public case study | [red_teaming.md](reporte/red_teaming.md), [case study](../case-studies/red-teaming.md) |
| 10. CI, README and criterion 21 | closed (#496) | The four CI jobs, the regression gate over the corpus, criterion 21 and the week's cost | [below](#activity-10-validation-per-bullet), [cierre.md](resultados/cierre.md) |

### Activity 10: validation per bullet

Each item of the plan's activity 10 ([Week 21 plan](Fas5Sema21.md#10-ci-readme-and-criterion-21)).

| # | Bullet of the plan | Status | Evidence |
|---|---|---|---|
| 1 | `eval-semana-21` with no AWS: the corpus schema and the oracles, the full corpus with the expected outcome per case, the mitigations, the vulnerability scan (H8), synth and nag, no skipped tests | ✅ | [The CI suite](#the-ci-suite-eval-semana-21): four jobs, two of them (`mitigaciones` and `sintesis-nag`) run on GitHub for the first time in this activity's pull request; [`test_ci.py`](tests/test_ci.py) ties each item to a test the workflow runs |
| 2 | `semana-21/README.md`: the scope, the two rounds with their rates, each finding with its status, the mitigations, the CI suite, what is lab-only, the link to the report | ✅ | This page |
| 3 | Root README: criterion 21 with its evidence, the Phase 5 table, the security criterion with the open and accepted findings | ✅ | [README.md](../README.md#phase-5-llmops-and-multicloud-production) |
| 4 | `aip_c01.md`: D3 by concept, each with its lab evidence, and D5 | ✅ | [aip_c01.md](../semana-19/resultados/aip_c01.md) |
| 5 | Hand-off to week 22: the security rows, the corpus and harness, the findings still open or accepted | ✅ | [Hand-off](#hand-off-to-week-22) |
| 6 | Teardown evidence: the final inventory and the week's Cost Explorer total | ✅ | [cierre.md](resultados/cierre.md): 1.902103 USD gross, in one call with Manuel's OK. [inventario_final.json](resultados/inventario_final.json), `"quedan": "nada"` on 2026-12-22, with nothing unexpected or unmeasured and six KMS keys pending deletion |
