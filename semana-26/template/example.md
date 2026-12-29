# Impact assessment of an invented system

**Everything here is invented.** The shop, the system, the people and the figures do not exist. It shows how the [blank form](README.md) looks when it is
filled.

> **Not legal advice, and not a certification.**

## The assessment

<!-- register:start -->

**System:** Reply Helper - an invented example. **Assessed on:** 2026-12-28.

### Its scope (6.2)

- It covers the first version, in one invented garden shop. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### What the system is (6.3.1)

- It drafts answers to the emails of customers. It takes an email and the shop's help pages, and gives back a draft. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### What the system can do (6.3.2)

- It writes a draft. It cannot send it, and it does not learn from use. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### What the system is for (6.3.3)

- Customers wait two days for an answer today. The shop wants it to be one. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### Uses that are intended (6.3.4)

- Three employees use it to answer questions about orders and plants. One of them reads every draft before sending it. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### Uses that are not intended (6.3.5)

- **Missing:** A written list. The shop has not said yet what the system must not be used for.

### The data (6.4.2)

- It reads the customer's email, which has a name and sometimes an address. The drafts are deleted after 30 days. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### The quality of the data (6.4.3)

- **Missing:** Whether the help pages are up to date. Nobody has read them all this year.

### The algorithms in use (6.5.2)

- It looks for the help pages that fit the email, and the model writes the draft with them. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### How the algorithms were developed (6.5.3)

- It was tried on 50 old emails: 44 drafts needed no change. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### The models in use (6.5.4)

- One commercial model, bought as a service. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### How the models were developed (6.5.5)

- **Missing:** How its maker trained it. The shop has not asked.

### Places and languages (6.6.1)

- One shop in the United States, in English only. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### How complex the environment is, and its limits (6.6.2)

- Three employees sign in with the account of the shop's mailbox. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md))

### Who is affected

- **Directly:** Customers who write to the shop; Employees who answer the emails.
- **Others:** The owner of the shop.

### Benefits (3)

| Who | Benefit | What shows it | What was not measured |
|---|---|---|---|
| Customers who write to the shop | They get an answer sooner. | – | The time to answer, before and after. |
| Employees who answer the emails | They write less of what they have written many times. | [semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md) | – |
| The owner of the shop | The same team can answer more emails. | – | All of it. It is an expectation. |

### Harms (4): 1 high, 2 medium, 1 low

| Who | What could go wrong | Where it comes from | Level | Likelihood | Impact | Why | Rules |
|---|---|---|---|---|---|---|---|
| Employees who answer the emails | The shop needs fewer hours of work, and one of them loses income. | Intended use | **high** | medium | high | One employee fears it. The owner promised in writing to keep everybody's hours, but only for the first year. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md)) | – |
| Customers who write to the shop | They get a promise that the shop will not keep, such as a refund. | Failure | medium | medium | medium | 1 of 50 drafts in the test promised a refund that the shop does not offer. An employee reads each draft, but can miss it. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md)) | nist-genai-confabulation |
| Employees who answer the emails | The number of drafts that each one sends is used to compare them. | Misuse | medium | low | high | The three employees sign in with one account, so the system cannot tell them apart. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md)) | – |
| Customers who write to the shop | They get an answer that sounds cold after a bad experience. | Failure | low | medium | low | 5 of 50 drafts needed a correction. The test did not count how many because of their tone. ([semana-26/template/example_evidence.md](../../semana-26/template/example_evidence.md)) | – |

### Treatment (4): what would be left is 1 high, 1 medium, 2 low

| What could go wrong | Today | What to do | How | Who | When | What would be left |
|---|---|---|---|---|---|---|
| The shop needs fewer hours of work, and one of them loses income. | **high** | Share | The owner tells the employees before the end of the first year what will happen next, and listens to them first. | System owner | In use | **high** |
| The number of drafts that each one sends is used to compare them. | medium | Avoid | Forbid it in writing, and keep no count by person if each one gets an account. | System owner | Before first use | medium |
| They get a promise that the shop will not keep, such as a refund. | medium | Reduce | Mark in color any draft with a refund, a price or a date, and keep any promise that was sent by mistake. | Builder | Before first use | low |
| They get an answer that sounds cold after a bad experience. | low | Accept | Leave it. An employee can change the tone of any draft. | System owner | In use | low |

### Decision: proposed, not signed

Go ahead for three months, once the mark on refunds works and the list of forbidden uses is written. Look at it again before the end of the first year.

Harms that would stay high, which whoever signs has to accept by name:

- The shop needs fewer hours of work, and one of them loses income.

<!-- register:end -->
