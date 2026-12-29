# Sources: the ISO standards, and what confirms each clause

Read on 2026-12-28. This page says what the week can and cannot claim about standards that are sold.

> **Not legal advice, and not a certification.** Nothing in this week says that LegacyBridge or the lab conforms to an ISO standard.

## The standards

| Standard | What it is | Can a company be certified? | Read here |
|---|---|---|---|
| ISO/IEC 42001:2023 | Requirements for an AI management system: policy, roles, risk, impact, audit and improvement, with 38 controls in Annex A | Yes, the organization. Not a system or a product | The [seller's preview](https://cdn.standards.iteh.ai/samples/81230/4c1911ebc9a641fcb6ee21aa09c28ad3/ISO-IEC-42001-2023.pdf): contents, definitions and clause 4 |
| ISO/IEC 42005:2025 | Guidance on assessing the impact of an AI system on people and society | No, it is guidance | The [seller's preview](https://cdn.standards.iteh.ai/samples/iso/iso-iec-42005-2025/08d7e571c9c3429d82aceca0b4746d01/iso-iec-42005-2025.pdf): contents |
| ISO/IEC 23894:2023 | Guidance on managing AI risk, on top of ISO 31000 | No, it is guidance | A [crosswalk](https://airc.nist.gov/documents/3/ai-2025-00109_revised_ISO_IEC_23894_Crosswalk_to_the_NIST_AI_RMF.pdf) by INCITS, hosted by NIST: clause numbers and titles |

No amendment or newer edition of the three was found, but ISO's own catalog blocks automated reading, so **it is still to be confirmed by hand at iso.org.**

## What confirms each clause

[references.json](../toolkit/references.json) lists every clause that the week can cite. The topics are written in our own words, because the texts are
protected by copyright.

| Basis | Clauses | How firm it is |
|---|---|---|
| Seller's preview | 42001, clauses 4 to 10; 42005, clauses 5 and 6 | Firm for the numbers and topics. The body of most clauses was not read |
| Crosswalk hosted by NIST | 23894, clauses 5 and 6 | Firm for the numbers and topics. NIST does not endorse the crosswalks that it hosts |
| [Crosswalk](https://airc.nist.gov/docs/NIST_AI_RMF_to_ISO_IEC_42001_Crosswalk.pdf) hosted by NIST | The 38 controls of 42001 | It cites the final draft and numbers them as Annex B, the guidance for the same controls. Two secondary lists ([one](https://gaicc.org/blog/iso-42001-annex-a-controls/), [two](https://mindsetcyber.com.au/iso-42001-controls-list/)) give the same numbers for Annex A of the published edition |

**What this limits:** a verdict on a control rests on its topic, not on its full wording. An auditor would work from the full text. The purchased
standard, which the program plan already includes, would remove this limit.

A full copy of ISO/IEC 42001 appeared in a web search, in a university's repository. It was not opened.

## ISO/IEC 42001 and the EU AI Act

- **ISO/IEC 42001 gives no presumption of conformity with the EU AI Act.** Only a harmonised standard cited in the Official Journal does (Article 40).
- **The first one is EN 18286:2026**, a quality management system for AI providers, cited by
  [Commission Implementing Decision (EU) 2026/2274](https://publications.europa.eu/resource/celex/32026D2274), in force since 14 October 2026. It is the only
  standard in that decision's annex.
- It matters to a **provider of a high-risk system**, whose quality system Article 17 requires. LegacyBridge is
  [not high-risk as it is used today](../../semana-25/results/legacybridge_classification.md), so neither standard is an obligation for it.
- **What a client should hear:** ISO/IEC 42001 is a way to organize the work and to show it to customers. It does not replace the EU AI Act.

## What an impact assessment is not

| Assessment | Who asks for it | For LegacyBridge |
|---|---|---|
| AI system impact assessment | ISO/IEC 42001, clauses 6.1.4 and 8.4; ISO/IEC 42005 gives the method | This week's work. Voluntary |
| Fundamental rights impact assessment | EU AI Act, Article 27 | Only in some high-risk uses. Not today |
| Data protection impact assessment | GDPR, Article 35 | Each client's own duty, when it applies. Week 27 |
| Risk assessment of California's privacy rules | CCPA regulations | Only for a business under the CCPA, in the cases they list. Week 27 |
