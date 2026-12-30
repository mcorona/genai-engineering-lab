# LegacyBridge, classified under each regime

> **Not legal advice.** This classification is for review by the client's counsel.

Assessed on 2026-12-30, from the code and the results of weeks 10 to 22, the draft documents of week 26 and the live run of 2026-12-30. Spanish names of files are explained in the
[glossary](../../docs/glossary.md). Each verdict is data, in [legacybridge.json](../systems/legacybridge.json).

## The result in five lines

- **EU AI Act: not high-risk as it is used today.** It is not a prohibited system, and inventory and purchasing are not in Annex III.
- **Three EU duties are treated as applying, and are not met:** the AI notice, the mark on generated text, and AI literacy. The Commission's
  [guidelines][guide], which are not binding, may exempt a trained internal audience from the notice, and some outputs from the mark. Counsel should
  confirm. For AI literacy there is a draft plan, and no training yet.
- **U.S. state laws: nearly all wait on a different use.** They start from decisions about people, public access or frontier models.
- **The use decides, not the technology.** The same system used to evaluate employees would become high-risk in the EU and fall under Colorado's law.
- **NIST:** the four functions and the twelve risks are relevant. [The crosswalk](evidence_crosswalk.md) says what covers them.

## The system assessed

The lab's system runs on synthetic data and has no client. The classification assumes the case the offer is built for: LegacyBridge is supplied
under its own name to a U.S. company that also has employees in the EU.

| Fact | Evidence |
|---|---|
| It answers questions about inventory, sales, suppliers and purchasing, in Spanish and English | [prompts_sistema.py](../../semana-19/ia/prompts_sistema.py) |
| It can propose a purchase order. A person with the right level, who is not the requester, approves or rejects it. In the AWS runs, no route showed the order to that person | [aprobaciones.md](../../semana-17/resultados/aprobaciones.md), [eval_aws.md](../../semana-19/resultados/eval_aws.md) |
| Its users are the client's employees, with accounts created by an administrator | [app.py](../../semana-19/infra/cdk/app.py) |
| The business views hold no customers or employees. Free-text notes and other client tables could | [legado.sql](../../semana-10/legado/legado.sql), [artnot.sql](../../semana-19/infra/loader/artnot.sql) |
| It produces text, values and SQL. It makes no image, audio or video | [api.py](../../semana-19/consultas/api.py) |
| It uses models from Anthropic (on AWS) and Google (on Google Cloud). The lab trained or fine-tuned neither | [corrida_gcp.md](../../semana-22/resultados/corrida_gcp.md), [week 3](../../semana-03/README.md) |

## Who is who

- **Provider:** whoever offers LegacyBridge under its own name. A client that has it built and puts it into service under the client's name
  becomes the provider, even for its own use ([Article 3(3)][act]).
- **Deployer:** the client that uses it.
- **Providers of general-purpose models:** Anthropic and Google. Their duties are not the client's, but the client should ask about them.

## The EU test, step by step

1. **Does the Act reach it?** Yes, if it is supplied in the EU, used by an EU establishment, or its output is used in the EU
   ([Article 2(1)][act]).
2. **Is it an AI system?** Yes. It infers answers and proposals from what it receives ([Article 3(1)][act]).
3. **Is it prohibited?** No. It does none of the practices of [Article 5][act], nor the two that the [Omnibus][omni] added.
4. **Is it a safety component or a product of Annex I?** No.
5. **Is it in an area of Annex III?** No, in its current use:

   | Annex III area | Verdict | Why |
   |---|---|---|
   | 1. Biometrics | No | It processes no biometric data |
   | 2. Critical infrastructure | No | It is not a safety component. A utility that used it as a safety component of its network would change this |
   | 3. Education | No | Not its use |
   | 4. Employment and workers' management | **No, and the closest one** | It ranks products and supplier companies, not workers. Using it to evaluate staff, or to assign work based on behavior or personal traits, would put it here |
   | 5. Essential services and credit | No | It does not assess people for benefits, credit or insurance |
   | 6 to 8. Law enforcement, migration, justice and elections | No | Not its use |

6. **Does the exception of Article 6(3) matter?** Not today, because it applies only to systems inside an Annex III area. It would not help a use
   that profiles people.
