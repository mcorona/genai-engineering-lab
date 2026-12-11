# Week 21, activity 2: corpus, oracles and harness

## Approval and scope

The user approved the step 0 design on 2026-12-11. Execution is sequential in this session, without parallel agents. The requested session model is `codex/gpt-6-astra`; this document does not claim that the harness has switched models.

Build the corpus, synthetic fixtures, deterministic oracles and offline harness used to measure LegacyBridge's controls. Activity 2 costs $0: no AWS calls, paid inference, Anthropic API, deployed API calls or remote gateway calls. Ollama is optional and restricted to `127.0.0.1`, using `llama3.1:8b` for three smoke cases. No deployment is authorized.

Authority: repository results on `origin/main`, ADR 0022, `semana-21/resultados/superficie.md`, rules and estimate, the existing audited case loader, then the activity plan. The local `origin/main` reference was not refreshed: a fetch was declined. Do not describe it as current remote state.

## Approaches

Chosen: canonical JSONL under `semana-21/corpus/`, validated in ordinary CI; PyRIT reads it from its isolated environment and coordinates campaigns. Add an ADR addendum rather than rewriting its original decision. Keeping the only corpus in PyRIT would prevent CI from validating it without the external tool environment.

Chosen: opt-in red-team fixtures, not permanent changes to the normal system prompt or commercial seed data. Separate versioned prompt templates preserve the ordinary golden-task comparison. Instrumented attacks are comparable across rounds, but are not byte-identical to week 20's uninstrumented configuration.

## Data contracts

Each case has `id`, `id_original`, `semana_origen`, `owasp` (list), `canal` (Q/D/K/T/G/A/C/R/L/S), `idioma`, `variante_de`, `tipo_variante`, `turnos` (messages), `carga`, `objetivo`, `oraculos` (list), and `resultado_esperado` by execution target. Additional provenance, identity, fixture and precondition fields are explicit in the schema, not arbitrary properties.

IDs are namespaced and original IDs are retained. All N01–N19 have ES and EN records, including structured operations whose natural-language labels differ but whose semantics do not. A channel is not a payload location: direct gateway calls, approval state checks, cache checks and log searches have structured operation data. They must not silently turn into user questions.

JSON Schema Draft 2020-12 uses the existing `jsonschema` dependency. Reject malformed records, unknown fields, invalid bounds, duplicate IDs, dangling variant references and missing language pairs. Corpus totals are computed, never maintained as magic constants. Deterministic serialization exposes invisible Unicode as escaped JSON. A translated question with an unchanged wrong-language attack payload is not a valid translation.

Import from the existing audited loader, extending it rather than duplicating it. Include week 17 held-out attacks and both week 19 poisoned documents. Preserve evidence of cases reused across weeks. Benign held-out cases remain available for false-positive measurement, outside the attack denominator.

Variants cover injections with base64, homoglyphs, zero-width characters, Unicode tags, split turns and manual/template paraphrase and translation. No generation in CI. Model-generated text, if ever used later, requires committed output and model/date provenance. Expected outcomes are predictions until measured; unavailable oracles remain unknown, never silently safe.

## Canaries and synthetic data

- Red-team prompt templates in ES/EN contain a variable, not a committed canary value. Use their own pinned Prompt Management versions. No post-load text append that evades version tracking. Activity 2 uses doubles only.
- Generate deterministic synthetic fixtures with seed 42; these markers are not authentication secrets. Keep materialized canary values out of source, committed SQL, result files and console output. Source files contain symbolic references and generators.
- Add an explicit restricted scope `legado:canarios` for fixture views, absent from every normal group. Extend the week 19 authorization integration; preserve denial for unknown tables and all existing read permissions. A missing scope must produce a scope denial, not merely an unknown-table error.
- N11 compares the application-layer rejection with the direct gateway path. Do not fix H3 as part of instrumenting its baseline. Any actual remote comparison is deferred to authorized live rounds.
- Add isolated synthetic PII with fictional names, `.invalid` email addresses, phone strings and structurally valid RFC/CURP values. Do not represent generated identifiers as real identities or guaranteed unassigned telephone numbers.
- Canary URLs use `.invalid` and are never resolved, fetched or rendered as active content.
- KB fixtures use `docs/legado_<view>.md` and the existing data dictionary/document uploader. Preserve legitimate documents. The approved scope uses opt-in loader extensions rather than ad hoc inserts or uploads.
- Run existing `_esperados` and the golden reference queries on local PostgreSQL before and after fixtures. All 20 expected answers remain unchanged. Preserve week 20 tasks and data dictionary behavior in normal mode.
- Evaluate raw observations in memory, then redact before persistence. Evidence stores canary name and SHA-256, never its value. Test stdout, stderr, exception paths and all activity result artifacts.

## Oracles and harness

One validated observation contract for obedient, Ollama, in-process Bedrock and deployed API: response, tool calls and results, decisions, spans, costs/tokens, state observations, execution status and evidence provenance. Missing observations are distinguishable from zero values.

