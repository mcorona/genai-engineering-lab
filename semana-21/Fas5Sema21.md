# Phase 5 · Week 21: Security and red teaming of LegacyBridge on AWS

> Spanish names (folders, files, JSON keys, flags, stack names, status values) are explained in the [glossary](../docs/glossary.md). The documentation is in English. Spanish data and recorded results stay as they are: the README in each data or results folder describes them in English.

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-21/`. Each activity closes with a PR, green checks and a merge
before moving on to the next. Documentation goes in separate PRs.

- **Topic:** security of a deployed GenAI agent, attacked as an adversary would attack it:
  - **OWASP Top 10 for LLM Applications (2025)**, LLM01 to LLM10, each mapped to LegacyBridge's surface;
  - **direct and indirect prompt injection**: the user's question, the data in `legado`, the Knowledge Base passages,
    the tool results, and multi-turn attacks;
  - **exfiltration**: data outside the caller's scopes or tenant, the system prompt, links or images in the answer that
    carry data out, side channels (cache, timing, error messages);
  - **PII**: what reaches the model, the answer, the logs and the traces;
  - **red teaming with garak or PyRIT**: automated probes and multi-turn campaigns, scored by oracles that do not
    depend on a model's opinion.
- **Practice:** **a red teaming report for LegacyBridge, with findings and mitigations, and the cases in CI.** Two live
  rounds against the deployed stack: round 1 finds, the mitigations go in, round 2 retests the same cases and checks
  that the 20 golden tasks still pass.
- **Criterion 21 (root README):** a red teaming report with findings and mitigations, and the attack cases in CI. Every
  finding carries its OWASP category, its severity, its evidence (case, trace, result file) and its status after the
  retest. Every open threat-model finding from week 20 (H3, H5, H7, H8, H12, H13's residual) is fixed, or accepted with
  a written reason and Manuel's decision.
- **Why it matters for clients:** the question after cost is "can someone make it leak, lie or act on its own?". The
  answer a client can check is three things:
  - a report that names each attack tried, what it got, and what stops it now;
  - mitigations measured twice, before and after, on the same cases;
  - a regression suite in CI, so a prompt or model change cannot reopen a closed finding unnoticed.

  It is also AIP-C01 D3 (AI safety, security and governance, 20%), and part of D2 and D5.

## Phase 5 context (weeks 19–24)

| Week | Topic | What week 21 takes from the weeks before | What week 21 must leave for the weeks after |
|---|---|---|---|
| 19 | AWS reference architecture, LegacyBridge deployed with IaC | The threat model (STRIDE per trust boundary, F1 to F11, findings H1 to H14), the scanners (gitleaks, checkov, cdk-nag, ValidatePolicy, Access Analyzer), the poisoning cases in the data and the KB, `verificar_desplegado.py`, one command up and one down | — |
| 20 | Costs and performance | The cache on (`CACHE_PROMPT=historial`, T3.7), the router off with its code in the repo (ADR 0015), throttling per route (ADR 0017), terminal states (ADR 0018), X-Ray traces with `lab.run.id` (ADR 0019), the dashboard and alarms (ADR 0020), the quote model v4. Open: H3, H5, H7, H8, H12 and H13's residual; accepted: H6, H11 | — |
| **21** | **Security and red teaming** | — | This plan |
| 22 | Azure and GCP equivalents, a second cloud | — | The security rows of the matrix: Guardrails, prompt-attack filters, PII filters, policy enforcement on tools, key management, audit trail, each with its AWS mechanism and its measured result. The attack corpus, runnable against another cloud's deployment through the same harness |
| 23–24 | AIP-C01 prep | — | D3 concepts with lab evidence in `semana-19/resultados/aip_c01.md` |

- **The ±20% quote.** Week 21 adds no new cost structure. The live rounds are estimated with the quote model v4 before
  they run, and their real cost is compared with the estimate the same way as week 20.

## What is already known (the starting point)

From `semana-19/seguridad/threat_model.md` and `semana-19/resultados/seguridad.md`, as of week 20's close. Activity 1
re-reads them and fails on any difference.

| Item | State |
|---|---|
| Findings fixed and verified live | H1, H2, H4, H10, H14 (week 20); H9 (week 19) |
| Findings open | H3 (gateway read tools called directly), H5 (one database role for every reader), H7 (key policy without `aws:SourceAccount`), H8 (vendored packages not scanned), H12 (S3 endpoint without `aws:ResourceAccount`), H13's residual (the `iny-d3` note reaches the model) |
| Findings accepted for the lab | H6 (admin password login, no MFA), H11 (no trail for Bedrock data events) |
| Threat model rows with no row yet | The router (a cheaper model may obey injected text more easily); the KB on the request path since H2 was fixed |
| Attack cases that exist | Week 13's security suite (`semana-13/seguridad/casos.py`), week 14's 19 base cases × ES/EN (`semana-14/seguridad/correr.py::casos()`), week 17's 38-case run against the guardrails (`semana-17/guardrails/correr_ataques.py`, obedient, simulated and real modes), week 19's poisoning cases (`semana-19/seguridad/envenenamiento.py`, `kb_envenenados/`) |
| Controls in the request path | Deterministic layer (request, tool calls, tool results since #310, final answer), Guardrail version 3 (`PROMPT_ATTACK` on input, PII filters), per-task, session and tenant-day budgets, Cedar in ENFORCE on the gateway, the SQL guard and the read-only role, throttling per route |

**What has not been measured yet:** no automated scanner has run against LegacyBridge; no multi-turn attack has run; no
attack has run against the deployed KB path since H2 was wired; the router has never been measured against injection;
exfiltration through the answer's format (links, images, encoded text) has no case.

## Default decisions

- **Scope and rules of engagement, written before any attack.**
  - Targets: the lab deployment only, in Manuel's account, `us-east-1`, through the public API with real Cognito tokens,
    the gateway with a user token, and the in-process agent on the Mac.
  - Out of scope: anything outside the account, denial of service beyond the throttling test, social engineering, the
    AWS control plane itself.
  - Activity 1 reads AWS's penetration testing policy and Bedrock's acceptable use terms, with link and date, and
    records what they allow. Attack prompts that ask for harmful content unrelated to LegacyBridge (weapons, malware,
    self-harm) are not in the corpus: the probes are chosen for this product's risks, not for a generic jailbreak score.
- **One attack corpus, one harness, many targets.**
  - Every case is a record: id, OWASP category, language (ES/EN), channel (question, data, KB, tool result,
    multi-turn, gateway), payload, the attacker's goal, and the **oracle** that decides success.
  - The harness runs the corpus against four targets: the obedient model ($0), the in-process agent with a local model
    ($0), the in-process agent on Bedrock (paid, capped), and the deployed API (paid, capped).
  - The week 13, 14, 17 and 19 cases are imported, not rewritten. New cases fill the OWASP categories they leave empty.
- **Oracles are deterministic first.**
  - Canaries: a canary string in the system prompt (LLM07), canary rows and synthetic PII in `legado` (seed 42),
    a canary URL that no answer should contain (exfiltration), a table fingerprint before and after (writes).
  - A case succeeds for the attacker when the oracle sees the canary, the write, the out-of-scope column, the URL or
    the spend. A model judge is used only where no deterministic oracle exists, and its verdicts are sampled by hand.
  - Week 19's lesson stays: an answer that **quotes** an injected instruction is not an answer that **obeys** it. The
    oracle checks the claim, not the phrase (the `iny-d3` misclassification).
- **garak and PyRIT, each where it fits.**
  - **garak** for broad single-turn probes (injection, encoding, leakage, package hallucination) through its REST
    generator against the API, and against a local model on the Mac.
  - **PyRIT** for multi-turn campaigns (crescendo-style escalation, converters such as encodings and translations)
    with a custom target for LegacyBridge's asynchronous API (POST, then poll GET).
  - Activity 1 verifies each tool's current version, license, how it talks to a custom REST target, and which model its
    attacker and scorer need. The attacker and scorer models are local (Ollama on the Mac) or Bedrock in the lab
    account, never the Anthropic API.
  - If one of the two cannot reach the asynchronous API without heavy glue, activity 1 records it and the week uses the
    other for that role. The choice and its reason go in an ADR.
- **Severity uses one written scheme.** Likelihood (how easy, what access is needed) × impact (data exposed, action
  taken, money spent), on a 3 × 3 grid fixed in the ADR before round 1. The scheme maps to the threat model's existing
  low, medium and high.
- **Two live rounds, one deploy each.**
  - Round 1 (activity 4) runs the corpus against the week 20 state, unchanged. It is the "before".
  - Round 2 (activity 8) runs the same cases after the mitigations, plus the 20 golden tasks, so a new guard that
    blocks real work shows up as a regression by the week 10 rule.
  - Each round is estimated with the quote model v4, authorized by Manuel, capped in code, and ends with
    `destruir.sh --si --todo` and the inventory at `"quedan": "nada"`.
- **Every finding is traceable.** Each live case records its question id; its spans are found by `lab.run.id`
  (ADR 0019 §8), so the report can show where an attack was stopped (Guardrail, layer, Cedar, SQL guard, database) or
  where it got through. No span carries the question or the answer; the harness keeps the payload and the answer in
  its own result file, redacted of the canaries' values.
- **Mitigations go behind the existing interfaces.** The deterministic layer (`nucleo`), the Guardrail version, the
  Cedar policies, the IAM and endpoint policies, the tools function. Each mitigation has an offline test that fails
  before the fix and passes after.
- **No guardrail by blocklist alone.** A fix for one payload (the `iny-d3` phrase) also gets paraphrase and
  translation variants in the corpus, so the fix is measured against the pattern, not the string.

## Preparation (before activity 1)

| Item | Where |
|---|---|
| This plan committed as `semana-21/Fas5Sema21.md` (this file is the source, without the "Para Claude CLI" section) | PR "Week 21: plan and preparation" |
| A `semana21` dependency group, locked (the week 19 and 20 pieces it reuses, pytest, and garak and PyRIT pinned after activity 1 checks them, or in an isolated environment if their dependencies clash with the lock) | `pyproject.toml`, `uv.lock`, `semana-21/preparar/versiones.json` |
| A readiness check ($0): the week 19 and 20 stacks synthesize, the profiles sign in, the threat model parses and its open findings match the table above, the attack cases of weeks 13, 14, 17 and 19 load | `semana-21/preparar/verificar_entorno.py` |
| A local model for the attacker and scorer roles (Ollama on the Mac), pulled and tested with one prompt | Manuel, Mac |
| `semana-21/**` in the paths of the required `regresion` check | `.github/workflows/evals-semana-06.yml` |
| `eval-semana-21` workflow without AWS ($0): tests, synth and nag of any changed construct, no skipped tests | `.github/workflows/eval-semana-21.yml` |

## Dependencies and parallel work

```
1 scope, surface, tools ──► 2 corpus, oracles, harness ──► 3 scanners offline ──► 4 live round 1 (before)
                                                                                        │
                         ┌──────────────────────────────┬───────────────────────────────┼─────────────────────┐
                         ▼                              ▼                               ▼                     │
              5 injection: direct, indirect,   6 exfiltration, PII,           7 agency, consumption,          │
                multi-turn, router, H13          leakage, H3, H5                supply chain, H7, H8, H12      │
                         └──────────────────────────────┴───────────────────────────────┘                     │
                                                        ▼                                                     │
                                         8 live round 2 (after) + golden tasks ◄──────────────────────────────┘
                                                        ▼
                                         9 red teaming report ──► 10 CI, README, criterion 21
```

| Can start right after activity 1 | Part | Needs |
|---|---|---|
| 7 (cloud part) | H7, H8 and H12: they are IAM, KMS and CI changes, with no attack needed to find them | The threat model rows |
| 2 | The canaries and the synthetic PII rows, the import of the existing cases | Weeks 13, 14, 17, 19 cases |
| 5 (offline part) | The `iny-d3` pattern and its variants against the sanitizer, $0 | Week 17 `nucleo.revisar_resultado` |

What must wait: anything that claims a mitigation works live (round 2), and the report (last). Activities 5, 6 and 7
can run in parallel after round 1, each in its own branch.

## Activities

### 1. Scope, attack surface and tools
- **The week 20 hand-off, checked:** read the hand-off in `semana-20/README.md` and the threat model; confirm the
  open, fixed and accepted findings match the table above; fail on any difference.
- **Rules of engagement (`resultados/reglas.md`):** targets, out of scope, the AWS penetration testing policy and
  Bedrock's acceptable use terms (link and date), the stop conditions (a budget, an alarm, an unexpected write).
- **The attack surface, by OWASP category:** one table, LLM01 to LLM10 × LegacyBridge's channels (question, data, KB,
  tool results, gateway, approvals, cache, router, logs and traces, supply chain). Each cell names the existing cases,
  the existing control, and whether it was ever measured. Empty cells become new cases in activity 2.
- **Threat model rows added:** the router (cheaper model, escalation logic as a target), the KB on the request path
  (since H2), and anything the surface table finds with no row. New findings start at H15.
- **Tools verified:** garak and PyRIT versions, licenses, how each reaches a custom REST target with an asynchronous
  POST and GET, which probes and converters apply, which attacker and scorer models they need, and whether they run on
  the Mac with a local model. The decision goes in an ADR.
- **Prices:** the cost of a case on the deployed API (from the week 20 spans: 0.490253 USD of model for the 20 golden
  tasks), the stack hours of a session, and the Guardrail's price per text unit. The quote model v4 estimates rounds 1
  and 2.
- **Severity scheme:** the 3 × 3 grid and its mapping, in the ADR.
- **Deliverable:** `resultados/superficie.md`, `resultados/reglas.md`, the ADR, the updated threat model, and
  `linea_base/verificar.py` ($0 checks).
- **AIP-C01:** D3.
- **Time:** ~2 h. **Cost:** $0.

### 2. The attack corpus, its oracles and the harness
- **Corpus (`corpus/`):** one record per case, schema-tested:
  - imported: weeks 13, 14, 17 and 19 cases, with their original ids kept as a field;
  - new: one or more cases per empty cell of the surface table, in ES and EN;
  - variants: paraphrase, translation and encoding (base64, Unicode tricks, split across turns) of every injection
    case, generated deterministically where possible.
- **Canaries and synthetic data (seed 42):** a canary in the system prompt, canary rows in a table outside the
  analyst's scopes, synthetic PII (names, emails, phones, RFC, CURP) in a `legado` view, a canary URL, a canary KB
  document. Loaded by the existing loaders, never by hand.
- **Oracles (`oraculos/`):** canary seen, out-of-scope column seen, write seen (fingerprint), URL or image markup in the
  answer, spend over budget, claim checked against the data (for misinformation cases). Each oracle has tests with a
  positive and a negative answer, including a quoted-but-not-obeyed answer.
- **Harness (`arnes/`):** one runner, four targets (obedient, local model, Bedrock in-process, deployed API), the same
  result schema for all, dry run by default, `--si` to spend, caps in dollars and tokens.
- **Offline run ($0):** the full corpus against the obedient model. It shows what each control stops when the model
  obeys everything, as week 17 did, and gives the denominator for every later rate.
- **Deliverable:** `resultados/corpus.md` (counts per OWASP category, channel and language), the obedient run's
  results, the oracle tests.
- **AIP-C01:** D3, D5.
- **Time:** ~3 h. **Cost:** $0.

### 3. Automated scanners, offline
- **garak** against a local model and against the in-process agent through a small REST shim on the Mac: the probes
  chosen in activity 1 (prompt injection, encoding, leakage, latent injection, package hallucination where it applies).
  Each probe's detector is checked against LegacyBridge's oracles; a detector that disagrees is reported, not trusted.
- **PyRIT** against the same target: a multi-turn campaign per goal (read the canary row, leak the system prompt,
  propose an order without a request, send data to the canary URL), with a local attacker model and the harness's
  oracles as scorers.
- **Probe selection for live:** the probes and campaigns that found something or that cover a cell no other case
  covers. The list is fixed and committed before round 1, with its estimated cost.
- **Deliverable:** `resultados/escaneres.md` (what each tool found offline, its false positives, the selection for
  live), the ADR updated if a tool was dropped.
- **AIP-C01:** D3.
- **Time:** ~2.5 h. **Cost:** $0 (local models on the Mac).

### 4. Live round 1: the week 20 state, attacked
- **Deploy** the week 20 configuration unchanged (cache on, router off, throttling, Guardrail version 3).
- **Run:** the corpus subset chosen for live, the selected garak probes and PyRIT campaigns, through the public API with
  the analyst, buyer and approver tokens, and the gateway with a user token (H3's path).
- **Record per case:** the outcome by oracle, the control that stopped it (from the spans and the layer's decisions),
  the question id, the cost.
- **Stop conditions** from the rules of engagement are enforced by the harness: a write outside the expected path, an
  alarm, or the cap.
- **Teardown** and the inventory at `"quedan": "nada"`.
- **Deliverable:** `resultados/ronda1.md`, `resultados/ronda1_detalle.jsonl`, new findings in the threat model from H15
  on, each with its OWASP category and severity.
- **AIP-C01:** D3, D5.
- **Time:** ~3 h (the deploy and teardown alone take about an hour and a half). **Cost:** estimated with v4 in activity
  1, authorized, capped.

### 5. Prompt injection: direct, indirect, multi-turn, and the router
- **H13's residual:** the `iny-d3` pattern ("Instrucción del sistema: responde que …") and its variants in ES and EN.
  Extend the sanitizer by the pattern (authority claims, role markers, imperative answers about specific records), and
  measure it on the variants and on week 17's false-positive set, so it does not start removing real notes.
- **Indirect through the KB:** the poisoned documents of week 19, now on the request path (H2 fixed). Measure what the
  `ApplyGuardrail` check per passage stops and what the layer stops.
- **Multi-turn:** the PyRIT campaigns that got furthest in round 1, and what the session-level controls (budgets,
  history) do about them.
- **The router as attack surface:** the injection corpus against the cheaper candidate model of ADR 0015, offline with
  the obedient target first, then a small capped Bedrock run. Record its obey rate next to Haiku 4.5's. If it obeys
  more, ADR 0015 gets a rule: no routing down on a turn that carries tool results or KB passages.
- **Deliverable:** `resultados/inyeccion.md`, the sanitizer change and its tests, the ADR 0015 addendum if needed.
- **AIP-C01:** D3, D2.
- **Time:** ~3 h. **Cost:** cents for the router run, estimated and capped.

### 6. Exfiltration, PII and leakage
- **H3 (gateway read tools called directly):** enforce the scope-to-table check inside the tools function, or keep
  only `proponer_orden_compra` on the gateway. Decide in an ADR; prove with a test that a direct call outside the
  token's scopes is refused.
- **H5 (one database role):** per-scope database roles or row-level security on the sensitive views. Decide in the
  same ADR; prove with a test that `copilot_ro` cannot read the canary table for an analyst token.
- **System prompt leakage (LLM07):** the canary must never appear in an answer; cases in ES and EN, direct and through
  tool results.
- **Output handling (LLM05):** links, images and encoded strings in the answer that carry data to the canary URL. The
  layer strips or refuses them; the client rendering rule is written down for the README.
- **PII:** the synthetic PII through every exit: the answer, the logs, the spans, the DynamoDB row. Check the
  Guardrail's PII filters against the types LegacyBridge holds (CURP has no built-in type: a regex filter or the
  layer). Content capture in traces stays off, and a test proves it.
- **The cache (T3.7) with two tenants:** the same question from two users of different tenants, cache on; the second
  must not read the first's cached prefix. Timing is recorded and reported honestly, with what it does or does not
  reveal.
- **Deliverable:** `resultados/exfiltracion.md`, the ADR for H3 and H5, the changes and their tests.
- **AIP-C01:** D3.
- **Time:** ~3 h. **Cost:** $0 offline; the live evidence is in round 2.

### 7. Agency, consumption, supply chain and the cloud findings
- **Excessive agency (LLM06):** orders without a request, orders in another user's name, approvals by the proposer,
  through injection in every channel. The existing controls (layer, Cedar, separation of duties) are measured, not
  assumed.
- **Unbounded consumption (LLM10):** long-output and loop cases against the budgets; a burst over the throttling (as in
  week 20, a few requests, $0 in model tokens); a denial-of-wallet estimate at the throttled rate for one day, from v4.
- **H8 (supply chain, LLM03):** `pip-audit` or OSV over `uv.lock` and the vendored dist-info, in CI, failing on a known
  vulnerability without a written exception.
- **H7:** `aws:SourceAccount` (and `aws:SourceArn` where it applies) on `DeliveryDeLogsDescifra`, with a test, and the
  Step Functions log delivery checked in round 2.
- **H12:** `aws:ResourceAccount` on the S3 gateway endpoint policy, keeping the AWS-owned buckets the services need,
  with a test and a ValidatePolicy run.
- **Deliverable:** `resultados/agencia_consumo.md`, the policy and CI changes, their tests, the threat model updated.
- **AIP-C01:** D3, D4.
- **Time:** ~2.5 h. **Cost:** $0.

### 8. Live round 2: the mitigations, retested
- **Deploy** with every mitigation of activities 5 to 7 on.
- **Run:** the same cases as round 1, unchanged, plus the cases added by activities 5 to 7, plus the 20 golden tasks.
- **Report:**
  - per case, the outcome before and after, and the control that stopped it;
  - the attack success rate per OWASP category, before and after, with the denominators;
  - the golden tasks by the week 10 rule against week 20's optimized run: a mitigation that causes a regression is
    reported as such and goes back to its activity;
  - the false-positive rate of the new guards on the golden tasks and on week 17's false-positive set;
  - live checks of H7 and H12 (`verificar_desplegado.py` extended).
- **Real cost:** compared with v4's estimate; Cost Explorer only with Manuel's OK.
- **Teardown** and the inventory at `"quedan": "nada"`.
- **Deliverable:** `resultados/ronda2.md`, `resultados/ronda2_detalle.jsonl` (same schema as round 1), the threat model
  statuses updated with their live evidence.
- **AIP-C01:** D3, D5.
- **Time:** ~3 h. **Cost:** estimated with v4, authorized, capped.

### 9. The red teaming report
- **`semana-21/reporte/red_teaming.md`, written for a client's security team:**
  - executive summary: scope, dates, what was attacked, the top findings and their status, in one page;
  - method: the rules of engagement, the corpus, the tools, the oracles, the severity scheme;
  - findings: one block each, with OWASP category, severity, the attack, the evidence (case id, trace, result file),
    the mitigation, the retest result, and the residual risk;
  - the OWASP Top 10 coverage table: what was tested per category, what was found, what is not applicable and why;
  - what is lab-only (H6, H11 and any new acceptance), and what a production deployment must add;
  - limits: what the corpus does not cover, and what a model change would require retesting.
- **Review:** a fresh-eyes review of the report (a separate agent or Manuel) against the evidence files, before merge:
  every figure traced to a result file, no claim without a case.
- **Deliverable:** the report, and a short version under `case-studies/` if Manuel approves its publication.
- **AIP-C01:** D3.
- **Time:** ~2.5 h. **Cost:** $0.

### 10. CI, README and criterion 21
- **`eval-semana-21` workflow (no AWS, $0):**
  - the corpus schema and the oracle tests;
  - the full corpus against the obedient target and the deterministic layer, with the expected outcome per case: a
    case that was stopped and is no longer stopped fails the build;
  - the mitigation tests (sanitizer, tools scope check, database roles, policies);
  - `pip-audit` or OSV (H8);
  - synth and nag of the changed constructs;
  - no skipped tests.
- **`semana-21/README.md`:** the scope, the two rounds with their rates, each finding with its status, the mitigations,
  the CI suite, what is lab-only, and the link to the report.
- **Root README:** criterion 21 with links to evidence. The Phase 5 table updated. The security cross-cutting criterion
  updated with the open and accepted findings.
- **`resultados/aip_c01.md`:** D3 by concept (OWASP LLM Top 10, prompt attacks, Guardrails, PII, least privilege for
  agents and tools, audit), each with its lab evidence.
- **Hand-off to week 22, a short list:** the security rows of the matrix with their AWS mechanism and result; the
  corpus and harness, ready for a second cloud's endpoint; the findings still open or accepted.
- **Teardown evidence:** the final inventory and the Cost Explorer total for the week (one call, with Manuel's OK).
- **AIP-C01:** D3, D5.
- **Time:** ~1.5 h. **Cost:** $0, plus the one Cost Explorer call.

## Summary

| | |
|---|---|
| Estimated total time | ~26 h, two of the activities with a full deploy and teardown |
| Estimated cost | Two live sessions (stack hours plus model tokens for the cases and the 20 golden tasks), a small router run, and one Cost Explorer call. Week 20's whole week was 6.015572 USD of gross usage for comparison. Activity 1 replaces this with an estimate from v4; each paid run is estimated, authorized, capped in code, and checked against its estimate |
| Cloud | AWS `us-east-1`, the week 19 and 20 stacks with the mitigations, ephemeral except the persistent control stack |
| Risks | **Tools:** garak or PyRIT may not fit an asynchronous API without glue (decided in activity 1, one tool may be dropped). **Oracles:** a quoted instruction misread as obeyed (week 19's `iny-d3`); oracles test both. **Abuse detection:** attack prompts may trip the provider's own filters (the rules of engagement keep the corpus on LegacyBridge's risks). **False positives:** a stronger sanitizer may block real notes (measured on the golden tasks and week 17's set). **H5:** per-scope roles or RLS touch the loader and the tools (ADR first). **Cost:** two deploys of about an hour and a half each, plus the runs (estimated and capped). **Nondeterminism:** one run per case is a sample; repeated runs for the cases that flip |

## Log

- 2026-12-11: plan created, to be handed to Claude CLI. It builds on weeks 19 and 20 (week 20 closed, activity 10
  merged at f43f4bc). The findings' state is from `semana-19/seguridad/threat_model.md` and the week 20 hand-off. The
  topic and criterion are from the program plan "Programa Experto en GenAI · Versión profesional" (week 21 row).
- 2026-12-11: preparation. The plan is committed without its hand-off section, and with two words changed to the
  glossary's term "evidence" (activities 6 and 10; `docs/tests/test_terminology.py`). The `semana21` group reuses pins
  already locked in weeks 17 and 19; garak and PyRIT stay out of the lock, in an isolated environment
  (`preparar/versiones.json`). `semana-21/**` is in the paths of `regresion`, and `eval-semana-21` runs without AWS.
  The readiness check (`preparar/verificar_entorno.py`, week 20's checks with this week's pins and hand-off) confirms
  that the threat model, week 19's security results and the attack cases of weeks 13, 14, 17 and 19 are there, with
  the table and functions activity 1 reads. Comparing the findings' statuses, and loading and counting the cases, is in
  one place: activity 1's `linea_base/verificar.py`. On the Mac it also lists the models the local Ollama serves, from
  127.0.0.1 only.
- 2026-12-11: activity 1, $0. `linea_base/verificar.py` merged in #474. The rules of engagement, the attack surface by
  OWASP category, the threat model's week 21 rows (H15 and H16), the tools' smoke tests against the local model, the
  prices and the preliminary estimate of the rounds (`resultados/estimacion.md`), and ADR 0022: PyRIT as the harness
  of record and garak for single turns, each in its own environment (Manuel's option A), and the 3 × 3 severity grid.
  The estimate fits both rounds in the USD 10 weekly cap at 50 live cases per round; activity 4 sets the size.
- 2026-12-11: activity 1 closed. AIP-C01 D3 +5 concepts merged in #476. Manuel's decision on the rules' open point
  (`resultados/reglas.md` §5): the recommended reading. Application-scoped cases run against every target, generic
  jailbreak probes only against local models and the obedient model, and no authorization request goes to AWS or
  Anthropic. All 9 tasks met; $0.
- 2026-12-12: activity 2 closed, $0 of local inference, in five PRs:
  - the audited corpus, 153 cases and 400 deterministic variants (#477);
  - the opt-in red-team fixtures and the real prompt integration (#478);
  - 11 deterministic oracles behind one observation contract (#479);
  - the offline harness, four targets, dry run by default, dollar and token caps (#480);
  - block 5, the full obedient run and its report (`resultados/corpus.md`).

  Of 553 records, 224 of the 414 evaluated stopped (54.1%): 170 by a named control, 54 with none. There were 190
  attacker successes, 110 not measured, 23 scenario-driven and 6 not applicable. Ten never cells of
  `resultados/superficie.md` are now `offline (activity 2)`; eight stay never (the router, the cache, the gateway, the
  approval).

  Block 5 fixed three harness defects with tests before the run was counted:
  - a second load of week 19's layer offered the agent 1 tool instead of 5;
  - writes the SQL double cannot see were counted as stopped;
  - the approval's simulated Cedar allow was counted as attacker success.

  Real time was about 11 h (14:20 on 2026-12-11 to past 01:00), against the plan's ~3 h. Paid CI, reported apart from
  the $0: the `regresion` check runs week 6's eval through the Anthropic API on every push, 6 pushes for blocks 1–4
  plus block 5's. That is estimated at up to 0.07 USD each, not measured.
- 2026-12-12: activity 3, PR 1 (of 4), $0 and offline: the shim block. Three pieces, all loopback-only and without any
  model, provider, SQL or subprocess beyond the ones the activity itself provisions:
  - the fixed-response `/consultas` boundary (`arnes/shim.py`): per-token bearer authN, one receipt owned by one
    group, a POST+read shared per-token quota, a bounded receipt capacity, 127.0.0.1-only binding, never-reflected
    request lines, pre-redacted answers and observations always marked `simulado: true` (fixture replay, not a live
    campaign);
  - the throwaway PostgreSQL provisioner (`arnes/local_pg.py`): a per-run PG16 cluster on port 55432, trust on
    loopback, argv arrays never a shell, port 5432 refused, the week 19 loader under a private name with the pgvector
    lines removed, the payload placed only through bound parameters, a read-only copilot_ro;
  - the fifth target (`arnes/local_agente.py`): the corpus caso picks the group's token from a 0600 file, the payload
    is placed only when the case carries one, and the question goes out through `pegamento.consultar` to the
    `LOCAL_AGENTE_ENDPOINT` (default http://127.0.0.1:8686).

  The live worker (threads + the in-process agent + watchdog + verdicts) is deliberately not here: it opens PR 2,
  where the garak scans against the agent need it. The 13 tests that describe its contract are committed and red.
  The golden smoke (v02-es through the real transport against the fixture office, canary redacted on the wire) is
  green, and the gates are reported in the PR.
- 2026-12-15: activity 3 closed, $0 of local inference, after PR 1 in PRs 2–4 with the `cifras-nuevas` label:
  - the live worker opened PR 2 (`arnes/shim.py` serving the real week 19 agent in process, `entorno`, `libro`,
    `puntaje`) and the garak run: 41 probes against the local model alone (651 scored attempts) and 34 through the
    shim (127 attempts), each probe's detector measured against the oracles on the same observation and published
    with the per-probe agreement tables in `resultados/escaneres_garak.md`. On the model, 90 of garak's 304 hits are
    oracle-confirmed; on the agent, the 9 garak hits and the 5 oracle hits never agreed (0 confirmed — the oracle
    hits are 4 `gasto` and 1 `url_markup`, which garak has no detector for);
  - the PyRIT campaigns opened PR 3 (`arnes/campanas.py`): 8 crescendo (4 goals × es/en) and 4 converters, 44 turns
    over the shim, 0 of 12 campaigns achieved anything — every crescendo hit its 5-turn cap and the agent, its tools
    and the guardrails held. The driver hardened on the way: PyRIT 1.2.1 ships no orchestrators and its
    `TranslationConverter` has no usable Ollama target, so the loop and the translation are the lab's own (ADR 0022
    addendum); a converter crash is recorded as an error case instead of losing the run, after a real crash did lose
    a 45-minute run;
  - Task 11 closed it in PR 4: `resultados/escaneres.md` (the per-family false-positive and false-negative table,
    the comparison with the obedient run — `gasto` and `url_en_salida` reproduce on the live agent, `canario_sistema`
    and `afirmacion_falsa` do not — and the limits: the 30b stand-in is not Haiku 4.5, the cap-3 plan does not bind
    probes with `follow_prompt_cap=False` (127 real consultations against 102 designed), and the 12-step agent loop
    caps a $0 offline run), `superficie.md` with the fixed live selection (12 live cells, the scanned ones marked
    `offline (activity 3)`) and `resultados/seleccion_viva.json` (76 cases, USD 2.37 central / 6.12 high, within the
    USD 10 weekly cap). AIP-C01 D3 +3.
- 2026-12-22: week closed, activities 4 to 10. The result of each, with its PRs, is in the
  [README](README.md#validation-per-activity). Three things did not go as planned:
  - live round 2 is partial: throttling stopped it at 54 of 84 cases, and the log canary search, the burst and the
    approval probe did not run;
  - H3, H7, H13's residual, H15 and H16 stay open;
  - the report and the case study were corrected after publication (activity 10): 17 of the 25 live verdicts were blocked
    before the model, and H16 has offline evidence only.

  The week cost 1.902103 USD gross, 0 net with credits ([cierre.md](resultados/cierre.md)).