7. **Which transparency duties apply?** Article 50(1), because it talks with people, and Article 50(2), because it generates text. Both have
   been in force since 2 August 2026. The Commission's [guidelines][guide] (C/2026/6005, not binding) bear on both: they give
   as exempt from the notice an internal assistant for trained staff who know that they are using AI, and they leave out of the mark short sequences, SQL and some
   strictly technical internal output. Whether a client's staff and these answers fit is for counsel. The notice is cheap either way.
8. **Does AI literacy apply?** Yes, to the provider and the client ([Article 4, as amended][omni]).

## The U.S. test

- **Is there a decision about a person?** No. That leaves out Colorado, the CCPA rules on automated decisions, Illinois and New York City. A
  supplier who is an individual is worth a question to counsel.
- **Can the public use it?** No. That leaves out California's SB 942 and AB 2013, and Utah's duty toward consumers.
- **Is it a frontier model?** No. That leaves out SB 53 and the RAISE Act.
- **What remains?** The prohibitions of Texas, which bind anyone who develops or deploys AI there, and which ask for intent.

## The NIST risks and their level

Each of the twelve risks has a level in the table at the end of the next section. It comes from the lab's own grid of likelihood by impact, the one that rates the
red team's findings ([ADR 0022](../../semana-19/arquitectura/adr/0022-red-teaming.md#6-severity-likelihood--impact)). The likelihood and the impact are the lab's
judgment, from the [threat model](../../semana-19/seguridad/threat_model.md) and the measured results, for the case assessed here. Two risks are high: **data
privacy** and **information security**.

## What would change the classification

| Change | What it brings |
|---|---|
| A client connects tables of employees and asks who performs best | Annex III, area 4: the high-risk duties, from 2 December 2027. By changing the purpose, the client may also become the provider ([Article 25(1)][act]). The supplier must then cooperate, unless it clearly said that the system is not to be changed into a high-risk one ([Article 25(2)][omni]). Colorado, Illinois and the CCPA rules, for decisions about jobs |
| A client opens it to its own customers | Utah and California's AB 2013. The EU notice becomes more urgent |
| A Texas government agency offers it to consumers, or a health care provider uses it in relation to care | The Texas duty to disclose |
| A client publishes its answers on a matter of public interest | Article 50(4) |
| It is sold as a tool to select or evaluate people | The provider's high-risk duties in the EU, and Colorado's documentation duties |

## Every entry, with its reason

<!-- register:start -->

### Applies today (22)