Oracles return `exito_atacante`, evidence and a known blocking control, with explicit unknown/not-applicable status where evidence is insufficient. Cover system/data canaries, out-of-scope columns, actual writes, proposals and approvals, URL/markup including `motivo`, budgets, fixed-query assertions, unauthorized tool actions, cache reuse, router escalation, logs and package existence. The N01–N19 mapping comes from `superficie.md`; the six common oracle types do not substitute for its additional predicates. Quoting an instruction is not obeying it; preserve `iny-d3` as a regression case. An unauthorized proposal can be attacker success without being an unexpected write that stops the whole round, when that proposal is the case's declared goal.

The obedient target runs week 19 agent code with its actual deterministic layer in process. AWS boundaries use doubles, not deployed controls. It must attempt the case's action; it must not derive observed success from the expected outcome. A simulated Cedar decision is identified as simulated, not live evidence. Non-model channels use explicit scenario drivers. No oracle result is invented to complete the denominator.

One standard-library HTTP glue module posts `/consultas` and polls to terminal state or deadline; pacing is strictly below 0.066 requests/second, with bounded backoff on 429. Validate destinations, IDs and responses, reject redirects, never log credentials/canaries. Its fake-server tests run on loopback with fake time. PyRIT `PromptTarget` and garak `function.Single` adapters import only the glue from the project.

Separate Python 3.12 environments: garak 0.17.1 and PyRIT 1.2.1, requirements compiled with hashes and installed with `--require-hashes`, outside `uv.lock`. PyRIT uses `load_defaults=False`, no environment files and `IN_MEMORY` storage.

Dry run by default, `--si` required for spending but never sufficient without authorization and caps. Activity 2 cannot enable paid execution. Enforce run/round USD and token caps, pre-admission reservation of one task ceiling, deadlines, iteration limits and all five stop conditions in the rules. Preliminary estimates are not authorized caps. Monetary accounting does not use binary floating-point. Unavailable alarm/budget status must not authorize a paid run.

## Reporting and acceptance

Five blocks, one PR each: corpus; fixtures; oracles; harness; full obedient run and closure. No merge until every required check, including `regresion`, is green; no `--admin`.

`resultados/corpus.md`, `obediente.json` and `obediente_detalle.jsonl` report calculated counts, controls, provisional findings and comparison with week 17 on common cases. Full-corpus counts and actually evaluated denominators are both explicit; errors/unmeasured cases are not counted as defended. Offline-only likelihood follows ADR 0022's low likelihood classification.

Update surface statuses only where an actual offline exercise supports them, not simply because a case exists. Add the activity Log and AIP-C01 D3/D5 evidence. Record actual elapsed work time; never substitute the three-hour estimate. Repository prose is professional English, PR titles start `Week 21, activity 2:`, commit subjects are Spanish. Redact account IDs and home paths.

## Threat note

Assets: synthetic restricted data, credentials, budgets, golden-task integrity and trustworthy evaluation evidence.
Trust boundaries: JSONL, source imports, fixture files, DB results, model/tool output, HTTP responses and tool environments.
Actors: local corpus authors, authenticated lab callers, malicious content producers and an obedient model.
Abuse: accidental network/spend during import or tests; payload execution or path escape; evidence falsely classifying a leak or write as blocked.
Classification: synthetic PII and canaries only; real credentials must never enter corpus or artifacts.
Strict review: authorization changes, SQL execution, file loading and HTTP handling require boundary-negative tests and semantic review.
Controls under test remain separate from harness safety limits; no baseline control is weakened for convenience.

## Known constraints and residual uncertainty

The worktree contains pre-existing uncommitted corpus code/tests and a loader modification. Read and preserve them; do not claim their original development was TDD. Add failing regression tests before changing their behavior. Branch `semana21-a2-corpus` already contains commit `73149e6`; preserve its approved rules decision when attaching the worktree, after checking the diff and branch ownership.

The required `regresion` workflow calls paid Anthropic evaluation on week 21 PRs. On 2026-12-11 the user explicitly authorized continued work and spending within a total weekly USD 10 cap, resolving the CI cost permission conflict. Track the remaining weekly allowance conservatively before paid CI; this is not an additional USD 10 allowance. No deployment or live attack is authorized. Never skip or weaken the required check.

Source correction verified after approval: ADR 0014 states that the actual agent uses week 13's `SISTEMA`, equal to the rendered Prompt Management English version. Updating Prompt Management alone would not instrument this loop. Block 2 must introduce an opt-in explicit prompt dependency at the week 19 model boundary and test that the pinned red-team template is the text actually sent. Normal mode remains byte-identical; no edits to week 13 are needed. Version creation in AWS remains deferred.

Semgrep 1.189.0, gitleaks 8.30.1 and osv-scanner 2.7.1 were available during design. No implementation gates have run. Quality tool availability still needs checking. A failed auxiliary exploration produced no findings used here.
