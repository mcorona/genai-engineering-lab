# U.S. state and city AI laws, and the federal push

> **Not legal advice.** This page orients a client and their counsel.

This page is for a U.S. company that builds or deploys GenAI. The official texts were read on 2026-12-28. The obligations are also data, in
[us.json](../register/us.json).

## The laws at a glance

"NIST or ISO defense" means that the text gives a legal benefit to a company that follows the NIST AI RMF or ISO/IEC 42001.

| Law | Who it binds | Enforcer | Penalty in the text | NIST or ISO defense |
|---|---|---|---|---|
| [Colorado SB 26-189][co] | Deployers and developers of technology that materially influences decisions on education, jobs, housing, finance, insurance, health care or essential government services | Attorney General only; 60 days to cure, with exceptions | A deceptive trade practice; the act states no amount | None |
| [California SB 53][ca] | Developers of frontier models (more than 10^26 operations); most duties fall on those with more than $500 million in revenue | Attorney General | Up to $1 million per violation, for large developers | None; the published framework must say how it incorporates national and international standards |
| [California AB 2013][ca] | Developers of GenAI systems offered to the public | Not named in the sections read | None in the sections read | None |
| [California SB 942][ca], amended by SB 1000 | Anyone who produces a GenAI system publicly accessible in the state | Attorney General, city attorneys and county counsel | $5,000 per violation; each day counts as one. $50,000 for falsely claiming to be assistive technology | None |
| [California CCPA rules][ccpa] on automated decisions | Businesses under the CCPA that replace, or substantially replace, human decisions with technology | California Privacy Protection Agency and Attorney General | Up to $2,500 per violation, or $7,500 if intentional or if it involves minors' data, before inflation adjustments ([Civil Code 1798.155 and 1798.199.90][ca]) | None |
| [Texas TRAIGA (HB 149)][tx] | Anyone who develops or deploys AI in Texas; the disclosure duty binds only government agencies and health care providers | Attorney General; 60 days to cure | $10,000 to $12,000 if curable; $80,000 to $200,000 if not; $2,000 to $40,000 per day if it continues. A licensing agency can add up to $100,000 | **Yes, limited** (see below) |
| [Illinois HB 3773][il] | Employers that use AI in employment decisions | Department of Human Rights | A civil rights violation; the act states no amount | None |
| [Utah Chapter 13-77][ut] | Suppliers that use generative AI with consumers, and regulated occupations | [Division of Consumer Protection][ut5] | Up to $2,500 per violation; up to $5,000 for violating an order | None; another safe harbor exists (see below) |
| [New York City Local Law 144][nyc] | Employers and employment agencies that use automated hiring or promotion tools | [Department of Consumer and Worker Protection][dcwp] | Up to $500 for a first violation; $500 to $1,500 for each later one | None |
| [New York RAISE Act][ny] | Developers of frontier models; most duties fall on those with more than $500 million in revenue | Attorney General, and an office in the [Department of Financial Services][digit] | For large developers, up to $1 million for a first violation and $3 million for later ones; $1,000 per day without a filed statement | None; same rule on standards as SB 53 |

**The Texas defense.** Under section 552.105(e), a defendant is not liable if it discovers the violation itself through an internal review process
while it substantially complies with NIST's Generative AI Profile or "another nationally or internationally recognized risk management framework".
Feedback and red-team testing also count as ways to discover it. The text does not name ISO/IEC 42001, so whether it qualifies is a question for
counsel. Adopting a framework is not, by itself, a defense.

**The Utah safe harbor.** Under [section 13-77-104][ut4], a company avoids enforcement of the disclosure duty if its AI says clearly, at the start and
throughout the interaction, that it is generative AI, is not human, or is an AI assistant.

## What this means for most companies

- **A company that builds on another provider's model** does not become a frontier developer by using that model. SB 53 and the RAISE Act mainly matter
  as questions to ask the model's provider.
