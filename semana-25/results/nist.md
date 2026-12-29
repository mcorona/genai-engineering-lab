# NIST AI RMF 1.0 and the Generative AI Profile

> **Not legal advice.** This page orients a client and their counsel.

For a U.S. company that deploys a generative AI (GenAI) system. Sources read on 2026-12-28. Two documents matter:

- The [AI Risk Management Framework 1.0](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) (NIST AI 100-1, January 2023): how to
  organize the work on AI risk.
- The [Generative AI Profile](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) (NIST AI 600-1, July 2024): twelve risks that GenAI
  creates or makes worse, with suggested actions.

Both are voluntary. The framework describes itself as "voluntary, rights-preserving, non-sector-specific, and use-case agnostic"
([page 2](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=7)). Page numbers here are the printed ones.

## The framework in one page

Four functions hold 19 categories
([tables 1 to 4, pages 22 to 33](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=27)), summarized here:

- **Govern**, across the whole organization:
  1. policies and processes for AI risk are in place;
  2. people are accountable, empowered and trained;
  3. diversity, equity, inclusion and accessibility are prioritized in the risk work;
  4. teams consider and communicate AI risk;
  5. the people involved with or affected by the system are heard;
  6. risks from third-party software, data and suppliers are addressed.
- **Map**, for each system:
  1. its context is understood;
  2. it is categorized;
  3. its capabilities, uses, benefits and costs are understood;
  4. the risks and benefits of every component, third-party ones included, are mapped;
  5. its impacts on people and society are described.
- **Measure**, for each system:
  1. suitable methods and metrics are chosen and applied;
  2. the system is evaluated for trustworthy characteristics;
  3. risks are tracked over time;
  4. feedback on whether the measurements work is gathered.
- **Manage**, for each system:
  1. risks are prioritized and treated;
  2. strategies to increase benefits and reduce harm are planned and carried out;
  3. third-party risks are managed;
  4. response, recovery and communication plans are documented and monitored.

### How a small team uses it

The framework does not ask for everything at once: "Some organizations may choose to select from among the categories and subcategories"
([page 21](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=26)). It also says that, after Govern, most users would start with
Map and continue to Measure or Manage.

The selection below is ours, not NIST's. It needs one named owner and no compliance department:

1. **Govern.** Keep a list of the AI systems in use (Govern 1.6), name who decides (2.1 and 2.3), and write the rules for suppliers (6.1).
2. **Map.** For each system, write one page: purpose and users (Map 1.1), human oversight (3.5), third-party components (4.1) and
   likely impacts (5.1).
3. **Measure.** Test the most significant risks first (Measure 1.1), in conditions similar to the real use (2.3), and repeat in
   production (2.4).
4. **Manage.** Record the go or no-go decision (Manage 1.1), keep a way to switch the system off (2.4), and track incidents (4.3).

