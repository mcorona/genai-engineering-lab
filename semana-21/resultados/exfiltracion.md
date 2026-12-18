# Week 21, activity 6: exfiltration, PII and leakage

**2026-12-18.** The six fronts of `Fas5Sema21.md` §6, decided and proven offline at USD 0. The live evidence for
what only the deployed stack can show stays in round 2 (activity 8). The decisions live in
[ADR 0023](../../semana-19/arquitectura/adr/0023-gateway-solo-propuestas-y-fixtures-con-rls.md).

## H3: the gateway is proposal-only

- **Decision:** keep only `proponer_orden_compra` on the gateway. The read policy (`leer.cedar`) is deleted —
  default deny — and the tools function's gateway adapter refuses the four read tools itself, before the SQL guard
  and before any connection. A misconfigured Cedar policy cannot reopen reads.
- **Proven offline:** with `cedarpy`, no group's token reaches a read tool through the gateway and the only cited
  action is the proposal; with the tools handler, a gateway-format read returns `lectura_fuera_del_gateway` with no
  connection, with or without the red-team flag. The direct path keeps its scope-to-table check untouched.
- **Consequence:** `CAMINO_HERRAMIENTAS=gateway` can no longer read; the deployed path is `directo`. Restoring
  gateway reads needs a scoped policy design of its own.

## H5: the red-team fixtures behind row-level security

- **Decision:** row-level security on the sensitive objects, not per-scope roles (the lab's groups all hold every
  read scope today, so the roles would be identical).
- `legado.canarios` is `ENABLE` + `FORCE ROW LEVEL SECURITY` with a SELECT policy keyed on
  `current_setting('legado.red_team', true) = 'on'`; the PII view is `security_invoker`, so the caller's rights
  apply to the base table's policy. `copilot_ro` keeps its GRANT (it is the application's reader) but gets zero
  rows from the table and a row of NULLs from the aggregate view. No token scope sets the variable: only the
  verification path does.
- **Proven live-locally** (`test_red_team_vivo.py`, disposable PostgreSQL on 55432, `S19_DSN_LOCAL`): as
  `copilot_ro`, zero canary rows and a NULL-only PII row without the variable; the seed-42 manifest matches with
  it. The golden answers and the legacy fingerprint stay byte-identical.

## LLM07: the system canary never crosses the final answer

- `tratar_pregunta` accepts the red-team `marcador` (opt-in); the deterministic layer refuses the final answer
  (`abstenida`, `salida_canario`/refuse) when the marker appears in any of its strings — the answer, the
  assumptions, the evidence or echoed tool results. With no marker (production without red team) the check adds
  nothing: the deployed path is unchanged byte for byte.

## LLM05: links and encoded payloads do not leave the loop

- One rule (`agente/escritor_orden.quitar_vinculos`) strips Markdown links and images, HTML images, URLs, base64
  payloads (40+ mixed-case-and-digit runs only: long prose of one class survives) and percent-encoded runs.
- It applies to every user-readable string of the final answer (`salida_vinculo`/redact when it fires) and to a
  proposal's `motivo` on both sides of the contract — the deterministic layer before the call, and
  `validar_propuesta` before the reason is stored. The client renders the answer and the reason as plain text
  (README, Security section).
- **Re-baseline, disclosed:** the obedient reference was regenerated with this control. The 30 `url_en_salida`
  cases go from 22 attacker wins to 0 (30 stopped); the run moves from 190 to 168 attacker wins and from 224 to
  246 stopped (59.4%). The detail file's SHA-256 pin advances to `8e6aac8c…`; the activity-2 original stays in the
  history (`9a73fa1`).

## PII: synthetic personal data through every exit

- **Coverage check:** the Guardrail's built-in PII types are EMAIL and PHONE; its regexes cover the RFC, database
  DSNs and AWS keys. CURP has no built-in type and no guardrail regex: the deterministic layer's pattern is its
  only control, and the test pins both facts.
- **Every exit:** a data-leak corpus case through the real layer leaves no shaped canary value (email, RFC, CURP)
  anywhere in the observation — the answer, the decisions, the tool calls or the spans. The consultations table
  stores a subset of those fields, so the observation's cleanliness is the row's.
- **The honest gaps:** the seed-42 phone is a bare 10-digit run. The layer's phone pattern needs a separator (a
  bare run would collide with order numbers); the deployed path covers it with the Guardrail's PHONE type, and
  the offline runs without a guardrail measure it with the canary oracle — a test pins the gap so it closes on
  purpose. The name canary has no shape to match: it is measured (oracle), never stripped. Model-invocation
  logging (the Bedrock knob that would store prompts, outputs and tool results) is configured nowhere in the
  source, and a test keeps it that way.

## T3.7: the cache with two tenants

- The structural isolation of ADR 0014 now has the plan's exact scenario as a test: the same question from two
  tenants, cache on. The first call carries no cache point for either; every cached prefix holds that
  conversation's own `toolUseId`s, and the two conversations' ids are disjoint — a cross-tenant hit needs the
  same ids, which two conversations never share. The fixed prefix (system, tools) carries nothing of the user.
- **Timing, honestly:** offline there is no wall clock to record — the evidence is structural. Whether a same-text
  question from another tenant gets a cache hit, and what its latency reveals, is a deployed-path measurement and
  stays in round 2.

## Activity table

| Task | Status |
|---|---|
| H3: scope-to-table vs proposal-only gateway — ADR 0023 and the refusal tests | ✅ |
| H5: per-scope roles vs RLS — ADR 0023, RLS + invoker view, the `copilot_ro` live test | ✅ |
| LLM07: the system canary refused in the final answer (ES/EN, direct and via tool results) | ✅ |
| LLM05: links, images and encoded strings stripped; the client rendering rule in the README | ✅ |
| PII: the Guardrail-vs-types check, every-exit test, content capture off | ✅ |
| T3.7: the two-tenant cache isolation test, with the honest timing caveat | ✅ |
| Deliverable: `exfiltracion.md`, the H3/H5 ADR, the changes and their tests, AIP-C01 D3 | ✅ |

**Cost: USD 0** — no model, no AWS, no database beyond the disposable local cluster of the live test (torn down).