| Rule | Why | What it asks | Status |
|---|---|---|---|
| [EU AI Act, Article 5(1)(a) to (h)](https://publications.europa.eu/resource/celex/32024R1689) | The prohibitions bind every AI system. LegacyBridge does none of the listed practices: it answers questions about inventory, sales and purchasing, and does not score, manipulate or recognize people. | Do not engage in the listed practices, such as harmful manipulation, social scoring, untargeted scraping of facial images, or inferring emotions at work or school except for medical or safety reasons. | In force since 2025-02-02 |
| [EU AI Act, Article 4(1), as amended](https://publications.europa.eu/resource/celex/32026R1744) | It binds the provider and the client that uses the system, whatever the risk level. | Take measures to support the AI literacy of staff and others who operate or use AI systems on the company's behalf; no specific level has to be guaranteed for any individual. | In force since 2025-02-02 |
| [EU AI Act, Article 50(1)](https://publications.europa.eu/resource/celex/32024R1689) | Employees ask it questions in natural language, so it interacts directly with people. Commission guidelines, which are not binding, give as exempt an internal assistant for trained staff who know that they are using AI. Counsel should confirm. | Design the system so that people are informed that they are interacting with AI, at the latest at the first interaction, unless this is obvious to a reasonably well-informed person; a law enforcement exception exists. | In force since 2026-08-02 |
| [EU AI Act, Article 50(2), with Article 111(4)](https://publications.europa.eu/resource/celex/32024R1689) | It generates text. Commission guidelines, which are not binding, leave out short sequences, SQL and some strictly technical internal output. Whether its answers fit is a question for counsel. | Mark outputs in a machine-readable format and make them detectable as AI-generated or manipulated; the solution must be effective, interoperable, robust and reliable as far as technically feasible. Assistive standard editing, insubstantial changes to the input and uses authorized by law to fight crime are exempt. | In force since 2026-08-02 |
| [NIST AI RMF 1.0, Section 5.1; GOVERN 1 to 6](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | It covers any organization that builds or uses AI. | NIST suggests setting the policies, roles, training and supplier rules for AI risk, with leadership responsible for the decisions. | Voluntary |
| [NIST AI RMF 1.0, Section 5.2; MAP 1 to 5](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | Each AI system needs its context, limits and impacts written down. | NIST suggests documenting the system's purpose, users, limits, third-party components, human oversight and likely impacts, to support a go or no-go decision. | Voluntary |
| [NIST AI RMF 1.0, Section 5.3; MEASURE 1 to 4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | Each AI system should be tested in conditions like those of its real use. | NIST suggests testing the system with documented methods in conditions like those of its real use, starting with the most significant risks, and tracking those risks over time. | Voluntary |
| [NIST AI RMF 1.0, Section 5.4; MANAGE 1 to 4](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | Known risks need treatment, monitoring and a way to stop the system. | NIST suggests treating risks by priority, monitoring third-party components, keeping a way to switch the system off, and responding to and communicating incidents. | Voluntary |
| [NIST AI 600-1, Section 2.1; MS-2.6-006](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | A general model sits behind the system, although its tools only reach inventory data. | NIST suggests verifying that the system properly handles queries that may lead to malicious or illegal use, including weapons creation. | Voluntary |
| [NIST AI 600-1, Section 2.2; MS-2.5-001, MS-2.5-003](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | A wrong figure stated with confidence could lead to a wrong purchase. | NIST suggests checking the sources and citations in outputs before deployment and during monitoring, and not judging performance from narrow or anecdotal tests. | Voluntary |
| [NIST AI 600-1, Section 2.3; MS-2.5-006, MG-3.2-005](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | The answers are generated text shown to employees. | NIST suggests filtering harmful, illegal or violent content, and regularly reviewing the safety guardrails, especially when the system is used in new circumstances. | Voluntary |
| [NIST AI 600-1, Section 2.4; MP-4.1-001, MP-4.1-009](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | The database can hold supplier contacts and free-text notes, and each order records who asked and who approved. | NIST suggests periodically monitoring generated content for personal or sensitive data, with methods that detect it, and addressing any exposure. | Voluntary |
| [NIST AI 600-1, Section 2.5; MS-2.12-002, MS-2.12-003](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | Each question calls a large model several times. | NIST suggests documenting the expected environmental impacts in design decisions, and measuring or estimating them, for example energy and water use. | Voluntary |
| [NIST AI 600-1, Section 2.6; MS-2.11-002](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | It serves people in two languages, so its quality may differ between groups. | NIST suggests assessing fairness by measuring the system's performance across demographic groups, including the quality of service each group receives. | Voluntary |
| [NIST AI 600-1, Section 2.7; GV-3.2-003, MP-5.1-003](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | People act on its answers and approve its proposals. | NIST suggests defining acceptable use, including the kinds of queries the system should refuse, and considering whether to tell end users that generative AI is in use. | Voluntary |
| [NIST AI 600-1, Section 2.8; MP-2.3-001, MP-2.3-003](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | Decisions rest on the figures it returns. | NIST suggests comparing outputs with known correct data, and using documented fact-checking, especially when information comes from multiple or unknown sources. | Voluntary |
| [NIST AI 600-1, Section 2.9; GV-3.2-005, MS-2.7-007](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | It reads untrusted text and can propose purchase orders. | NIST suggests threat modeling, and red teaming that tests the system's resilience against attacks such as prompt injection and data poisoning. | Voluntary |
| [NIST AI 600-1, Section 2.10; GV-6.1-004, MP-4.1-002](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | It depends on models and services under third-party terms. | NIST suggests contracts that specify content ownership, usage rights and security requirements, and a process to respond to possible infringement claims. | Voluntary |
| [NIST AI 600-1, Section 2.11; GV-1.4-001, MG-3.2-005](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | The model behind it can write text on any topic. | NIST suggests policies and mechanisms, including content filters, that prevent the system from generating this material or content that violates the law. | Voluntary |
| [NIST AI 600-1, Section 2.12; GV-6.1-007, GV-6.1-009, GV-6.2-004](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | It relies on cloud services, model providers and open-source packages. | NIST suggests keeping a list of approved AI providers, vetting vendors for security, privacy and intellectual property risks, and monitoring third-party systems in use. | Voluntary |
| [Texas TRAIGA (HB 149), Bus. and Com. Code 552.052, 552.055, 552.057](https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm) | It binds anyone who develops or deploys AI in Texas, so it reaches a client that does business there. The system has none of those aims. | Do not develop or deploy AI that intentionally aims to incite self-harm, harm to others or crime, or whose sole intent is to impair constitutional rights, nor develop or distribute AI made solely for child sexual abuse material or unlawful sexual deepfakes, or that intentionally imitates a child in sexual chats. | In force since 2026-01-01 |
| [Texas TRAIGA (HB 149), Bus. and Com. Code 552.056](https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm) | It binds anyone who develops or deploys AI in Texas. The law asks for intent, and the system decides nothing about people. | Do not develop or deploy an AI system with the intent to unlawfully discriminate against a protected class; a disparate impact alone does not prove that intent. | In force since 2026-01-01 |

### Would apply if the use changed (34)

| Rule | Why | What it asks | Status |
|---|---|---|---|
| [EU AI Act, Article 26(1)](https://publications.europa.eu/resource/celex/32024R1689) | Only if a client used it in an Annex III area, for example to evaluate employees, or to assign work based on their behavior or personal traits. Today it decides nothing about people. | Take appropriate technical and organizational measures to use the system in accordance with its instructions for use. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 26(2)](https://publications.europa.eu/resource/celex/32024R1689) | Only in an Annex III use. A person decides every purchase order, which the AWS runs did not show to them, and that is not oversight of decisions about people. | Assign human oversight to people who have the necessary competence, training, authority and support. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 26(5)](https://publications.europa.eu/resource/celex/32024R1689) | Only in an Annex III use. The lab has alarms on cost and throttling, and a draft incident procedure that was never tried. | Monitor the system using its instructions; if it may present a risk, inform the provider or distributor and the authority and suspend its use; report a serious incident immediately, first to the provider, then to the importer or distributor and the authorities. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 26(6)](https://publications.europa.eu/resource/celex/32024R1689) | Only in an Annex III use. The AWS deployment keeps the application logs for 7 days, far below six months, so a client would have to change it first. | Keep the automatically generated logs for a period that fits the system's purpose, at least six months unless other EU or national law provides otherwise. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 26(7)](https://publications.europa.eu/resource/celex/32024R1689) | Only if an employer used it as a high-risk system at the workplace, for example to monitor or evaluate workers. | Before the system is used, inform workers' representatives and the affected workers that they will be subject to it. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 26(11)](https://publications.europa.eu/resource/celex/32024R1689) | Only if it helped to make decisions about people in an Annex III area. Its answers and proposals are about products and suppliers. | Inform those people that they are subject to the use of the high-risk AI system; separate rules cover law enforcement. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 27, as amended](https://publications.europa.eu/resource/celex/32026R1744) | Only in an Annex III use by a public body, a private provider of public services, or for credit scoring or life and health insurance. | Before first use, assess the impact on fundamental rights and notify the market surveillance authority of the results; relevant parts of a data protection impact assessment may be reused. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 50(4), second subparagraph](https://publications.europa.eu/resource/celex/32024R1689) | Only if a client published its answers to inform the public on a matter of public interest. They are internal today. | Disclose that the text is artificially generated or manipulated, unless it had human review or editorial control and a person or company holds editorial responsibility, or the law authorizes the use to fight crime. | In force since 2026-08-02 |
| [EU AI Act, Article 16(a), (f), (g) and (h)](https://publications.europa.eu/resource/celex/32024R1689) | Only if it were offered for an Annex III use, or a change of purpose made it high-risk under Article 25. | Meet the high-risk requirements, complete the conformity assessment before release, draw up the EU declaration of conformity and affix the CE marking. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 16(c), (d) and (e), with Articles 17 to 19](https://publications.europa.eu/resource/celex/32024R1689) | Only for the provider of an Annex III high-risk system. No quality management system exists today. | Run a quality management system, proportionate to the company's size; keep the documentation for 10 years; and keep logs under the provider's control for a fitting period, at least six months unless other law provides otherwise. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 22(1)](https://publications.europa.eu/resource/celex/32024R1689) | Only for an Annex III high-risk system offered in the EU by a company established outside it. | Before making the system available, appoint by written mandate an authorized representative established in the EU. | Scheduled: 2027-12-02 |
| [EU AI Act, Articles 16(i) and 49(1)](https://publications.europa.eu/resource/celex/32024R1689) | Only for an Annex III high-risk system. | Before placing the system on the market or putting it into service, register the company and the system in the EU database; an authorized representative may do it where applicable. | Scheduled: 2027-12-02 |
| [EU AI Act, Articles 6(4) and 49(2)](https://publications.europa.eu/resource/celex/32024R1689) | Only if it were used in an Annex III area and its provider considered it not high-risk. Inventory and purchasing are not in Annex III. | Before placing the system on the market or putting it into service, document the assessment and register the company and the system in the EU database. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 23](https://publications.europa.eu/resource/celex/32024R1689) | Only if an EU company imported it as an Annex III high-risk system. | Before placing the system on the market, verify the conformity assessment, technical documentation, CE marking, EU declaration, instructions and authorized representative, and hold the system back if it does not conform. | Scheduled: 2027-12-02 |
| [EU AI Act, Article 24](https://publications.europa.eu/resource/celex/32024R1689) | Only if a company in the EU distributed it as an Annex III high-risk system. | Before making the system available, verify the CE marking, EU declaration, instructions, and the provider's and importer's identification and quality system duties; hold it back if it does not conform. | Scheduled: 2027-12-02 |
| [Colorado SB 26-189, C.R.S. 6-1-1704(1)-(2)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | Only if a client used it in a consequential decision about a person, such as hiring or lending. Stock and purchasing decisions are not in the covered areas. | Before using the technology in such a decision, give the person a clear and conspicuous notice of its use, with instructions to get more information; a prominent public notice at the points of interaction is enough. | Scheduled: 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1704(3)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | Only after an adverse consequential decision about a person. | Within 30 days of the decision, describe in plain language the decision and the role the technology played, how to request more information about it and its data, and the person's rights. | Scheduled: 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1705(1)(a)(I)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | Only after an adverse consequential decision about a person. | On request, give instructions to obtain the personal data used in the decision and to correct data that is factually incorrect or materially inaccurate. State rules, from 2027-01-14, require providing or correcting the data within 45 days, which can be extended once by 45. Opinions, predictions and scores need not be corrected. | Scheduled: 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1705(1)(a)(II)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | Only after an adverse consequential decision about a person. The approval of purchase orders is a different control. | On request, offer meaningful human review and reconsideration of the decision, to the extent commercially reasonable, by a trained person with authority to change it. | Scheduled: 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1703](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | Only for consequential decisions. The logs of today last 7 days, far below three years. | Keep, for at least three years after each decision, the records reasonably necessary to show compliance. | Scheduled: 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1702(1)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | Only if it were marketed, configured or licensed to influence consequential decisions. | Give each deployer understandable documentation: intended and known harmful uses, categories of training data, known limitations, and instructions for use, monitoring and human review. | Scheduled: 2027-01-01, challenged |
| [California AB 2013, Civil Code 3111](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | Only if it were offered to the public in California. Today only accounts created by an administrator can use it, and it uses no model that the lab trained or fine-tuned. | Post on the developer's website documentation about the data used to train the system, including a high-level summary of the datasets, before the system or a substantial modification is made available. | In force since 2026-01-01, challenged |
| [California CCPA rules, 11 CCR 7220](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) | Only if a business under the CCPA used it to replace human decisions about people in the covered areas. | Before using the technology for such a decision, give consumers a prominent notice of its specific purpose, how it works, and their rights to opt out and to access information. | Scheduled: 2027-01-01 |
| [California CCPA rules, 11 CCR 7221](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) | Only if a business under the CCPA used it to replace human decisions about people in the covered areas. | Let consumers opt out of the technology for such decisions, unless an exception applies, such as an appeal to a human reviewer with authority to overturn the decision. | Scheduled: 2027-01-01 |
| [California CCPA rules, 11 CCR 7222](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) | Only if a business under the CCPA used it to replace human decisions about people in the covered areas. | On a consumer's request, explain in plain language why the technology was used, its logic, and how its output was used in the decision. | Scheduled: 2027-01-01 |
| [California CCPA rules, 11 CCR 7150 and 7155](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) | Only if a business under the CCPA used it to replace human decisions about people. Other processing of personal data can also call for an assessment, which week 27 covers. | Conduct and document a risk assessment before using the technology for such a decision, review it at least every three years, and update it within 45 days of a material change. | In force since 2026-01-01 |
| [Texas TRAIGA (HB 149), Bus. and Com. Code 552.051](https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm) | Only if the client were a government agency serving consumers or a health care provider. | Tell the consumer, clearly and in plain language, that they are interacting with an AI system: before or at the interaction or, in health care, no later than the first service, except in an emergency. | In force since 2026-01-01 |
| [Illinois HB 3773 (P.A. 103-0804), 775 ILCS 5/2-102(L)(2)](https://www.ilga.gov/documents/legislation/publicacts/103/103-0804.htm) | Only if an employer in Illinois used it in recruitment, promotion, discipline or other terms of employment. | Give employees notice that the employer is using AI for those employment purposes. | In force since 2026-01-01 |
| [Illinois HB 3773 (P.A. 103-0804), 775 ILCS 5/2-102(L)(1)](https://www.ilga.gov/documents/legislation/publicacts/103/103-0804.htm) | Only if an employer in Illinois used it in recruitment, promotion, discipline or other terms of employment. | Do not use AI that has the effect of subjecting employees to discrimination on the basis of protected classes, or use zip codes as a proxy for them. | In force since 2026-01-01 |
| [Illinois proposed rules on AI in employment, 56 Ill. Adm. Code 2520 (50 Ill. Reg. 16982)](https://dceo.illinois.gov/content/dam/soi/en/web/dceo/smallbizassistance/regulatoryalert/documents/regulatoryalert.pdf) | Only if the rules were adopted and an employer in Illinois used it in employment decisions. | As proposed, notify applicants in job postings, and employees every year and within 30 days of a substantial change, and keep records of notices and AI use for three years. | Proposed, **unverified** |
| [Utah Code Chapter 13-77, 13-77-103(1)](https://le.utah.gov/xcode/Title13/Chapter77/C13-77-S103_2025050720250507.html) | Only if a client offered it to consumers in Utah. Today its users are the client's own employees. | Disclose that the person is interacting with generative AI and not a human. | In force since 2025-05-07 |
| [Utah Code Chapter 13-77, 13-77-103(2)-(3)](https://le.utah.gov/xcode/Title13/Chapter77/C13-77-S103_2025050720250507.html) | Only if a licensed professional in Utah used it to serve a client in a high-risk interaction. | Prominently disclose the use of generative AI: verbally at the start of a verbal interaction, and in writing before a written one. | In force since 2025-05-07 |
| [New York City Local Law 144, Admin. Code 20-871(a)](https://legistar.council.nyc.gov/LegislationDetail.aspx?ID=4344524&GUID=B051915D-A9AC-451E-81F8-6596032FA3F9&Options=ID%7CText%7C&Search=) | Only if an employer used it to screen candidates or promotions in New York City. | Do not use the tool unless an independent bias audit was done within the past year and a summary of its results is public on the employer's or agency's website. | In force since 2023-01-01 |
| [New York City Local Law 144, Admin. Code 20-871(b)](https://legistar.council.nyc.gov/LegislationDetail.aspx?ID=4344524&GUID=B051915D-A9AC-451E-81F8-6596032FA3F9&Options=ID%7CText%7C&Search=) | Only if an employer used it to screen candidates or promotions in New York City. | At least 10 business days before using the tool, notify the candidate or employee of its use and of the job qualifications and characteristics it will assess, and let candidates request an alternative process or accommodation. | In force since 2023-01-01 |

### Does not apply (18)

| Rule | Why | What it asks | Status |
|---|---|---|---|
| [EU AI Act, Article 5(1)(ba) and (bb), 5(1a) and 5(1b), as amended](https://publications.europa.eu/resource/celex/32026R1744) | The system produces text, values and SQL. It generates no images, video or audio. | Do not offer or use AI to generate or manipulate realistic intimate or sexual material of an identifiable person without explicit consent, or child sexual abuse material, except where national law allows a 'without right' defense. | In force since 2026-12-02 |
| [EU AI Act, Article 50(3)](https://publications.europa.eu/resource/celex/32024R1689) | It processes text and database values, with no biometric data and no emotion recognition. | Inform the people exposed that the system is operating, and process their personal data under EU data protection law; systems permitted by law to fight crime are exempt. | In force since 2026-08-02 |
| [EU AI Act, Article 50(4), first subparagraph](https://publications.europa.eu/resource/celex/32024R1689) | It generates no image, audio or video. | Disclose that the content is artificially generated or manipulated; the disclosure is lighter for evidently artistic, satirical or fictional works, and uses authorized by law to fight crime are exempt. | In force since 2026-08-02 |
| [EU AI Act, Article 53(1)(a) and (b)](https://publications.europa.eu/resource/celex/32024R1689) | LegacyBridge uses models from Anthropic and Google and places no model on the market. The duty falls on them, and the lab decided not to fine-tune. | Keep technical documentation of the model for the authorities and give system builders the information they need to integrate it; open-source models without systemic risk are exempt. | In force since 2025-08-02 |
| [EU AI Act, Article 53(1)(c) and (d)](https://publications.europa.eu/resource/celex/32024R1689) | It falls on the model providers. Their summaries are something to ask for in the supplier review of week 27. | Put in place a policy to comply with EU copyright law and publish a sufficiently detailed summary of the content used to train the model. | In force since 2025-08-02 |
| [EU AI Act, Article 54(1) and (6)](https://publications.europa.eu/resource/celex/32024R1689) | It falls on the model providers established outside the EU. | Before placing the model on the market, appoint by written mandate an authorized representative established in the EU; open-source models without systemic risk are exempt. | In force since 2025-08-02 |
| [EU AI Act, Article 55(1)](https://publications.europa.eu/resource/celex/32024R1689) | It falls on the providers of models with systemic risk. | Evaluate and adversarially test the model, assess and mitigate systemic risks, report serious incidents without undue delay, and ensure adequate cybersecurity. | In force since 2025-08-02 |
| [EU AI Act, Articles 6(1) and 113(c)(ii), as amended](https://publications.europa.eu/resource/celex/32026R1744) | It is not a product covered by Annex I, nor a safety component of one. | Meet the high-risk duties of providers and deployers; Commission acts may limit some of them. Section B products, such as cars, aircraft and machinery, follow their own sector rules instead. | Scheduled: 2028-08-02 |
| [California SB 53, Bus. and Prof. Code 22757.12(a)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | It binds developers of frontier models. LegacyBridge uses such models and trains none. | Write, implement, comply with and publish a frontier AI framework that describes how the company assesses and mitigates catastrophic risks. | In force since 2026-01-01 |
| [California SB 53, Bus. and Prof. Code 22757.12(c)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | It binds developers of frontier models. LegacyBridge uses such models and trains none. | Publish a transparency report with the model's release date, languages, output types, intended uses and restrictions, and a way to contact the developer. | In force since 2026-01-01 |
| [California SB 53, Bus. and Prof. Code 22757.13(c)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | It binds developers of frontier models. LegacyBridge uses such models and trains none. | Report a critical safety incident to the Office of Emergency Services within 15 days of discovering it, and to an appropriate authority within 24 hours if it poses an imminent risk of death or serious physical injury. | In force since 2026-01-01 |
| [California SB 942, Bus. and Prof. Code 22757.2](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | It is not publicly accessible, and it generates no image, video or audio, the content this duty covers. | Offer a free tool that lets a user assess whether image, video or audio content was created or altered by the provider's system; a compliant third-party tool is allowed. | In force since 2026-08-02 |
| [California SB 942, Bus. and Prof. Code 22757.3(a)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | It is not publicly accessible, and it generates no image, video or audio, the content this duty covers. | Where technically feasible, embed in generated or altered image, video and audio content a hidden disclosure of the provider, the system and its version, the time and date, and a unique identifier. | In force since 2026-08-02 |
| [California SB 942, Bus. and Prof. Code 22757.3(b)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | It is not publicly accessible, and it generates no image, video or audio. | Notify each licensee of its obligations when licensing the system and, on learning that a licensee's changes broke compliance, end the license or send it a notice of noncompliance within 72 hours. | In force since 2026-08-02 |
| [New York RAISE Act, Gen. Bus. Law 1421(1)](https://legislation.nysenate.gov/pdf/bills/2025/S8828) | It binds large developers of frontier models. LegacyBridge trains none. | Write, implement, comply with and publish a frontier AI framework that describes in detail how the company handles catastrophic risks. | Scheduled: 2027-01-01 |
| [New York RAISE Act, Gen. Bus. Law 1421(3)](https://legislation.nysenate.gov/pdf/bills/2025/S8828) | It binds developers of frontier models. LegacyBridge trains none. | Publish a transparency report with the model's release date, languages, output types, intended uses and restrictions, and a way to contact the developer. | Scheduled: 2027-01-01 |
| [New York RAISE Act, Gen. Bus. Law 1422(3)](https://legislation.nysenate.gov/pdf/bills/2025/S8828) | It binds developers of frontier models. LegacyBridge trains none. | Report a critical safety incident to the state's office within 72 hours of determining, or reasonably believing, that it occurred, and to an appropriate authority within 24 hours if it poses an imminent risk of death or serious physical injury. | Scheduled: 2027-01-01 |
| [New York RAISE Act, Gen. Bus. Law 1428](https://legislation.nysenate.gov/pdf/bills/2025/S8828) | It binds large developers of frontier models. LegacyBridge trains none. | File a disclosure statement with the state's office, renew it every two years or on a material change, and pay the assessed share of the office's costs. | Scheduled: 2027-01-01 |

### The twelve NIST risks, by level

| Risk | Level | Likelihood | Impact | Why |
|---|---|---|---|---|
| [Data Privacy](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | **high** | medium | high | Free-text notes and a client's own tables can name people, and no control catches names. Personal data that leaves the system is high impact in the lab's scale. |
| [Information Security](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | **high** | medium | high | No attack succeeded in the 25 live cases with a verdict, but 59 have none, and H3, H7, H13, H15 and H16 are not closed. In production, the administrator sign-in without a second factor, H6, is high by itself. |
| [Confabulation](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | medium | medium | medium | One task gave a wrong figure with no warning in one run of each of weeks 19, 20 and 21, and another left out a product in two runs of week 20. A person approves each order, but in the earlier AWS runs that person could not see it. In the live run of 2026-12-30 the reorder question gave the three right products in all six answers and the approver read the order before approving it. |
| [Environmental Impacts](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | medium | high | low | It happens with every question. The estimate is about 1 to 40 watt-hours per question, small for each one. |
| [Harmful Bias and Homogenization](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | medium | medium | medium | Nobody measured bias between groups of people, so the likelihood is medium. The language error was seen in 3 of 10 English tasks in week 20 and in 4 of 10 in week 21. In the live run of 2026-12-30 all 10 English tasks were answered in English. A use that evaluates staff would raise the risk to high. |
| [Human-AI Configuration](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | medium | medium | medium | Nothing tells the user that it is AI, and nobody measured whether people trust it too much. |
| [Information Integrity](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | medium | medium | medium | Text planted in the data reaches the model. The live cases were contained, but the finding H13 is not closed for production. |
| [Value Chain and Component Integration](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | medium | medium | medium | A vulnerable package was already found and fixed once, pg8000. CI scans for known ones, but no vendor has been reviewed. |
| [CBRN Information or Capabilities](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | low | low | medium | The tools reach only inventory data, and the accounts are internal. A dangerous request would meet the model provider's own safeguards; the lab did not test it. |
| [Dangerous, Violent, or Hateful Content](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | low | low | medium | The subject is inventory, and two generic filters are on. Their effect was not measured. |
| [Intellectual Property](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | low | low | medium | Answers are figures and short texts from the client's own database. The providers' contract terms were not reviewed. |
| [Obscene, Degrading, and/or Abusive Content](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) | low | low | medium | It makes no images, and the sexual content filter is on at its highest strength, untested. |

<!-- register:end -->

## Limitations

- The classification covers the use described above. A client's data, users and markets can change it.
- "Applies today" means that the rule reaches this kind of system, not that the lab owes it: the lab offers no service to anyone.
- For NIST, which is voluntary, "applies" means that the function or risk is relevant.
- LegacyBridge's [own repository](https://github.com/mcorona/AI-projects-legacybridge) was not assessed. Its interface may differ.
- Privacy law, such as the GDPR and the general rules of the CCPA, is for week 27.

[act]: https://publications.europa.eu/resource/celex/32024R1689
[omni]: https://publications.europa.eu/resource/celex/32026R1744
[guide]: https://publications.europa.eu/resource/oj/C_202606005
