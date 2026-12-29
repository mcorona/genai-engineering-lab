# Phase 6 · Week 25: The regulatory map for AI systems (EU AI Act after the Digital Omnibus, NIST AI RMF and AI 600-1, U.S. state laws)

> Spanish names of earlier weeks (folders, files, JSON keys, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

Repo: `mcorona/genai-engineering-lab`. Folder: `semana-25/`. The ten activities ship in five pull requests (see
[Pull requests](#pull-requests)); each one is merged on green checks before the next one is merged.

- **Topic:** the rules that apply to a GenAI system built in the U.S. and used in Europe, read for a deployer, not for a
  lawyer:
  - **EU AI Act** (Regulation (EU) 2024/1689) as amended by the **Digital Omnibus on AI**: risk tiers, roles (provider,
    deployer, importer, distributor), prohibited practices, high-risk systems (Annex III and Annex I), transparency
    (Article 50), AI literacy (Article 4), general-purpose AI models, and the dates that now apply;
  - **NIST AI RMF 1.0** (Govern, Map, Measure, Manage) and **NIST AI 600-1**, the Generative AI Profile, with its risk
    list and suggested actions;
  - **U.S. state laws** that a deployer meets today: Colorado, California, Texas, Illinois, Utah, New York City and New
    York State, and the federal push to preempt them.
- **Practice:** **a one-page regulatory map for U.S. clients with operations in Europe**, backed by a register of
  obligations with sources, and applied to LegacyBridge as the first worked case: what it is under each regime, what it
  must do, by when, and which lab evidence already covers it.
- **Criterion 25 (root README):** a one-page regulatory map for U.S. clients with operations in Europe. Every
  obligation on the map comes from the register; every register entry carries its legal source, a link, the date it was
  read and its effective date; LegacyBridge is classified under each regime with its reasoning; and CI fails on an entry
  without a source or past its review date.
- **Why it matters for clients:** after "can we run it in our cloud?", the next question is "are we allowed to, and what
  do we owe?". The answer a client can check is three things:
  - a single page that says which rules reach them, by role and by market, with dates;
  - a classification of their system with the reasoning written down, not a guess;
  - a crosswalk from each obligation to evidence they already have (evals, red teaming, logs, guardrails), and to the
    gaps.

  It is the regulatory part of the **AI Opportunity & Risk Assessment** offer, and the base for week 26 (ISO/IEC 42001,
  impact assessment) and week 28 (ISO/IEC 42001 Lead Implementer).

> **Not legal advice.** The map orients a client and their counsel. Every page carries that line, and the
> classification of a client's system is always marked "for review by the client's counsel".

## Phase 6 context (weeks 25–28)

| Week | Topic | What week 25 takes from the weeks before | What week 25 must leave for the weeks after |
|---|---|---|---|
| 13–22 | Agents, evals, security, production on two clouds | The evidence the crosswalk points to: the gold set and the week 10 rule, the guardrails and the deterministic layer (week 17), the red teaming report and its OWASP mapping (week 21), the traces with no content (ADR 0019), the human approval of purchase orders (week 19), the multicloud matrix and data-residency notes (week 22) | — |
| **25** | **EU AI Act, NIST AI RMF and AI 600-1, U.S. state laws** | — | This plan |
| 26 | ISO/IEC 42001, ISO/IEC 23894, model cards, impact assessments | — | The register of obligations, so the impact assessment and the 42001 controls cite the same entries; LegacyBridge's classification and its open obligations |
| 27 | Responsible AI: bias, transparency, privacy (GDPR, CCPA), contracts with model providers | — | The privacy and provider-contract rows of the register, marked "deepened in week 27"; the GPAI-provider obligations that fall on Anthropic, Google and others, which the due-diligence checklist must ask about |
| 28 | PECB ISO/IEC 42001 Lead Implementer | — | The NIST and EU AI Act crosswalk as study material for the clauses on context, risk and impact |

- **Phase 6 exit:** the governance offer is sellable, and the ISO/IEC 42001 Lead Implementer certificate is passed (by
  May 2027 at the latest, per the program plan).
- **Order of work.** Week 22 is closed (#497 to #508), so the crosswalk can cite its final results. Weeks 23 and 24 prepare
  the AIP-C01 exam. Week 25 needs nothing from them and can run in parallel.

## What is already known (the starting point)

Activity 1 re-reads every row from its primary source. The rows below were read on 2026-12-26 and updated on 2026-12-28 from
secondary sources, except where noted. They are leads, not facts for the map.

| Item | Lead | Primary source to read |
|---|---|---|
| Digital Omnibus on AI | [Regulation (EU) 2026/1744](https://www.nicfab.eu/en/posts/digital-omnibus-ai-official-journal/), dated 8 July 2026 and published on 24 July 2026. High-risk obligations move to 2 December 2027 for Annex III systems and 2 August 2028 for Annex I. The grace period of Article 50(2) for systems already on the market ended on 2 December 2026, so that duty is current | The amending regulation in the Official Journal (EUR-Lex), and the consolidated AI Act |
| AI Act obligations already in force | Prohibited practices and AI literacy (Article 4) since 2 February 2025; GPAI model obligations since 2 August 2025. Whether the Omnibus changed Article 4 is not confirmed | EUR-Lex, the AI Office's guidelines and the GPAI Code of Practice |
| NIST | AI RMF 1.0 (NIST AI 100-1) and the Generative AI Profile (NIST AI 600-1); check for newer versions | nist.gov, the AI Resource Center |
| Colorado | [SB 26-189](https://www.eckertseamans.com/legal-updates/colorado-repeals-and-replaces-its-landmark-ai-statute-what-businesses-need-to-know), signed on 14 May 2026, repeals and replaces SB 24-205. It applies to consequential decisions from 1 January 2027. One tracker reports rules adopted in November 2026 | The [bill page](https://leg.colorado.gov/bills/sb26-189) and the Attorney General's rulemaking page |
| California | SB 53 and AB 2013 in force since 1 January 2026. SB 942 did not start then: [AB 853](https://calmatters.digitaldemocracy.org/bills/ca_202520260ab853) moved it to 2 August 2026, and one tracker reports a further amendment to its user threshold. CCPA automated decision-making rules from 1 January 2027 | leginfo.legislature.ca.gov, the California Privacy Protection Agency |
| Texas | TRAIGA (HB 149) in force since 1 January 2026 | capitol.texas.gov |
| New York State | The RAISE Act applies from [1 January 2027](https://bylok.ink/tracker/us), after a chapter amendment signed on 27 March 2026 | nysenate.gov |
| Federal | The executive order of 11 December 2025 (EO 14365) directs a challenge to state AI laws; it does not by itself preempt them. The Justice Department joined one case, against Colorado's earlier law. No federal preemption statute was found as of early December 2026 | whitehouse.gov, the Federal Register, justice.gov, the court docket |
| Others to check | Illinois HB 3773 (employment), Utah's disclosure law, NYC Local Law 144 | Each state's or city's official site |

## Default decisions

- **Primary sources only for the map.** Law-firm alerts and trackers find the leads; the register cites the statute, the
  regulation, the official guidance or the agency page. An entry whose only source is secondary is marked so and does
  not reach the one-page map.
- **The register is data, the map is a view.** Three files checked by one schema (`register/eu.json`, `nist.json` and
  `us.json`), with one entry per obligation:
  - regime, article or section;
  - who it binds (provider, deployer, developer, GPAI provider) and the trigger (market, use, size);
  - the obligation in one plain sentence;
  - the effective date and status (in force, scheduled, proposed or voluntary), whether it is challenged, and
    whether the primary source confirms it;
  - the source link, the date read and the next review date.

  How one system stands before each entry (verdict, evidence, gap) is a separate file, `systems/legacybridge.json`, so a client's system can
  be assessed later without touching the register.

  The one-page map, the LegacyBridge classification and the crosswalks are generated from it or checked against it, so
  a date changed in one place cannot drift elsewhere.
- **Read by role.** LegacyBridge is built on models from other providers. Under the AI Act its operator is a
  **deployer**, and may be a **provider** of an AI system if it is placed on the market under its own name; Anthropic,
  Google and Microsoft are **GPAI model providers**. Each regime's obligations are sorted by those roles, because a
  U.S. client asks "what do *we* owe?", not "what does the law say?".
- **Classification is reasoned, step by step.** LegacyBridge goes through each regime's test in writing: is it
  prohibited? is it in an Annex III area? does Article 6(3)'s derogation apply? which Article 50 duties apply? Under
  Colorado: is it a "consequential decision"? The same steps become a reusable questionnaire for clients.
- **The crosswalk points at evidence that exists.** Each NIST AI 600-1 risk and each AI Act obligation that applies is
  mapped to a file in the repository (an eval, a report, an ADR, a test) or marked as a gap. Nothing is claimed without
  a link.
- **One page means one page.** The client map fits on one printed page (Letter): a matrix of regime × role with dates,
  three "what to do now" lines, and the not-legal-advice line. The detail lives in the register.
- **Freshness is tested without blocking other work.** Every entry has a next-review date. The check fails on a pull request
  that touches `semana-25/`, and in a weekly scheduled run. It does not run on pull requests of other weeks, which an expired
  legal date must not block. Links to lab evidence are different: a pull request of any week that renames a cited file fails.
- **No cloud and no paid model run.** Week 25 deploys nothing. The one cost is the repository's required `regresion` check, which
  calls a model: [up to 0.07 USD per push](../semana-21/resultados/cierre.md), estimated. Five pull requests with one push each
  are about 0.35 USD at most.
- **English only.** Files, code, commits and pull requests are in US English. Quoted legal text keeps its official wording.
- **Unconfirmed means unpublished.** A date or duty that its primary source does not confirm is marked `unverified` in the
  register and does not reach the map.

## Pull requests

| PR | Activities | Contents |
|---|---|---|
| 1 | Preparation and 1 | This plan, the environment, CI, the source list, and the register's schema with its tests |
| 2 | 2, 3 and 4 | The EU, NIST and U.S. entries, researched in parallel, one file per regime |
| 3 | 5 and 6 | LegacyBridge's classification, and the crosswalk to lab evidence and gaps |
| 4 | 7 and 8 | The one-page map, and the client questionnaire with its filter script |
| 5 | 9 and 10 | The independent review, the READMEs, criterion 25 and the hand-off to week 26 |

## Preparation (before activity 1)

| Item | Where |
|---|---|
| This plan | `semana-25/Fas6Sema25.md` |
| A `semana25` dependency group, locked (`jsonschema` and `pytest`; a PDF or HTML renderer only if activity 7 needs one) | `pyproject.toml`, `uv.lock`, `semana-25/setup/versions.json`, `semana-25/requirements.txt` |
| A readiness check ($0): the pinned packages are installed; no cloud credentials needed | `semana-25/setup/check_environment.py` |
| `semana-25/**` in the paths of the required `regresion` check | `.github/workflows/evals-semana-06.yml` |
| `eval-semana-25` workflow (no model): register schema, source and review-date checks, links from the crosswalk to existing files, the one-page check, no skipped tests; and a separate freshness workflow, weekly and on this week's pull requests | `.github/workflows/eval-semana-25.yml`, `freshness-semana-25.yml` |

## Dependencies and parallel work

```
1 sources, scope, register schema ──► 2 EU AI Act after the Omnibus ──┐
                                 ├──► 3 NIST AI RMF and AI 600-1 ─────┤
                                 └──► 4 U.S. state laws and federal ───┤
                                                                       ▼
                                            5 LegacyBridge classified under each regime
                                                                       ▼
                                            6 crosswalk: obligations and risks → lab evidence
                                                                       ▼
                                            7 the one-page map ──► 8 the client questionnaire
                                                                       ▼
                                            9 review against sources ──► 10 CI, README, criterion 25
```

| Can start right after activity 1 | Part | Needs |
|---|---|---|
| 2, 3 and 4 | Each regime fills its own file under `register/` | The schema |
| 6 (part) | The list of lab evidence files, by week and type | The repository |

What must wait: the classification (after 2 to 4), the map (after 5 and 6), the review (after the map) and the README
(last).

## Activities

### 1. Sources, scope and the register's schema
- **Scope, written:** the client profile (a U.S. company that builds or buys GenAI systems and has users, employees or
  customers in the EU), the roles covered, and what is out (sector rules such as medical devices or financial services,
  except a pointer; national laws of EU member states beyond the AI Act's implementation; non-AI privacy law, which week
  27 deepens).
- **The source list:** each regime's primary sources, with link and the date read; the secondary sources used as leads,
  marked as such. The starting-point table above, re-checked row by row.
- **The schema:** the entry fields above, as JSON Schema, with tests: required fields, allowed roles and statuses, ISO
  dates, an `https` source, a review date no later than 180 days after the read date (90 days for anything scheduled or
  challenged).
- **Deliverable:** `results/sources.md`, `register/schema.json`, `register/check_register.py` ($0 checks), the tests.

### 2. EU AI Act after the Digital Omnibus
- **The amended timeline:** every application date that applies today, from the consolidated text and the amending
  regulation: prohibitions, AI literacy, GPAI, Article 50 transparency and marking, high-risk (Annex III and Annex I),
  penalties, and the transitional rules for systems already on the market.
- **The obligations by role:** deployer (Article 26, Article 50(3) and (4), Article 4), provider of an AI system (Article
  16 and Article 50(1) and (2) where relevant), GPAI model provider (Articles 53 and 55, for the due-diligence questions
  of week 27), importer and distributor in one line each. Extraterritorial reach (Article 2) in plain words: when a U.S.
  company is caught.
- **What the Omnibus changed,** in one table: before, after, and why a client cares.
- **Deliverable:** the EU rows of the register, `results/eu_ai_act.md`.

### 3. NIST AI RMF and NIST AI 600-1
- **The RMF in one page:** the four functions and their categories, and how a small team uses them without a compliance
  department.
- **AI 600-1:** its GenAI risks (for example confabulation, information security, data privacy, harmful bias, value
  chain and component integration), each with the suggested actions that fit a deployer.
- **Why a U.S. client cares** even though it is voluntary: it is referenced by state law (for example as a safe harbor or
  affirmative defense in some statutes; activity 4 confirms which), by federal procurement and by customers'
  questionnaires.
- **Deliverable:** the NIST rows of the register, `results/nist.md`.

### 4. U.S. state laws and the federal preemption push
- **The laws a deployer meets,** each from its official text: Colorado (SB 26-189, which
  replaced SB 24-205, and its rules), California (SB 53, AB 2013, SB 942, the CCPA automated decision-making rules), Texas (TRAIGA), Illinois
  (HB 3773, employment), Utah (disclosure), NYC Local Law 144 (hiring tools) and New York's RAISE Act. For each: who it
  binds, the trigger, the duties, the effective date, the enforcer and the penalty, and whether NIST or ISO/IEC 42001
  conformance gives a defense.
- **Federal:** the executive order of 11 December 2025, what it does and does not do, and the status of any litigation
  or federal bill, with dates. The register marks a challenged law "in force, challenged" until a court or Congress
  says otherwise.
- **Deliverable:** the U.S. rows of the register, `results/us_laws.md`.

### 5. LegacyBridge, classified under each regime
- **EU AI Act:** the system's role and the steps of the test, in writing: not prohibited (why); Annex III areas checked
  one by one (it answers inventory questions and proposes purchase orders that a human approves; it does not decide on
  people); Article 50 duties that apply (telling users they talk to an AI system); Article 4 for the operator's staff;
  what changes if a client uses it for something in Annex III (for example, decisions about workers).
- **NIST AI 600-1:** which risks apply to LegacyBridge and at what level, using the threat model's findings.
- **U.S. states:** whether any "consequential decision" or covered use is in scope (Colorado, Illinois, NYC), and the
  disclosure duties that apply (Utah, California, Texas).
- **The result:** one table, regime × verdict × reason × obligations × date, marked "for review by the client's
  counsel".
- **Deliverable:** `results/legacybridge_classification.md`, generated from the register and checked by a test.

### 6. The crosswalk: obligations and risks → lab evidence
- **Two tables:**
  - each AI Act obligation that applies to LegacyBridge → the evidence file that covers it, or "gap";
  - each NIST AI 600-1 risk that applies → the eval, test, report or ADR that measures or mitigates it, or "gap".
- **Examples of evidence to cite:** the gold set and the week 10 rule (validity, confabulation), the week 17 guardrails
  and the deterministic layer (information security, harmful content), the week 21 red teaming report and its OWASP
  map (security), the traces with content capture off (privacy, ADR 0019), the human approval on purchase orders
  (human oversight), the week 22 data-residency note (cross-border processing), the cost and budget controls
  (resource use).
- **Gaps, named:** what a client would still need (for example, a user-facing AI disclosure in the UI, an incident
  reporting procedure, a written AI literacy plan, logs retention aligned with Article 26). Each gap goes to week 26 or
  27 if it belongs there.
- **Deliverable:** `results/evidence_crosswalk.md`, with a test that every linked file exists in the repository.

### 7. The one-page regulatory map
- **Content:** regime × role (deployer, provider, GPAI provider) with the duties and dates that matter; a timeline strip
  of the dates from today to August 2028; three "what to do now" lines; the not-legal-advice line; the date it was
  verified and a link to the register.
- **Format:** a Markdown source in the repository, rendered as one printed page (Letter). A test renders it and fails on
  more than one page, if a renderer is in the `semana25` group; otherwise, a length check stated in the README.
- **For the portfolio:** a short case study under `case-studies/`, only with Manuel's approval.
- **Deliverable:** `map/regulatory_map.md` and its rendered page.

### 8. The client questionnaire
- **A short decision questionnaire** that a client answers in 20 minutes: markets, users, roles, uses (with the Annex III
  areas and the U.S. "consequential decisions" spelled out), models and providers, data. Each answer points to register
  entries, so the map can be filtered for that client.
- **Tested on two invented profiles** (clearly fictional) plus LegacyBridge: a U.S. SaaS company with EU customers and an
  HR screening feature, and a U.S. manufacturer with an internal inventory copilot.
- **Deliverable:** `questionnaire/questionnaire.md` and a small script that filters the register by answers, with tests.
  This is a piece of the AI Opportunity & Risk Assessment toolkit.

### 9. Review against the sources
- **A fresh-eyes review** (a separate agent, or Manuel) of every map line and every classification step against its
  primary source: dates, article numbers, who is bound. Every finding is fixed or recorded.
- **Dates verified twice:** the Omnibus dates, Colorado's effective date and the California rules are re-read on the day
  of the review, since they are the most likely to have moved.
- **Deliverable:** `results/review.md` (what was checked, what changed), the register updated.

### 10. CI, README and criterion 25
- **`eval-semana-25` and `freshness-semana-25` workflows ($0):** register schema, every entry with an `https` source and
  dates, none past its review date, every crosswalk link pointing to an existing file, the classification consistent with the register, the
  questionnaire tests, the one-page check, no skipped tests.
- **`semana-25/README.md`:** scope, the map, the register and how to keep it fresh, LegacyBridge's classification, the
  crosswalk and its gaps, the questionnaire, the limits (not legal advice; sector and member-state law out of scope).
- **Root README:** criterion 25 with links to evidence; the Phase 6 table opened.
- **Hand-off to week 26, a short list:** the register and its schema, LegacyBridge's open obligations and gaps, the
  NIST and AI Act crosswalk ready to be mapped to ISO/IEC 42001 Annex A controls.

## Summary

| | |
|---|---|
| Estimated cost | No cloud. About 0.35 USD at most in the required `regresion` check |
| Risks | **Moving dates:** the Omnibus changed the AI Act's timeline in 2026, Colorado replaced its law, and federal preemption is unsettled (primary sources, read dates and review dates in CI). **Secondary sources:** trackers and alerts disagree or lag (they are leads, never the citation). **Overreach:** a map that reads like legal advice (the not-legal-advice line and "for review by counsel" on every classification). **Scope creep:** sector and member-state law (pointers only). **One page:** the temptation to fit everything (the detail lives in the register) |

## Log

- 2026-12-26: plan created. The topic and criterion are from the program plan "Programa
  Experto en GenAI · Versión profesional" (week 25 row). The starting-point leads were read on 2026-12-26 from secondary
  sources and are re-checked against primary sources in activity 1. At that point week 22 was
  still open.
- 2026-12-28: plan corrected before starting. Manuel approved the five pull requests, instead of one per activity, and English only.
  Updated leads for the Omnibus, Colorado, California, New York and the federal order; the freshness check no longer blocks
  other weeks; the cost of the `regresion` check is stated; file names are in English.
- 2026-12-28: preparation and activity 1. The leads were checked against official texts ([sources.md](results/sources.md)). Corrected: the
  Omnibus reworded Article 4 and added two prohibitions, in force since 2 December 2026; California removed SB 942's user threshold; Utah's
  duties moved to Chapter 13-77. Colorado's enforcement is not settled, and NIST published a draft 2.0 of its framework.
- 2026-12-28: changes from the plan's first version. The three regime files are the register, with no merged copy that could drift. The freshness
  check has a workflow of its own, so it does not run on other weeks. The packages are installed with their hashes.
- 2026-12-28: activities 2 to 4. 72 entries: 26 for the EU, 16 for NIST and 30 for U.S. laws, written by three subagents, one per regime. The main
  session compared the riskiest claims with the official texts. One entry is unverified, Illinois's proposed rules, so it does not reach the map.
- 2026-12-28: the tables of the three pages are generated from the register, so a date cannot differ between them.
- 2026-12-28: left on the U.S. page and not in the register: Colorado's chatbot act (HB 26-1263), which excludes customer service and business
  tools, and SB 942's duties for hosting and large online platforms.
- 2026-12-28: activities 5 and 6. LegacyBridge is not high-risk in the EU as it is used today. 22 entries apply, 34 would apply if the use changed,
  and 16 do not apply. Of the 22, none is fully covered, 16 are partial and 6 are gaps. Most of the work goes to weeks 26 and 27.
  An independent review opened every cited file and corrected seven statements.
- 2026-12-28: LegacyBridge's verdicts left the register for a file of their own. What a law asks and how one system meets it change at different
  times and for different reasons.
- 2026-12-28: activities 7 and 8. The map prints on one Letter page. No renderer was added to the `semana25` group: Chrome prints the PDF on the Mac,
  and CI checks its page count, its size and the checksum of the page it came from. The questionnaire has eight questions and one rule per entry.
  LegacyBridge's answers give exactly the 22 entries of its classification. One entry was added, for AI in regulated products (2 August 2028), so
  the register has 73. The case study for the portfolio waits for Manuel's approval.
- 2026-12-28: an independent review of the map and the questionnaire found 18 inaccuracies, all fixed. The worst ones told a company that a rule did
  not reach it when it did, for example a frontier lab in New York City or a hospital in Texas. Each is now a test.
- 2026-12-28: activity 9. Three independent reviewers compared every entry with its official text and found 31 inaccuracies, all fixed
  ([review.md](results/review.md)). The register has one more entry, New York's transparency report, so it holds 74.
- 2026-12-28: activity 10. Criterion 25 is met, with notes. Manuel approved the case study, [regulatory-map.md](../case-studies/regulatory-map.md).
  The hand-off to week 26 is in the [README](README.md#hand-off-to-week-26).
- 2026-12-28: two tasks that a count against this plan found only partly done. Activity 5: each NIST risk now has a level, computed from the grid of ADR 0022.
  Activity 3: federal contracts and customers' questionnaires were checked. The plan assumed that federal procurement refers to NIST: three White House memos do
  not name it, and one clause for language models uses it only to define which subcontractors are covered.
- 2026-12-28: week 26 corrected LegacyBridge's file. The risk about the environment and the one about bias went from low to medium, and with the new documents 18
  of the 22 entries that apply are partial and 4 are gaps.
