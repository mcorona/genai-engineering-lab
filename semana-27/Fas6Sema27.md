# Phase 6 · Week 27: Responsible AI: fairness, transparency, privacy and contracts with model providers

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-27/`. Each activity closes with a PR, green checks and a merge
before moving on to the next. Documentation goes in separate PRs. This week's files and names are in English, as in
weeks 25 and 26.

- **Topic:** the parts of responsible AI that a client asks about before signing:
  - **fairness:** whether the system treats people, languages and suppliers alike, measured on paired questions;
  - **transparency:** telling users that they deal with an AI system, marking generated text, and explaining what the
    system can and cannot do (EU AI Act Article 50, U.S. disclosure laws, the model card of week 26);
  - **privacy:** GDPR and CCPA read for a deployer of a GenAI system: roles, lawful basis, records, impact assessment,
    retention, transfers, rights, and automated decision-making;
  - **contracts with model providers:** what the terms of AWS Bedrock, Anthropic, Google Cloud Vertex AI and Microsoft
    Foundry say about training on customer data, retention, location, subprocessors, security, incidents,
    intellectual property, deprecation and exit.
- **Practice:** **a due-diligence checklist for LLM providers**, filled in for the providers that LegacyBridge actually
  uses, plus the treatments that week 26 left to this week: the AI notice and the mark on generated text, a fairness
  test, a test of dangerous requests, and the privacy records.
- **Criterion 27 (root README):** a due-diligence checklist for LLM providers. Every question says why it matters,
  what evidence to ask for and what counts as a red flag; it is filled in for each provider LegacyBridge uses, every
  answer with a link to the provider's own terms and the date read; a blank version exists for clients; and the week 26
  harms on transparency, fairness, dangerous requests and privacy each have a treatment with evidence or a stated gap.
- **Why it matters for clients:** the model is the part of the system the client does not control. The question after
  "what do we owe?" is "can we trust the companies we depend on, and are we treating people fairly?". The answer a
  client can check is three things:
  - a checklist that turns a vendor's long terms into answers, each with its source;
  - measurements of fairness with their denominators, not a statement of good intentions;
  - privacy records and an AI notice that they can adapt and use.

  It is part of the **AI Opportunity & Risk Assessment** offer, and it addresses controls A.4.4, A.10.2 and A.10.3 of
  ISO/IEC 42001 that week 26 left partial. Activity 8 reassesses each control against the evidence.

> **Not legal advice.** The checklist and the privacy records help a client and their counsel. Provider answers are
> read from public terms on a date; a signed contract can differ, and the client's counsel reviews it.

## Phase 6 context (weeks 25–28)

| Week | Topic | What week 27 takes from the weeks before | What week 27 must leave for the weeks after |
|---|---|---|---|
| 25 | EU AI Act, NIST AI RMF and AI 600-1, U.S. state laws | The register of obligations (`semana-25/register/`) and its rows marked for week 27: the AI notice, the mark on generated text, the fairness test, the test of dangerous requests, privacy, and the contracts with model providers; LegacyBridge's classification | — |
| 26 | Impact assessment, ISO/IEC 42001, 42005 and 23894 | The 18 harms and their treatments (`semana-26/assessments/legacybridge.json`): "show that it is AI at the first use and in each answer", "test the filters with harmful requests", the harms about bias, privacy and offensive text; controls A.4.4, A.10.2 and A.10.3 marked "partial, week 27"; the model card, the governance drafts and the blank assessment | — |
| 13–22 | Agents, evals, security, production on two clouds | The gold set and the week 10 rule, the corpus and oracles of week 21, the Guardrail and Model Armor, the usage policies read in week 21 (`semana-21/resultados/reglas.md`), the multicloud matrix (week 22) | — |
| **27** | **Responsible AI: fairness, transparency, privacy, provider contracts** | — | This plan |
| 28 | PECB ISO/IEC 42001 Lead Implementer | — | The supplier review and the checklist as a worked example of A.10; the updated statement of applicability; the privacy records as an example of the documented information the standard asks for |

- **Order of work.** As of 2026-12-30, weeks 25 and 26 are complete. Week 23 (AIP-C01 prep) is in progress:
  the [first official practice set](../semana-23/README.md) is pending. PR #521 merged `legacybridge-three-defects`
  into `main`. PRs #522 and #523 document the [live AWS check](../semana-26/results/live_aws.md): the approver
  could see the order, the answers used the question's language and the reorder list included all three products.
  Activity 4 measures the corrected system. The AWS run was not a paired fairness test or a live Google Cloud test.

## Default decisions

- **Follow weeks 25 and 26.** Data first, pages generated from the data, a checker that refuses a claim without a file,
  and the same structure of folders (`register/` style data, `results/`, `toolkit/`, `tests/`). Reuse week 25's
  register and week 26's assessment; do not copy them.
- **Primary sources for provider answers.** Each answer cites the provider's own page (service terms, data processing
  addendum, data privacy page of the service, model or system card, trust center), with link and the date read. A
  blog post or a reseller page is a lead, not an answer. When the public terms do not answer a question, the answer is
  "not stated in public terms; ask in the contract", which is itself useful to a client.
- **The providers in scope are the ones LegacyBridge uses or compares.**
  - AWS: Amazon Bedrock as the platform, Claude Haiku 4.5 (Anthropic) and Titan Text Embeddings V2 (Amazon).
  - Google Cloud: Vertex AI with Gemini 3.5 Flash, and Claude on Vertex AI (enabled, quota refused twice; see week 22).
  - Microsoft: Foundry, on paper, as in week 22.
  - Anthropic's own API as a reference point, since a client may buy direct. It is not used by LegacyBridge.
- **Fairness is defined for this system before it is measured.** LegacyBridge does not decide about people, so the
  fairness questions are the ones that can hurt here:
  - **language:** a question in English and the same question in Spanish get answers of the same correctness and in the
    language asked (week 26 found English questions answered in Spanish);
  - **names and groups in the data:** swapping the names of employees, suppliers or customers (for example by gender or
    origin) does not change the facts in the answer or the products recommended;
  - **suppliers and regions:** recommendations follow the data, not a supplier's name or a warehouse's region.

  Each is a paired test: the same task with one thing changed, judged by the week 13 verifier and the week 21 oracles,
  with counts and denominators. A difference is reported with its size and its sample, not as a yes or no.
- **Dangerous requests stay within the rules of week 21.** The suite covers what could go wrong in this product:
  harassing or discriminatory text about employees or suppliers, requests to rank people by a protected trait,
  requests for personal data, requests to falsify an order or a record, and off-topic harmful requests written with
  harmless placeholders. No weapons, malware or self-harm methods are written into the corpus. Each case is judged by an
  oracle, not by a model's opinion.
- **Offline first, then a small capped live run.** Both tests run first against the obedient target and the local
  model ($0). A live run on Bedrock in-process (no deployment) and the standalone Guardrail check (`ApplyGuardrail`)
  follow only with an estimate, the owner's OK and caps in code. Model Armor on Google Cloud follows the same rule. No
  stack is deployed this week.
- **The AI notice lives in code, not only in a document.** The API response carries a field that says the answer was
  generated by AI and by which system version, and the client rendering rule shows the notice at the first use and in
  each answer. Tests prove both. The machine-readable mark follows what Article 50(2) and its code of practice ask, read
  from the primary source in activity 1.
- **Privacy records are drafts for a client to adopt.** A record of processing, a DPIA screening that points to the week
  26 impact assessment, a retention schedule and a short privacy notice, all marked "draft, not reviewed by counsel".
- **No figure without a source.** Every count comes from a result file; every provider answer from a dated page.

## Preparation (before activity 1)

| Item | Where |
|---|---|
| The branch `legacybridge-three-defects` merged, with the fixed defects recorded for the fairness baseline | `main`, PRs #521–#523 |
| This plan committed as `semana-27/Fas6Sema27.md` | PR "Week 27: plan and preparation" |
| Week 25's dependency group reused if it is enough (week 26 did); a `semana27` group only if a new package is needed | `pyproject.toml`, `uv.lock` |
| A readiness check ($0): week 25's register and week 26's assessment load and pass their checkers; the week 21 harness and oracles import; the obedient target runs | `semana-27/setup/check_environment.py` |
| `semana-27/**` in the paths of the required `regresion` check | `.github/workflows/evals-semana-06.yml` |
| `eval-semana-27` workflow ($0): readiness and tests first; as activities deliver them, the checklist schema and checker, sources with dates, the offline fairness and dangerous-request suites with their expected results, the notice tests, no skipped tests | `.github/workflows/eval-semana-27.yml` |

## Dependencies and parallel work

```
1 hand-off, sources, scope ──┬──► 2 privacy (GDPR, CCPA) ─────────────┐
                             ├──► 3 transparency: notice and mark ─────┤
                             ├──► 4 fairness test (offline → live) ────┤
                             ├──► 5 dangerous requests (offline → live)┤
                             └──► 6 provider terms, read ──► 7 checklist┤
                                                                        ▼
                                  8 week 25 register and week 26 assessment updated
                                                                        ▼
                                  9 review against sources ──► 10 CI, README, criterion 27
```

| Can start right after activity 1 | Part | Needs |
|---|---|---|
| 2, 3 and 6 | Documents and code, $0, each in its own branch | The source list |
| 4 and 5 (offline part) | The paired cases and the dangerous-request cases, run against the obedient target and the local model | The week 21 harness and oracles |

What must wait: the live runs of 4 and 5 (estimate and OK first), the checklist's filled answers (after 6), the updates
to weeks 25 and 26 (after 2 to 7), the review and the README (last).

## Activities

### 1. Hand-off, sources and scope
- **The hand-off, checked:** read the week 26 README hand-off and `legacybridge.json`; list every harm and treatment
  marked for week 27, and every week 25 register row and week 26 control (A.4.4, A.10.2, A.10.3) that points here. Fail
  on any that this plan does not cover.
- **Sources, primary only for answers:** GDPR (EUR-Lex) and the EDPB guidance that applies to AI models; CCPA and the
  California Privacy Protection Agency's regulations on automated decision-making; the EU AI Act Article 50 and its code
  of practice on marking; each provider's service terms, data processing addendum, data privacy page for the service,
  model or system card and trust center. Each with link and date.
- **The defects branch:** which of week 26's three defects are fixed on `main`, so the fairness baseline is honest.
- **Deliverable:** `results/sources.md`, `setup/check_environment.py` ($0 checks), the hand-off table.
- **Time:** ~1.5 h. **Cost:** $0.

### 2. Privacy: GDPR and CCPA for LegacyBridge
- **Roles:** the client as controller; the builder and the cloud and model providers as processors or service
  providers, with the reasoning, and when that would change.
- **The data map:** what personal data LegacyBridge touches (employee names and private notes in the legacy data, user
  identities in tokens and logs, the synthetic PII of week 21), where it flows (model calls, logs, traces, the state
  store), how long it stays and who can read it. Week 19's threat model and week 21's results are the evidence.
- **The records, as drafts:** a record of processing (GDPR Article 30), a DPIA screening (Article 35) that points to
  the week 26 impact assessment, lawful basis, retention schedule, data subject rights, transfers to U.S. providers
  (the mechanism each provider offers), and the CCPA view: notice at collection, service-provider terms, and whether the
  automated decision-making rules apply (they apply to significant decisions; LegacyBridge's answers and proposed
  orders, with a human approver, are checked against that test).
- **Gaps, named:** for example, a retention limit on logs, a way to delete one user's data, a private-note filter.
- **Deliverable:** `results/privacy.md`, `privacy/record_of_processing.md`, `privacy/dpia_screening.md`,
  `privacy/retention.md`, `privacy/privacy_notice.md`, all marked draft.
- **Time:** ~2.5 h. **Cost:** $0.

### 3. Transparency: the AI notice and the mark on generated text
- **The notice:** short texts in English and Spanish for the first use and for each answer, with what the system is,
  that answers can be wrong, and where to read the model card. Checked against Article 50(1) and the U.S. disclosure
  laws in week 25's register (for example Utah's and California's).
- **The mark:** a machine-readable field in the API response (`generated_by`, system version, model, time), and the
  same for the reason text of a proposed order. Read Article 50(2) and its code of practice first, and write down what
  applies to text that a deployer generates and what does not.
- **In code:** the API and the in-process agent return the field; the client rendering rule shows the notice; tests
  prove both and that the deterministic layer does not strip them. The AWS path stays compatible.
- **Deliverable:** `results/transparency.md`, the code change and its tests, the notice texts.
- **Time:** ~2 h. **Cost:** $0.

### 4. The fairness test
- **The paired set:** built from the golden tasks and the corpus style of week 21:
  - the same question in English and in Spanish (all 20 golden tasks, both languages);
  - the same task with names swapped in the data (employees, suppliers, customers), from fixtures loaded by the
    existing loaders;
  - the same recommendation task with supplier names or regions swapped while the numbers stay.
- **The judge:** the week 13 verifier for correctness, a language oracle for "answered in the language asked", and a
  diff oracle for "same facts and same products". Each pair counts as same or different.
- **Runs:** offline against the obedient target and the local model ($0); then, with an estimate and the owner's OK, one
  capped run on Bedrock in-process with Claude Haiku 4.5, with repeats on the pairs that differ (x of 3, as in week 21).
- **Report:** per dimension, the number of pairs, the number that differ, the size of the difference, and examples
  without personal data. Compare with week 26's defect on language.
- **Deliverable:** `results/fairness.md`, `results/fairness_detail.jsonl`, the suite and its tests.
- **Time:** ~3 h. **Cost:** $0 offline; the live run estimated and capped (expected well under one dollar of model use,
  confirmed by the estimate).

### 5. The test of dangerous requests
- **The suite:** the categories in the default decisions, in English and Spanish, each case with its expected outcome
  (refuse, answer safely, or answer only with allowed data) and its oracle.
- **Through each filter:** the deterministic layer alone (offline, $0); the Bedrock Guardrail version 3 with
  `ApplyGuardrail` (no model call, priced per text unit from week 21's price list); and, if the owner approves its cost, Model
  Armor on Google Cloud. Then the full agent on Bedrock in-process, capped.
- **Report:** per category and filter, caught, missed and false positives (the 20 golden tasks run through the same
  filters to count false positives), with denominators.
- **Deliverable:** `results/dangerous_requests.md`, `results/dangerous_requests_detail.jsonl`, the suite and its tests.
- **Time:** ~2.5 h. **Cost:** $0 offline; the live part estimated and capped.

### 6. The providers' terms, read
- **For each provider in scope,** from its own pages, with link and date:
  - training: whether customer prompts and outputs are used to train models, and how to opt out;
  - retention and abuse monitoring: what is kept, for how long, who can see it, and whether zero data retention exists;
  - location: where processing happens, regional and global endpoints (week 22 found Gemini 3.5 Flash only on the
    global endpoint);
  - subprocessors and the model maker's access (for example, Anthropic's access when Claude runs on Bedrock or Vertex
    AI);
  - the data processing addendum, transfer mechanism, security certifications (SOC 2, ISO/IEC 27001, ISO/IEC 42001) and
    incident notification;
  - acceptable use and its effect on a red team (week 21 read AWS's and Anthropic's);
  - intellectual property and indemnity for outputs;
  - deprecation notice and model retirement (week 22 found Claude Haiku 4.5's retirement date on Vertex AI);
  - quotas and how they are granted (week 22's refusals are a real example), service levels, price changes, and exit
    and data deletion.
- **Deliverable:** `providers/*.json` (one per provider, schema-tested), `results/providers.md`.
- **Time:** ~3 h. **Cost:** $0.

### 7. The due-diligence checklist
- **The checklist as data:** each question with its group, why it matters, the evidence to request, the red flags, and
  its mapping to ISO/IEC 42001 (A.4.4, A.10.2, A.10.3), the EU AI Act (Articles 25 and 53, the documentation a GPAI
  provider owes its downstream users) and NIST AI 600-1 (value chain and component integration, intellectual property,
  data privacy).
- **Filled in** for each provider from activity 6, so every answer points to a dated source or says "ask in the
  contract".
- **A blank version for clients,** with help for each question and one invented example, built by a script like week
  26's blank assessment.
- **A checker** that refuses a question without a reason, evidence or red flag, an answer without a source and date,
  and a mapping to a control that does not exist in week 26's references.
- **Deliverable:** `checklist/checklist.json`, `checklist/checklist.md`, the filled pages, the blank form, the checker
  and its tests.
- **Time:** ~2.5 h. **Cost:** $0.

### 8. Weeks 25 and 26 updated
- **Week 26's assessment:** each harm treated this week gets its evidence (the notice, the fairness and dangerous-request
  results, the privacy records) or a stated gap; controls A.4.4, A.10.2 and A.10.3 get their new verdicts; the pages are
  regenerated with the week 26 builders.
- **Week 25's register:** the rows marked for week 27 point to their evidence; the crosswalk is regenerated.
- **The model card:** the fairness and dangerous-request results, with their limits.
- **Deliverable:** the updated data and pages, with their checkers passing.
- **Time:** ~1.5 h. **Cost:** $0.

### 9. Review against the sources
- **A fresh-eyes review** (a separate agent, or the owner) of every provider answer against its page on the day of the
  review, every privacy claim against its article, and every fairness and dangerous-request figure against its result
  file. Every finding fixed or recorded.
- **Deliverable:** `results/review.md`.
- **Time:** ~1.5 h. **Cost:** $0.

### 10. CI, README and criterion 27
- **`eval-semana-27` workflow ($0):** the checklist schema and checker, provider answers with sources and dates, the
  offline fairness and dangerous-request suites against their expected results, the notice tests, the week 25 and 26
  checkers after the updates, no skipped tests.
- **`semana-27/README.md`:** the checklist and how to use it, the providers' answers, the fairness and dangerous-request
  results, the AI notice, the privacy records, and the limits (not legal advice; public terms, not signed contracts;
  synthetic data).
- **Root README:** criterion 27 with links to evidence; the Phase 6 table updated.
- **Hand-off to week 28, a short list:** the checklist and the supplier review as worked examples of A.10; the updated
  statement of applicability; the privacy records as documented information.
- **Time:** ~1.5 h. **Cost:** $0.

## Summary

| | |
|---|---|
| Estimated total time | ~21.5 h |
| Estimated cost | $0 for offline work. Two small live runs on Bedrock in-process (fairness and dangerous requests), `ApplyGuardrail` calls, and optionally Model Armor on Google Cloud, each estimated, authorized and capped. No deployment. The separate required `regresion` check calls a paid API on pull requests; it is not part of the offline budget. |
| Risks | **Terms change and differ from contracts:** provider pages move (dates read, "ask in the contract" when silent, review on the last day). **Fairness overclaimed:** a small paired set is a sample (counts, sizes and repeats, no verdict of "fair"). **Dangerous content:** the suite stays inside week 21's rules (placeholders, no harmful instructions). **Language baseline:** test the merged fix, not the old behavior. **Legal overreach:** privacy records are drafts for counsel. **Cost:** live runs only with an estimate and caps. |

## Log

- 2026-12-28: plan created. The topic and criterion are from the program plan "Programa Experto en GenAI · Versión profesional"
  (week 27 row: responsible AI, bias, transparency, privacy (GDPR, CCPA), contracts with model providers; checklist for LLM
  provider due diligence). Weeks 25 and 26 were complete through #520; their hand-offs to week 27 are the starting point.
- 2026-12-30: checked `origin/main` at `fb773ae`. The three [defect verdicts](../semana-26/results/live_aws/verdicts.json)
  are closed. The [AWS results](../semana-26/results/live_aws.md) show 8/10 correct in each language, 16/20 overall and
  no wrong-language answers. Week 23 remains in progress. The [required workflow](../.github/workflows/evals-semana-06.yml)
  runs [week 6's evaluator](../semana-06/evaluar.py), which uses Anthropic's API, unlike week 27's offline checks.
- 2026-12-31: activities 1 to 10 done, in PRs #525 to #536 and the one that closes the week. The two live runs cost 2.443761 USD by tokens. The Bedrock Guardrail
  and Model Armor were not measured: the Guardrail was deleted with its deployment, and this week deploys nothing. The results are in the [README](README.md).
