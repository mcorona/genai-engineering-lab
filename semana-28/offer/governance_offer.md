# The governance part of the AI Opportunity & Risk Assessment

> **Not legal advice, and not a certification.** This work prepares a company and its counsel. It does not say that the company meets a law or conforms to ISO/IEC 42001.

**For whom:** a company that uses or buys an AI system and has to answer three questions: which rules reach us, who can be harmed, and who answers for it.

**What it adds:** the [assessment](../../semana-16/oferta.md) looks at the data and finds where AI can help. This part looks at the AI system and at the people around it.
It covers **one AI system at a time.**

## What you get

Each deliverable has an example made by the lab. The examples use synthetic data, an invented company or public documents. None comes from a client.

| # | Deliverable | The question that it answers | Example |
|---|---|---|---|
| 1 | The rules that may reach you | Which laws and frameworks apply, and since when? | [Questionnaire](../../semana-25/questionnaire/questionnaire.md), [map on one page](../../semana-25/map/regulatory_map.md) and [one system classified](../../semana-25/results/legacybridge_classification.md) |
| 2 | Impact assessment | Who can be harmed, how badly, and what do we do about it? | [Assessment](../../semana-26/results/impact_assessment.md) and [blank form](../../semana-26/template/README.md) |
| 3 | Status of the 38 controls of ISO/IEC 42001 | What do we have, and what is missing? | [Statement](../../semana-26/results/statement_of_applicability.md) |
| 4 | Four short documents, as drafts | What do we allow, who decides, who learns what, and how do we stop it? | [Policy](../../semana-26/governance/ai_policy.md), [forbidden uses](../../semana-26/governance/forbidden_uses.md), [training](../../semana-26/governance/literacy_plan.md) and [incidents](../../semana-26/governance/incident_procedure.md) |
| 5 | Review of your AI suppliers | What do their terms promise, and what must the contract say? | [Blank checklist](../../semana-27/checklist/blank.md) and [four providers reviewed](../../semana-27/results/providers.md) |
| 6 | Tests of fairness and of dangerous requests | Does it treat equals the same, and does it refuse what it should? | [Fairness](../../semana-27/results/fairness_live.md), [dangerous requests](../../semana-27/results/dangerous_live.md) and [the fixes](../../semana-27/results/fixes_live.md) |
| 7 | Plan of what to do first | What goes first, who does it, and what needs counsel? | [What to close first](../../semana-25/results/evidence_crosswalk.md#what-to-close-first) |

## What it does not include

- **Legal advice.** Your counsel decides which laws apply and signs off on the answers.
- **A certificate.** An independent certification body gives it, and it is better to choose an accredited one. Whoever prepares a company should not be the one who certifies it.
- **The management system itself.** Its scope, goals, internal audit and review by management are work of your company over months. We can help, as a separate project.
- **Fixing the system.** The plan says what to fix. Building the fix is a separate project.

## What you provide

- **A sponsor** who can decide, and who signs the impact assessment.
- **One hour each** with whoever owns the system, privacy, purchasing and a few of the people who use it.
- **Documents:** what the system does, its data, the contracts of its suppliers and the policies that you already have.
- **A test environment** with no real personal data, for deliverable 6. The cost of the model in those tests is agreed before they run.

## What the lab learned by doing it on its own system

- The impact assessment found [three defects](../../semana-26/results/defects.md) that the tests had not seen. For example, the person who approved an order could not see it.
- The fairness test found that the agent chose between two equal suppliers and invented a profit margin. After new rules, it did neither in a
  [small test](../../semana-27/results/fixes_live.md).
- The proposed decision of the assessment was **not to go ahead with a real client yet.** An honest assessment can end that way.

## Price

Not set. The [published prices](../../README.md#work-with-me) cover the audit of the data, not this part. It is quoted for each system, after a first call.
