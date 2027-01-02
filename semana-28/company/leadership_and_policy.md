# Leadership, roles and AI policy

> **Not legal advice, and not a certification.** Sample Distribution Co. is an invented company. Nothing here shows conformity with ISO/IEC 42001.
> The dates, figures and approvals are examples, and nobody signed them.

**Version:** 1.0, approved by the general manager on 2027-02-01. **Owner:** AIMS coordinator. **Next review:** 2028-02-01, or after a serious incident.
The column "What shows it" is a record that the coordinator keeps up to date, and it is not part of the approved text.

## What top management commits to (5.1)

The general manager started the project on 2027-01-11. A commitment counts when it leaves a trace, so each one names its own.

| Commitment | What shows it |
|---|---|
| AI follows the aims of the company, not the reverse | The aims are in the [context](context_and_scope.md), and each goal comes from a need or a risk |
| There are people, time and money | 1,015 hours and 20,000 USD for 2027, in the [resources](risks_and_goals.md#resources-71) |
| AI rules are part of normal work | The approval form is a step of purchasing and of opening accounts |
| Leaders follow the same rules | The three members of top management did the training on the policy first, on 2027-02-02 |
| Results are looked at, and decisions follow | Two reviews a year, with [minutes](management_review.md) |
| Somebody can say stop | The system owner and the operator can switch off a tool without asking first |
| Bad news is welcome | Nobody is punished for reporting a problem. The general manager told it to the whole company on 2027-02-02 |

## Who answers for what (5.3)

| Role | Who, by position | Answers for | Reports to |
|---|---|---|---|
| **Top management** | General manager, with the operations director and the finance director | Policy, accepted level of risk, resources, review. Only the general manager accepts a high risk | – |
| **AIMS coordinator** | Quality and compliance manager | That the system meets what the company set for it. **Tells top management how it works, in writing, every three months** | General manager |
| **System owner,** one for each tool | For LegacyBridge, the purchasing manager. The others are in the inventory | Purpose, forbidden uses, assessment, and the decision to go ahead or to stop | Operations director |
| **Privacy lead** | Compliance specialist | Which data is connected, how long it is kept, notices | General manager, for privacy matters |
| **Operator** | IT manager and two people of the team | Inventory, alarms, switch, logs, incidents | Operations director |
| **People manager** | People manager | Training and its records | General manager |
| **Head of the audit program** | Finance controller, who has no other part in the AIMS | [Program](audit_program.md), choice of the auditor, results | General manager, directly |
| **Builder** | An outside company, under contract | Tests, security fixes and the model card of LegacyBridge | The system owner |

- **The builder never signs the decision to go ahead alone.** For LegacyBridge the purchasing manager signs, and the general manager signs with them because one harm stays high.
- The purchasing manager owns the system and can also approve orders. That is why no order that they request can be approved by them.

## The AI policy (5.2)

**It covers all the AI used for company work, by everybody, in every office.** It starts from the [policy for LegacyBridge](../../semana-26/governance/ai_policy.md) and extends it.

**We commit to:**

1. **People decide.** AI informs and proposes. No tool decides alone about a person, a payment or a purchase order.
2. **We say that it is AI.** Employees know when they use it. Customers know when a text that they receive was written by it with no review.
3. **Only approved tools.** If it is not on the inventory, we do not use it for work. Anybody can ask for a tool, and gets an answer in 10 working days.
4. **Only the data that the tool needs.** Each source is reviewed before it is connected.
5. **We do not claim what we did not measure,** not to customers and not to ourselves.
6. **We can stop any tool,** and we try the switch.
7. **We listen.** Employees, suppliers and customers can report a problem, and get a reply in 10 working days.
8. **The time saved is not a reason to cut jobs.** In 2027 no job ends because of LegacyBridge. The time goes to supplier calls and stock counts.
9. **We follow the law, and we improve.** We set goals with figures, look at them twice a year, and correct what fails.

**Nobody may** use any AI tool to hire, evaluate, watch or dismiss people, or for the other [forbidden uses](../../semana-26/governance/forbidden_uses.md) about people. The rest
of that list, such as answering customers or ranking suppliers, applies to LegacyBridge.

**Where to raise a concern:** to the owner of the tool, to the privacy lead, or on the anonymous form of the people team. Suppliers and customers have a contact on the website.

**Who gets it:** every employee reads it and accepts it. It is on the internal site and is sent to customers and suppliers who ask.

## How it fits the other policies (A.2.3)

The AIMS coordinator compared the AI policy with the other four between 2027-01-18 and 2027-01-22, together with the owner of each one.

| Policy | Where they touch | Which one rules | Result |
|---|---|---|---|
| **Security** (IT manager) | Accounts, second sign-in step, logs, incidents | Security, for access. The AI policy adds the switch | They fit. The security policy now names AI tools as systems to protect |
| **Privacy** (privacy lead) | Data that is connected, notices, how long it is kept | Privacy, always | They fit. An impact assessment of AI is done together with the privacy one |
| **Purchasing** (purchasing manager) | New tools, suppliers, approval of orders | The stricter of the two | **One contradiction, resolved below** |
| **People** (people manager) | Hiring, evaluation, training, discipline | People. The AI policy adds what AI may not do | They fit. Reporting a problem in good faith is never a fault |

**The contradiction.** The purchasing policy let a buyer approve their own order up to 2,500 USD. The AI policy says that whoever requests an order proposed by AI cannot approve it. LegacyBridge
works that way too: [only a person other than the requester can approve](../../semana-26/results/impact_assessment.md). A buyer with a small order would have had two opposite rules.

| | |
|---|---|
| Found | 2027-01-20, in the comparison |
| Options | Exempt small orders from the AI policy; or remove the permission for orders that AI proposed |
| Decision | The second one. A wrong figure can repeat in many small orders, and nobody would see the sum |
| Change | The purchasing policy now says: "An order proposed by an AI tool needs the approval of a second person, whatever its amount." Orders written by a person keep the old rule |
| Approved | By the general manager on 2027-02-01, on the same day as the AI policy |

**For the future:** whoever changes one of the five policies asks the AIMS coordinator to compare it with the others first. If two disagree,
the stricter one rules until the general manager decides.