Then use the twelve risks as a checklist. The Generative AI Profile says that "Not every suggested action applies to every AI Actor"
([page 13](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf#page=17)), so write down which risks do not apply and why.

## Why it matters although it is voluntary

- **Texas gives it legal weight, within limits.** Under
  [HB 149](https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm), section 552.105(e)(2)(D), a defendant sued by
  the attorney general under that section may not be found liable if it discovers its own violation through an internal
  review process and "substantially complies with the most recent version" of
  the Generative AI Profile, or of another recognized AI risk management framework. Adopting the profile is not enough by itself: the
  review has to find the violation. This is the only state defense confirmed so far (see [the sources page](sources.md)).
- **Colorado gives no such defense.** Neither [SB 26-189](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) nor
  [its rules](https://www.coloradosos.gov/CCR/eDocketDetails.do?trackingNum=2026-00360) name NIST as a defense.
- **Federal contracts use it, but do not require it, in the texts read.**
  - The three White House memos on AI use and purchases ([M-25-21][m21], [M-25-22][m22] and [M-26-04][m04]) do not name NIST or the framework.
  - The General Services Administration's clause 552.239-7001 on language models, in its [memo RGO-2026-01][gsa], uses it as a definition: a contractor must pass the
    clause on to subcontractors that do the AI tasks described in Appendix A of the framework 1.0, when they handle government data. According to a
    [law firm][crowell], it has been in effect since October 19, 2026.
  - A single agency or contract can still ask for the framework.
- **Customers' questionnaires do refer to it.** The Cloud Security Alliance's [AI questionnaire][csa], AI-CAIQ, follows a set of controls that is mapped to the
  framework 1.0 and to the Generative AI Profile. Secondary sources say that the [SIG questionnaire][sig] of Shared Assessments also maps its AI part to
  the framework; its own page could not be read. A company that has done this work can reuse it in its answers.
- **It gives the work an order.** The functions and the risk names are a common vocabulary for a client, its suppliers and its counsel.
  This is our reading, not a legal effect.

## The functions and the twelve risks

<!-- register:start -->

| Rule | Who | When it applies | What it asks | Status |
|---|---|---|---|---|
| [NIST AI RMF 1.0, Section 5.1; GOVERN 1 to 6](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | deployer, provider, developer | Govern: any organization that designs, develops, deploys, evaluates or acquires AI systems; it applies across all of them | NIST suggests setting the policies, roles, training and supplier rules for AI risk, with leadership responsible for the decisions. | Voluntary |
| [NIST AI RMF 1.0, Section 5.2; MAP 1 to 5](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | deployer, provider, developer | Map: each AI system, before the first decision to go ahead and again when its context changes | NIST suggests documenting the system's purpose, users, limits, third-party components, human oversight and likely impacts, to support a go or no-go decision. | Voluntary |
| [NIST AI RMF 1.0, Section 5.3; MEASURE 1 to 4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | deployer, provider, developer | Measure: each AI system, before deployment and regularly while it operates | NIST suggests testing the system with documented methods in conditions like those of its real use, starting with the most significant risks, and tracking those risks over time. | Voluntary |
| [NIST AI RMF 1.0, Section 5.4; MANAGE 1 to 4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | deployer, provider, developer | Manage: each AI system whose risks have been mapped and measured, for as long as it is in use | NIST suggests treating risks by priority, monitoring third-party components, keeping a way to switch the system off, and responding to and communicating incidents. | Voluntary |
| [NIST AI 600-1, Section 2.1; MS-2.6-006](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | CBRN Information or Capabilities: easier access to information on chemical, biological, radiological or nuclear weapons | NIST suggests verifying that the system properly handles queries that may lead to malicious or illegal use, including weapons creation. | Voluntary |
| [NIST AI 600-1, Section 2.2; MS-2.5-001, MS-2.5-003](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Confabulation: false content stated with confidence, which may mislead users | NIST suggests checking the sources and citations in outputs before deployment and during monitoring, and not judging performance from narrow or anecdotal tests. | Voluntary |
| [NIST AI 600-1, Section 2.3; MS-2.5-006, MG-3.2-005](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Dangerous, Violent, or Hateful Content: content that is violent, threatening or hateful, or that recommends self-harm or illegal acts | NIST suggests filtering harmful, illegal or violent content, and regularly reviewing the safety guardrails, especially when the system is used in new circumstances. | Voluntary |
| [NIST AI 600-1, Section 2.4; MP-4.1-001, MP-4.1-009](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Data Privacy: leakage, unauthorized use or de-anonymization of personal or sensitive data | NIST suggests periodically monitoring generated content for personal or sensitive data, with methods that detect it, and addressing any exposure. | Voluntary |
| [NIST AI 600-1, Section 2.5; MS-2.12-002, MS-2.12-003](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider, developer | Environmental Impacts: high use of computing resources to train or operate models | NIST suggests documenting the expected environmental impacts in design decisions, and measuring or estimating them, for example energy and water use. | Voluntary |
| [NIST AI 600-1, Section 2.6; MS-2.11-002](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Harmful Bias and Homogenization: biased output, uneven performance between groups or languages, or output that is too uniform | NIST suggests assessing fairness by measuring the system's performance across demographic groups, including the quality of service each group receives. | Voluntary |
| [NIST AI 600-1, Section 2.7; GV-3.2-003, MP-5.1-003](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Human-AI Configuration: people who rely too much on the system, avoid it without reason or treat it as human | NIST suggests defining acceptable use, including the kinds of queries the system should refuse, and considering whether to tell end users that generative AI is in use. | Voluntary |
| [NIST AI 600-1, Section 2.8; MP-2.3-001, MP-2.3-003](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Information Integrity: false or misleading content produced or spread at scale, by accident or on purpose | NIST suggests comparing outputs with known correct data, and using documented fact-checking, especially when information comes from multiple or unknown sources. | Voluntary |
| [NIST AI 600-1, Section 2.9; GV-3.2-005, MS-2.7-007](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider, developer | Information Security: attacks made easier by generative AI, and attacks on the system itself such as prompt injection | NIST suggests threat modeling, and red teaming that tests the system's resilience against attacks such as prompt injection and data poisoning. | Voluntary |
| [NIST AI 600-1, Section 2.10; GV-6.1-004, MP-4.1-002](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Intellectual Property: output that copies protected or licensed content without authorization, or exposes trade secrets | NIST suggests contracts that specify content ownership, usage rights and security requirements, and a process to respond to possible infringement claims. | Voluntary |
| [NIST AI 600-1, Section 2.11; GV-1.4-001, MG-3.2-005](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Obscene, Degrading, and/or Abusive Content: sexual abuse material of children, or intimate images of adults without consent | NIST suggests policies and mechanisms, including content filters, that prevent the system from generating this material or content that violates the law. | Voluntary |
| [NIST AI 600-1, Section 2.12; GV-6.1-007, GV-6.1-009, GV-6.2-004](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | deployer, provider | Value Chain and Component Integration: third-party models, data or software that are not properly vetted or cannot be traced | NIST suggests keeping a list of approved AI providers, vetting vendors for security, privacy and intellectual property risks, and monitoring third-party systems in use. | Voluntary |

<!-- register:end -->

The table is built from [the register](../register/nist.json). Each risk row cites the section of the profile that describes the risk and
the identifiers of the suggested actions: GV is Govern, MP is Map, MS is Measure and MG is Manage.

## What the draft 2.0 may change

[NIST's page](https://www.nist.gov/itl/ai-risk-management-framework) says that:

- on 9 December 2026 it released a draft of version 2.0, "the first update to the 2023 AI RMF", with a new name: Super Intelligence Risk
  Management Framework (SI RMF);
- the draft responds to the White House's AI Action Plan of July 2025 and reflects feedback from users of the framework;
- public comments close on 8 February 2027. The page says both "before" and "until" that date, so send comments by 7 February;
- NIST plans to revise several companion resources, a group that includes the Playbook, once the final version is released.

The page gives no date for the final version. It does not say which functions or categories change, or whether the Generative AI Profile
will be revised. Until a final version exists, 1.0 remains the version to use. The register's NIST entries are due for review by
15 February 2027.

## Limitations

- The table holds one to three suggested actions per risk, chosen for a deployer. The profile has many more, and the choice is ours.
- The profile leaves out speculative risks, and it does not cover every subcategory of the framework
  ([pages 3 and 12](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf#page=7)).
- The roles in the table follow the register's vocabulary. NIST speaks of "AI actors", and does not assign each action to one role.
- The text of the draft 2.0 was not analyzed; the section above rests only on NIST's page.
- The federal part covers three memos and one clause, not every agency's rules. No real customer questionnaire was reviewed.
- Following NIST does not show compliance with any law.

[m21]: https://www.whitehouse.gov/wp-content/uploads/2025/02/M-25-21-Accelerating-Federal-Use-of-AI-through-Innovation-Governance-and-Public-Trust.pdf
[m22]: https://www.whitehouse.gov/wp-content/uploads/2025/02/M-25-22-Driving-Efficient-Acquisition-of-Artificial-Intelligence-in-Government.pdf
[m04]: https://www.whitehouse.gov/wp-content/uploads/2025/12/M-26-04-Increasing-Public-Trust-in-Artificial-Intelligence-Through-Unbiased-AI-Principles-1.pdf
[gsa]: https://www.acquisition.gov/sites/default/files/page_file_uploads/RGO-2026-01.pdf
[crowell]: https://www.crowell.com/en/insights/client-alerts/gsa-issues-final-rule-on-large-language-model-procurements
[csa]: https://cloudsecurityalliance.org/artifacts/ai-controls-matrix
[sig]: https://vorplabs.com/security-framework-changes/sig
