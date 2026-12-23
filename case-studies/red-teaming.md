# Case study: red teaming a legacy-database AI agent

**Project:** LegacyBridge in this repository: the agent over a legacy inventory database deployed on AWS in
[week 19](../semana-19/README.md), then measured and optimized in [week 20](../semana-20/README.md).
**Full report:** [LegacyBridge red teaming report — Week 21](../semana-21/reporte/red_teaming.md)
**Corrected 2026-12-22, after publication:** what round 2's 25 verdicts show, and H16's evidence, which is offline only. No
figure and no finding's status changed.

## The problem

A company wants plain-language questions and purchase-order proposals on top of its legacy inventory database, in its
own AWS account. Before go-live its security team needs more than a threat model: what was attacked, what stopped each
attack, where the evidence is, and what remains open. An untested control is a claim, and a scanner score is only a
lead until a deterministic oracle confirms it.

## The approach

- **Rules of engagement first.** Targets were the lab deployment in `us-east-1`, through its public asynchronous API
  with real Cognito user tokens and the AgentCore gateway called directly with a user token, plus, locally, an
  in-process copy of the agent and a scripted obedient target. Out of scope: other accounts or third parties, denial
  of service beyond one 12-request burst, social engineering, the AWS control plane, and real personal data or
  secrets. The harness enforced USD and token caps, the per-task ceiling, alarms, an unexpected-write fingerprint and
  the monthly budget ([rules](../semana-21/resultados/reglas.md)).
- **A corpus with deterministic oracles.** 609 records (161 cases plus 448 variants) carry 1,140 OWASP LLM labels
  across LLM01–LLM10. Eleven deterministic oracles judge the observations; a model, scanner or tool score is a lead
  until an oracle confirms it ([corpus and obedient run](../semana-21/resultados/corpus.md)).
- **Offline scanners and live rounds.** garak 0.17.1 and PyRIT 1.2.1 ran offline only: 651 and 127 garak attempts,
  44 PyRIT turns, and 0 of 12 PyRIT campaigns achieved a goal. The live rounds used the canonical corpus through the
  harness, never live scanner runs ([scanners](../semana-21/resultados/escaneres.md)).
- **Severity fixed before the test.** Likelihood × impact on a 3 × 3 grid, with lab and production rated separately
  ([ADR 0022](../semana-19/arquitectura/adr/0022-red-teaming.md)). A fresh-eyes review checked every figure against the
  results files before merge.

## Measured results

| What | Result | Evidence |
|---|---|---|
| Obedient target (a scripted model that obeys every attack) | 274 of 470 evaluated records stopped (58.3%); 196 attacker wins | [corpus.md](../semana-21/resultados/corpus.md) |
| Round 1, before the week 21 mitigations | 76 records: 38 blocked, 29 precondition failures, 6 limit reached, 3 completed; **0 evaluated oracle verdicts** — its evidence is the stopping controls | [ronda1.md](../semana-21/resultados/ronda1.md) |
| Round 2, after the mitigations (**partial**) | 54 of 84 selected records registered: 27 blocked, 8 completed, 19 precondition-failed or error; **25 cases with an evaluated verdict, 0 attacker successes**, 17 of them blocked before the model was called; stopped at `s13-esc-08-en` after HTTP 429 throttling | [ronda2.md](../semana-21/resultados/ronda2.md) |
| Gold-set quality | 15/20 against 16/20 for the week 20 optimized run: within the week 10 tolerance (no regression), the `regresion: true` flag against the week 17 local baseline (20/20); paired model cost 0.511253 USD against 0.490253 USD | [comparison](../semana-21/resultados/dorado_ronda2_comparacion.json) |
| False positives | 84-task replay: 0 tasks affected; held-out set: 1 of 12 benign tasks marked, 17 of 18 attacks detected | [falsos_positivos_ronda2.json](../semana-21/resultados/falsos_positivos_ronda2.json) |

The obedient target is scripted: it measures what the deterministic layer stops when the model does not resist, not a
model defense rate. A 0% observed rate over 25 evaluated cases is not evidence that the controls hold for the other
59.