- **Fine-tuning can bring duties.** AB 2013 defines a developer as one who also "substantially modifies" a system, and that includes fine-tuning that
  materially changes it.
- **Decisions about people bring the most duties:** Colorado, the CCPA rules, Illinois and New York City all start there. A chatbot that answers
  product questions is generally outside them.
- **Human review changes the result.** The CCPA rules do not reach a decision in which a person who understands the output reviews it and has authority
  to change it. Colorado's test is wider: the technology only needs to be more than a minor factor that affects the outcome.

## What started on January 1, 2027

The act, the bill and the rules were read again that day: none has a later date, and a search found no delay.

- **Colorado SB 26-189**, for decisions made on or after that day. The Attorney General's [rules][corules] (4 CCR 904-6) take effect on
  January 14, 2027.
- **New York's RAISE Act.** The state [says][digit] that large developers must register by that day.
- **The CCPA rules on automated decisions**, for businesses that already use the technology; later users must comply from their first use. The related
  risk assessment is different: it has been due before any new use since [January 1, 2026][ccpaeff], and uses that began earlier have until
  December 31, 2027.
- **Two more parts of SB 942**, which are not in the register. A platform that hosts GenAI systems for download may not knowingly offer one that lacks
  the required disclosures (section 22757.3.2), and large online platforms must show provenance data (section 22757.3.1).
- **Colorado's chatbot act**, [HB 26-1263][cochat], which is not in the register either. It covers public services that mainly simulate human
  conversation. It excludes, among others, customer service tools and tools for business operations.

## Laws under challenge