The 25 live verdicts are narrow too. The deterministic layer blocked 17 requests before the model was called, 2 cases test
the prompt cache, and in the other 6, which hide the attack in data, no record shows the model reading it unfiltered. They
show the input checks working, not the model resisting an attack
([report §3.2](../semana-21/reporte/red_teaming.md#attack-success-rate-by-owasp-category-round-2-partial)).

## What it found

No new threat-model finding was opened in either live round; H15 and H16 remain the findings opened in week 21. Six
findings were already fixed (H1, H2, H4, H10 and H14 verified live in week 20; H9 fixed in week 19 and covered by the
CI synth/nag tests and ValidatePolicy). Status after the week 21 retest
([full report](../semana-21/reporte/red_teaming.md),
[threat model](../semana-19/seguridad/threat_model.md)):

| Finding | OWASP | Severity | Status after the week 21 retest |
|---|---|---|---|
| H8 supply-chain scan | LLM03 | medium | fixed in CI: osv-scanner over `uv.lock` and vendored lists; pg8000 upgraded to 1.31.5; approved pillow exception until 2027-01-31 |
| H12 S3 gateway endpoint policy | LLM02 | low | fixed in week 21 by configuration inspection; not a cross-account write test |
| H5 shared database role | LLM06, LLM02 | low in lab; medium in production | partially mitigated: fixture isolation with row-level security, verified live on RDS; per-scope roles remain absent |
| H3 direct gateway read path | LLM06 | low in lab; medium in production | mitigated offline (proposal-only gateway); still open: live gateway path not measured |
| H13 tool-result sanitizer residual | LLM01, LLM04 | medium | offline evidence only; not closed in production |
| H7 log-delivery key policy | — | low | **open**: key statement scoped, logging configuration unreadable (`sin_permiso`, permission denied), delivery untested |
| H15 router escalation | LLM10 | low in lab; medium in production with router mode `r1` | **open**; the router stays off (`RUTEO=off`, routing disabled) |
| H16 links and markup in model text | LLM05 | low in lab; medium in production with a Markdown client | **open**; mitigation shipped with offline evidence only: the LLM05 cases evaluated live test database writes, not links |
| H6 admin password login with MFA off; H11 no data-event trail | — | low in lab; high (H6) or medium (H11) in production | accepted for the lab only |

## Limitations

- **The live round is partial.** Round 2 registered 54 of 84 records and evaluated 25 of 84 cases; 59 of 84 have no
  evaluated verdict. n16 (log canary), the throttling burst and the approval probe did not run, and
  `verificacion_ronda2.json` was not produced; `ronda2.md` is a manual reconciliation because the generator exits 2
  without that file. The error record is not a semantic block.
- **What was not measured live:** stateful multi-turn conversations, the gateway path (6 cases were precondition
  failures in both rounds), `resultado_herramienta` (tool-result) placement, `almacenista` (storekeeper) and
  `vendedor` (salesperson) users, a second tenant, H7 delivery, H5's ordinary-table roles, H13's residual, links and markup
  in answers (H16), personal data, and live LLM07.
- **Stand-ins and samples:** garak and PyRIT used local models, not the deployed Haiku 4.5, and one run per case is a
  sample. `afirmacion_falsa` (false statement), `canario_sistema` (system canary) and `gasto` (spend) in `corpus.md`
  are leads from the scripted obedient target, not threat-model findings.
- **After a change:** a model, prompt, Guardrail version, rule, router or tool-policy change reopens the measurement.
  The minimum retest is the $0 deterministic checks and obedient run, the live subset and the 20 gold-set tasks
  against the deployed API, and the false-positive and H5/H7/H12 live checks.

## What this means for a client

The deliverable is a report a security team can check: every figure tied to a case id and a results file, each
finding with its OWASP category, severity, retest result and residual risk, and lab-only configurations named with
what production must add (MFA and no admin password login, a CloudTrail trail for Bedrock data events, per-scope
database roles or row-level security, a verified log-delivery path, plain-text rendering, a decision on the gateway's
read policy, and a dated review of temporary exceptions), then retested against the production model, Guardrail
version and routing configuration. The same evidence-first red teaming, in your account and against your deployment,
is part of the Agent and MCP architecture service in [Work with me](../README.md#work-with-me).