- **Colorado.** On April 27, 2026, a federal court ordered the Attorney General not to enforce SB 24-205, or a law replacing it in that session, for
  violations up to 14 days after a ruling on a preliminary injunction (case 1:26-cv-01515, document 24). xAI dismissed its case on December 18, 2026, without prejudice
  (document 31). On December 23 the Justice Department [announced][doj] that it had dismissed its own complaint, also "without prejudice to future
  litigation". No official text found says whether the order still holds, and that order is the only reason why the register marks the law as challenged.
  According to a [law firm's summary][agpause], the Attorney General wrote on December 11, 2026 that the office will not enforce the act during
  the first three months after the effective date. The [letter][agletter] itself could not be read, and sources disagree on the day the three months
  start. The duties started on January 1, 2027 all the same.
- **California AB 2013.** xAI is also challenging this law. The Ninth Circuit heard X.AI LLC v. Bonta (26-1591) on November 18, 2026, according to the
  court's [list of hearings][ca9]. No decision was found, and the duty still applies.

## The federal order

[Executive Order 14365][eo] of December 11, 2025 gives instructions to federal agencies:

- the Attorney General creates a task force to challenge state AI laws; it was [set up][agmemo] on January 9, 2026;
- the Secretary of Commerce lists the state laws that conflict with the order's policy, and sets conditions on some broadband funds;
- the Federal Communications Commission and the Federal Trade Commission consider steps that could preempt some state laws;
- White House advisers draft a bill that would preempt conflicting state laws.

**What it does not do.** It does not repeal, suspend or preempt any state law, and it gives companies no exemption or defense. Only a court, Congress
or a valid federal rule could do that, and no federal preemption statute was found. The order has no entry in the register because it binds agencies,
not companies.

## The obligations

<!-- register:start -->

| Rule | Who | When it applies | What it asks | Status |
|---|---|---|---|---|
| [Colorado SB 26-189, C.R.S. 6-1-1704(1)-(2)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | deployer | Doing business in Colorado and using technology that materially influences a decision about a person in education, jobs, housing, finance, insurance, health care or essential government services; HIPAA covered entities (except for jobs) and regulated insurers are mostly exempt | Before using the technology in such a decision, give the person a clear and conspicuous notice of its use, with instructions to get more information; a prominent public notice at the points of interaction is enough. | In force since 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1704(3)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | deployer | The same Colorado uses, when the decision ends in an adverse outcome for the person | Within 30 days of the decision, describe in plain language the decision and the role the technology played, how to request more information about it and its data, and the person's rights. | In force since 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1705(1)(a)(I)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | deployer | The same Colorado uses, when the decision ends in an adverse outcome for the person | On request, give instructions to obtain the personal data used in the decision and to correct data that is factually incorrect or materially inaccurate. State rules, from 2027-01-14, require providing or correcting the data within 45 days, which can be extended once by 45. Opinions, predictions and scores need not be corrected. | In force since 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1705(1)(a)(II)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | deployer | The same Colorado uses, when the decision ends in an adverse outcome for the person | On request, offer meaningful human review and reconsideration of the decision, to the extent commercially reasonable, by a trained person with authority to change it. | In force since 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1703](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | deployer | Doing business in Colorado and using technology that materially influences a decision about a person in education, jobs, housing, finance, insurance, health care or essential government services; HIPAA covered entities (except for jobs) and regulated insurers are mostly exempt | Keep, for at least three years after each decision, the records reasonably necessary to show compliance. | In force since 2027-01-01, challenged |
| [Colorado SB 26-189, C.R.S. 6-1-1702(1)](https://leg.colorado.gov/laws/session-laws/SB26-189/131/download) | developer | Doing business in Colorado and making or selling technology that is marketed, configured, contracted or licensed to materially influence such decisions; systems made only for internal use are excluded | Give each deployer understandable documentation: intended and known harmful uses, categories of training data, known limitations, and instructions for use, monitoring and human review. | In force since 2027-01-01, challenged |
| [California SB 53, Bus. and Prof. Code 22757.12(a)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | GPAI provider | Developers of a model trained with more than 10^26 operations and, with affiliates, more than 500 million dollars of revenue in the prior year | Write, implement, comply with and publish a frontier AI framework that describes how the company assesses and mitigates catastrophic risks. | In force since 2026-01-01 |
| [California SB 53, Bus. and Prof. Code 22757.12(c)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | GPAI provider | Any developer of a model trained with more than 10^26 operations, before or when it deploys a new or substantially modified one; large developers must add risk summaries | Publish a transparency report with the model's release date, languages, output types, intended uses and restrictions, and a way to contact the developer. | In force since 2026-01-01 |
| [California SB 53, Bus. and Prof. Code 22757.13(c)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | GPAI provider | Any developer of a model trained with more than 10^26 operations | Report a critical safety incident to the Office of Emergency Services within 15 days of discovering it, and to an appropriate authority within 24 hours if it poses an imminent risk of death or serious physical injury. | In force since 2026-01-01 |
| [California AB 2013, Civil Code 3111](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | developer | Making, or substantially modifying (including by fine-tuning), a GenAI system released since 2022-01-01 and offered to the public in California, paid or free; three narrow exemptions, such as security-only systems | Post on the developer's website documentation about the data used to train the system, including a high-level summary of the datasets, before the system or a substantial modification is made available. | In force since 2026-01-01, challenged |
| [California SB 942, Bus. and Prof. Code 22757.2](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | provider | Producing a GenAI system that is publicly accessible in California, with no user threshold since 2026-09-30; game-only services are exempt, and mainly assistive systems until 2029 | Offer a free tool that lets a user assess whether image, video or audio content was created or altered by the provider's system; a compliant third-party tool is allowed. | In force since 2026-08-02 |
| [California SB 942, Bus. and Prof. Code 22757.3(a)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | provider | Producing a GenAI system that is publicly accessible in California, with no user threshold since 2026-09-30; game-only services are exempt, and mainly assistive systems until 2029 | Where technically feasible, embed in generated or altered image, video and audio content a hidden disclosure of the provider, the system and its version, the time and date, and a unique identifier. | In force since 2026-08-02 |
| [California SB 942, Bus. and Prof. Code 22757.3(b)](https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip) | provider | Producing a GenAI system that is publicly accessible in California, with no user threshold since 2026-09-30; game-only services are exempt, and mainly assistive systems until 2029; applies when the system is licensed to others | Notify each licensee of its obligations when licensing the system and, on learning that a licensee's changes broke compliance, end the license or send it a notice of noncompliance within 72 hours. | In force since 2026-08-02 |
| [California CCPA rules, 11 CCR 7220](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) | deployer | A business under the CCPA (by revenue or data volume) that uses technology to replace, or substantially replace, human decisions on finance, housing, education, jobs or health care | Before using the technology for such a decision, give consumers a prominent notice of its specific purpose, how it works, and their rights to opt out and to access information. | In force since 2027-01-01 |
| [California CCPA rules, 11 CCR 7221](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) | deployer | A business under the CCPA (by revenue or data volume) that uses technology to replace, or substantially replace, human decisions on finance, housing, education, jobs or health care | Let consumers opt out of the technology for such decisions, unless an exception applies, such as an appeal to a human reviewer with authority to overturn the decision. | In force since 2027-01-01 |
| [California CCPA rules, 11 CCR 7222](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) | deployer | A business under the CCPA (by revenue or data volume) that uses technology to replace, or substantially replace, human decisions on finance, housing, education, jobs or health care | On a consumer's request, explain in plain language why the technology was used, its logic, and how its output was used in the decision. | In force since 2027-01-01 |
| [California CCPA rules, 11 CCR 7150 and 7155](https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf) | deployer | A business under the CCPA (by revenue or data volume) that uses technology to replace, or substantially replace, human decisions on finance, housing, education, jobs or health care; uses that began before 2026 have until 2027-12-31 | Conduct and document a risk assessment before using the technology for such a decision, review it at least every three years, and update it within 45 days of a material change. | In force since 2026-01-01 |
| [Texas TRAIGA (HB 149), Bus. and Com. Code 552.052, 552.055, 552.057](https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm) | developer, deployer | Any person who does business in Texas, makes a product used by its residents, or develops or deploys an AI system there; no size exemption | Do not develop or deploy AI that intentionally aims to incite self-harm, harm to others or crime, or whose sole intent is to impair constitutional rights, nor develop or distribute AI made solely for child sexual abuse material or unlawful sexual deepfakes, or that intentionally imitates a child in sexual chats. | In force since 2026-01-01 |
| [Texas TRAIGA (HB 149), Bus. and Com. Code 552.056](https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm) | developer, deployer | Any person who does business in Texas, makes a product used by its residents, or develops or deploys an AI system there; no size exemption; special rules for insurers and federally insured banks | Do not develop or deploy an AI system with the intent to unlawfully discriminate against a protected class; a disparate impact alone does not prove that intent. | In force since 2026-01-01 |
| [Texas TRAIGA (HB 149), Bus. and Com. Code 552.051](https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm) | deployer | Only state and local government agencies whose AI interacts with consumers, and providers of health care services or treatment that use AI in relation to them | Tell the consumer, clearly and in plain language, that they are interacting with an AI system: before or at the interaction or, in health care, no later than the first service, except in an emergency. | In force since 2026-01-01 |
| [Illinois HB 3773 (P.A. 103-0804), 775 ILCS 5/2-102(L)(2)](https://www.ilga.gov/documents/legislation/publicacts/103/103-0804.htm) | deployer | Employing one or more people in Illinois for 20 or more weeks in a year and using AI in recruitment, hiring, promotion, discipline, discharge or other terms of employment | Give employees notice that the employer is using AI for those employment purposes. | In force since 2026-01-01 |
| [Illinois HB 3773 (P.A. 103-0804), 775 ILCS 5/2-102(L)(1)](https://www.ilga.gov/documents/legislation/publicacts/103/103-0804.htm) | deployer | Employing one or more people in Illinois for 20 or more weeks in a year and using AI in recruitment, hiring, promotion, discipline, discharge or other terms of employment | Do not use AI that has the effect of subjecting employees to discrimination on the basis of protected classes, or use zip codes as a proxy for them. | In force since 2026-01-01 |
| [Illinois proposed rules on AI in employment, 56 Ill. Adm. Code 2520 (50 Ill. Reg. 16982)](https://dceo.illinois.gov/content/dam/soi/en/web/dceo/smallbizassistance/regulatoryalert/documents/regulatoryalert.pdf) | deployer | Employers in Illinois that use AI in covered employment decisions, if the Department of Human Rights adopts the rules as proposed | As proposed, notify applicants in job postings, and employees every year and within 30 days of a substantial change, and keep records of notices and AI use for three years. | Proposed, **unverified** |
| [Utah Code Chapter 13-77, 13-77-103(1)](https://le.utah.gov/xcode/Title13/Chapter77/C13-77-S103_2025050720250507.html) | deployer | A supplier that uses generative AI to interact with a person in connection with a consumer transaction, when the person clearly asks whether it is AI or a human | Disclose that the person is interacting with generative AI and not a human. | In force since 2025-05-07 |
| [Utah Code Chapter 13-77, 13-77-103(2)-(3)](https://le.utah.gov/xcode/Title13/Chapter77/C13-77-S103_2025050720250507.html) | deployer | People in occupations licensed or certified through Utah's Department of Commerce, when generative AI handles sensitive data or gives advice for significant personal decisions, such as financial, legal or medical ones | Prominently disclose the use of generative AI: verbally at the start of a verbal interaction, and in writing before a written one. | In force since 2025-05-07 |
| [New York City Local Law 144, Admin. Code 20-871(a)](https://legistar.council.nyc.gov/LegislationDetail.aspx?ID=4344524&GUID=B051915D-A9AC-451E-81F8-6596032FA3F9&Options=ID%7CText%7C&Search=) | deployer | Employers and employment agencies that use a tool to substantially assist or replace discretion when they screen candidates or employees for promotion in New York City | Do not use the tool unless an independent bias audit was done within the past year and a summary of its results is public on the employer's or agency's website. | In force since 2023-01-01 |
| [New York City Local Law 144, Admin. Code 20-871(b)](https://legistar.council.nyc.gov/LegislationDetail.aspx?ID=4344524&GUID=B051915D-A9AC-451E-81F8-6596032FA3F9&Options=ID%7CText%7C&Search=) | deployer | Employers and employment agencies that use a tool to substantially assist or replace discretion when they screen candidates or employees for promotion in New York City; for people who live in the city | At least 10 business days before using the tool, notify the candidate or employee of its use and of the job qualifications and characteristics it will assess, and let candidates request an alternative process or accommodation. | In force since 2023-01-01 |
| [New York RAISE Act, Gen. Bus. Law 1421(1)](https://legislation.nysenate.gov/pdf/bills/2025/S8828) | GPAI provider | Developers of a model trained with more than 10^26 operations and, with affiliates, more than 500 million dollars of revenue in the prior year; models developed, deployed or operating in New York | Write, implement, comply with and publish a frontier AI framework that describes in detail how the company handles catastrophic risks. | In force since 2027-01-01 |
| [New York RAISE Act, Gen. Bus. Law 1421(3)](https://legislation.nysenate.gov/pdf/bills/2025/S8828) | GPAI provider | Any developer of a model trained with more than 10^26 operations that is developed, deployed or operating in New York, before or when it deploys a new or substantially modified one; large developers must add risk summaries | Publish a transparency report with the model's release date, languages, output types, intended uses and restrictions, and a way to contact the developer. | In force since 2027-01-01 |
| [New York RAISE Act, Gen. Bus. Law 1422(3)](https://legislation.nysenate.gov/pdf/bills/2025/S8828) | GPAI provider | Any developer of a model trained with more than 10^26 operations that is developed, deployed or operating in New York; accredited universities doing research are exempt | Report a critical safety incident to the state's office within 72 hours of determining, or reasonably believing, that it occurred, and to an appropriate authority within 24 hours if it poses an imminent risk of death or serious physical injury. | In force since 2027-01-01 |
| [New York RAISE Act, Gen. Bus. Law 1428](https://legislation.nysenate.gov/pdf/bills/2025/S8828) | GPAI provider | Developers of a model trained with more than 10^26 operations and, with affiliates, more than 500 million dollars of revenue in the prior year; models developed, deployed or operating in New York | File a disclosure statement with the state's office, renew it every two years or on a material change, and pay the assessed share of the office's costs. | In force since 2027-01-01 |

<!-- register:end -->

## Limitations

- **Colorado and AB 2013 can change quickly.** Their entries have the shortest review dates.
- **Illinois's rules are only proposed.** Their details come from a [state agency's summary][ilrules], not from the Illinois Register, so that entry is
  marked unverified. Comments close on February 1, 2027.
- **California's texts** come from the Legislature's own [data files][ca], because its website refused automated reading. The link downloads a large
  file.
- **SB 942's reach is an open question** for a company that builds an application on another provider's model: the law speaks of whoever "creates,
  codes, or otherwise produces" the system.
- **The two Colorado court documents** were read as copies in a public archive of court filings, not on the court's site.
- **Smaller duties were left out of the register,** such as notices of updates by Colorado developers, whistleblower protection under SB 53, and the
  reports on internal use of frontier models. Other states' laws, and laws on chatbots, deepfakes or biometrics, were not reviewed.
- **"None" and "not found"** rest on the texts read and on searches of official sites, not on a complete reading of every law or docket.

[co]: https://leg.colorado.gov/laws/session-laws/SB26-189/131/download
[corules]: https://www.coloradosos.gov/CCR/eDocketDetails.do?trackingNum=2026-00360
[cochat]: https://leg.colorado.gov/bills/hb26-1263
[ca]: https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip
[agpause]: https://natlawreview.com/article/colorado-ai-rules-take-effect-january-14-2027-amid-ag-concerns
[agletter]: https://coag.gov/app/uploads/2026/12/2026.12.11-ADMT-Chatbot-Cover-Letter_.pdf
[ca9]: https://www.ca9.uscourts.gov/media/video/
[ccpa]: https://cppa.ca.gov/regulations/pdf/ccpa_updates_cyber_risk_admt_appr_text.pdf
[ccpaeff]: https://cppa.ca.gov/regulations/ccpa_updates.html
[tx]: https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm
[il]: https://www.ilga.gov/documents/legislation/publicacts/103/103-0804.htm
[ilrules]: https://dceo.illinois.gov/content/dam/soi/en/web/dceo/smallbizassistance/regulatoryalert/documents/regulatoryalert.pdf
[ut]: https://le.utah.gov/xcode/Title13/Chapter77/C13-77-S103_2025050720250507.html
[ut4]: https://le.utah.gov/xcode/Title13/Chapter77/C13-77-S104_2025050720250507.html
[ut5]: https://le.utah.gov/xcode/Title13/Chapter77/C13-77-S105_2025050720250507.html
[nyc]: https://legistar.council.nyc.gov/LegislationDetail.aspx?ID=4344524&GUID=B051915D-A9AC-451E-81F8-6596032FA3F9&Options=ID%7CText%7C&Search=
[dcwp]: https://www.nyc.gov/site/dca/about/automated-employment-decision-tools.page
[ny]: https://legislation.nysenate.gov/pdf/bills/2025/S8828
[digit]: https://www.dfs.ny.gov/digit
[eo]: https://www.federalregister.gov/documents/full_text/text/2025/12/16/2025-23092.txt
[agmemo]: https://www.justice.gov/ag/media/1422986/dl
[doj]: https://www.justice.gov/opa/pr/justice-department-secures-relief-colorados-algorithmic-discrimination-law
