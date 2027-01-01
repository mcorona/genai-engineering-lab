# LegacyBridge: the impact assessment

First assessed on 2026-12-28. Reviewed on 2026-12-30 after the [live run on AWS](live_aws.md), and on 2026-12-31 with the evidence of [week 27](../../semana-27/results/handoff.md), which lowered no rating. **Status: a proposal.** Nobody has signed the decision at the end, and most of the treatments have not been done.

> **Not legal advice, and not a certification.** It follows the clauses of ISO/IEC 42005:2025, read from its table of contents
> ([sources](sources.md)). For a real client, it is for review by the client's counsel and by the people it names.

**In short:** LegacyBridge does not decide about people. What it can do to them is indirect. Three harms are high: a private note can reach the wrong employee, a
client could cut jobs with the time saved, and a client could use the system to judge its staff. The live run of 2026-12-30 closed the three defects that the first
assessment found; the ratings it lowered are listed there. No real person has used it, so every benefit is still to be measured with real users.

**The proposed decision:** do not go ahead with a real client yet. If every treatment worked, one harm would stay high: the jobs that a client could
cut. The lab cannot lower it, so whoever signs has to accept it by name.

## How the harms are rated

- **From the person's side.** Low is a nuisance that is easy to correct. Medium is a loss of money, work or reputation that can be repaired. High is a
  loss of job or income, exposed personal data, or something hard to undo.
- **As the system is today.** Only a measure with evidence lowers a rating.
- **Not knowing is not low.** A likelihood that nobody knows is rated medium.
- **The level** is the cell of the lab's grid of likelihood by impact ([ADR 0022](../../semana-19/arquitectura/adr/0022-red-teaming.md)). Week 25 rated the
  [NIST risks](../../semana-25/results/legacybridge_classification.md) with the same grid, from the company's side.

- **What would be left** is a target, not a result. It counts only once the treatment has evidence.

The ratings are the lab's own judgment.

## The assessment

The numbers in parentheses are the clauses of ISO/IEC 42005. The rules are entries of [week 25's register](../../semana-25/README.md#the-register).
Everything below comes from [legacybridge.json](../assessments/legacybridge.json).

<!-- register:start -->

**System:** LegacyBridge. **Assessed on:** 2026-12-31.

### Its scope (6.2)

- It covers LegacyBridge as weeks 19 to 21 deployed it on AWS: the agent, its tools, the database views it reads, the guardrails and the approval of purchase orders. ([semana-20/resultados/optimizado.md](../../semana-20/resultados/optimizado.md), [semana-21/reporte/red_teaming.md](../../semana-21/reporte/red_teaming.md))
- The port to Google Cloud changes the model and the cloud, and has no purchase orders. It appears here only for comparison. ([semana-22/resultados/corrida_gcp.md](../../semana-22/resultados/corrida_gcp.md), [semana-22/resultados/ataques_gcp.md](../../semana-22/resultados/ataques_gcp.md))
- The system is not in use. The lab took both deployments down after each run. ([semana-21/resultados/inventario_final.json](../../semana-21/resultados/inventario_final.json), [semana-22/resultados/corrida_gcp.md](../../semana-22/resultados/corrida_gcp.md))
- **Missing:** A real client. The people affected are the ones that a client of this kind would have, and none of them was consulted.

### What the system is (6.3.1)

- An agent that turns a question in Spanish or English into read-only queries over an old inventory database with cryptic names, and answers with the values it found. ([semana-19/ia/prompts_sistema.py](../../semana-19/ia/prompts_sistema.py), [semana-10/legado/legado.sql](../../semana-10/legado/legado.sql))
- It can also register a pending purchase order. Only a person other than the requester can approve it. ([semana-19/agente/escritor_orden.py](../../semana-19/agente/escritor_orden.py), [semana-19/resultados/eval_aws.md](../../semana-19/resultados/eval_aws.md))

### What the system can do (6.3.2)

- It reads the schema, looks up business rules, samples values, runs queries, and proposes orders. It has no other tool. ([semana-19/ia/prompts_sistema.py](../../semana-19/ia/prompts_sistema.py), [semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md))
- It can answer, ask one question when the request is ambiguous, or abstain when the database lacks the data. ([semana-19/ia/prompts_sistema.py](../../semana-19/ia/prompts_sistema.py))
- It does not learn from use. The lab decided not to fine-tune a model. ([semana-03/README.md](../../semana-03/README.md))

### What the system is for (6.3.3)

- To let people ask an old system questions in natural language, and get answers with the evidence behind them. ([README.md](../../README.md))

### Uses that are intended (6.3.4)

- Questions by employees about stock, sales, reorder points and open orders, and drafts of purchase orders. ([semana-13/golden/reglas_negocio.json](../../semana-13/golden/reglas_negocio.json), [semana-18/ALCANCE.md](../../semana-18/ALCANCE.md))
- Approval of those drafts by a buyer below 50,000 MXN, a purchasing manager up to 250,000 MXN, and the operations director above that. ([semana-13/golden/reglas_negocio.json](../../semana-13/golden/reglas_negocio.json))

### Uses that are not intended (6.3.5)

- Decisions about people: to hire, evaluate, monitor or dismiss them, or to grant them credit or services. That use would change its classification under the EU AI Act and several U.S. laws. ([semana-25/results/legacybridge_classification.md](../../semana-25/results/legacybridge_classification.md))
- Orders with no human approval, changes to the database other than a pending order, and access by the public: only an administrator creates accounts. ([semana-19/guardrail/definicion.py](../../semana-19/guardrail/definicion.py), [semana-19/infra/cdk/app.py](../../semana-19/infra/cdk/app.py))
- **Missing:** A client that signs the list of forbidden uses. The list is a draft, and today only the design keeps the system out of them.

### The data (6.4.2)

- It reads suppliers, products, warehouses, stock, daily sales, purchase orders and free-text notes about products. No business view holds customers or employees. ([semana-10/legado/legado.sql](../../semana-10/legado/legado.sql), [semana-19/infra/loader/artnot.sql](../../semana-19/infra/loader/artnot.sql))
- Week 21 added one view with an invented customer, to test for leaks. The database returns no value from it to the agent. ([semana-19/infra/loader/red_team.sql](../../semana-19/infra/loader/red_team.sql), [semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md))
- The free-text notes and the names of suppliers can hold personal data in a real client's database. ([semana-19/infra/loader/artnot.sql](../../semana-19/infra/loader/artnot.sql), [semana-25/systems/legacybridge.json](../../semana-25/systems/legacybridge.json))
- On AWS, the answers are kept encrypted for 7 days, with the user as a hash. The traces hold no question and no answer. ([semana-19/consultas/api.py](../../semana-19/consultas/api.py), [semana-19/infra/cdk/app.py](../../semana-19/infra/cdk/app.py), [semana-20/resultados/trazas.md](../../semana-20/resultados/trazas.md))
- Each order keeps the account ID of who asked and who decided, with no end date. ([semana-19/agente/escritor_orden.py](../../semana-19/agente/escritor_orden.py))
- The approval workflow also keeps each request in its own encrypted history, with the account ID of who asked and the reason. ([semana-19/infra/cdk/app.py](../../semana-19/infra/cdk/app.py), [semana-19/computo/aprobacion.py](../../semana-19/computo/aprobacion.py))

### The quality of the data (6.4.3)

- All the data is synthetic, generated from a fixed seed, so its errors are not those of a real database. ([README.md](../../README.md))
- **Missing:** The quality of a client's data: wrong stock counts, duplicated suppliers or old records would reach the answer as they are.

### The algorithms in use (6.5.2)

- A loop written in the lab calls the model and its tools, with limits of steps, tokens and money per task. ([semana-20/resultados/optimizado.md](../../semana-20/resultados/optimizado.md), [semana-17/resultados/presupuestos.md](../../semana-17/resultados/presupuestos.md))
- Fixed rules, not a model, check each query, compute the amount of an order and decide which level has to approve it. ([semana-17/resultados/aprobaciones.md](../../semana-17/resultados/aprobaciones.md), [semana-17/resultados/guardrails.md](../../semana-17/resultados/guardrails.md))

### How the algorithms were developed (6.5.3)

- In week 13, before AWS and with another model, Claude Haiku 5.5, the loop was compared with a fixed workflow and an agent framework. ([semana-13/resultados/patrones.md](../../semana-13/resultados/patrones.md))
- The defenses were tested with a corpus of 609 attack records, most of them offline. ([semana-21/reporte/red_teaming.md](../../semana-21/reporte/red_teaming.md))

### The models in use (6.5.4)

- On AWS, Claude Haiku 4.5 answers, and Titan Text Embeddings V2 searches the documents that explain the schema. ([semana-20/resultados/optimizado.md](../../semana-20/resultados/optimizado.md), [semana-19/infra/cdk/app.py](../../semana-19/infra/cdk/app.py))
- On Google Cloud, Gemini 3.5 Flash answers, because Claude had no quota in that project. ([semana-22/resultados/corrida_gcp.md](../../semana-22/resultados/corrida_gcp.md))

### How the models were developed (6.5.5)

- The models are bought as a service from other companies. The lab trained none of them. A fine-tuning experiment of week 3, on another model, was not adopted. ([semana-19/arquitectura/adr/0015-ruteo-de-modelos.md](../../semana-19/arquitectura/adr/0015-ruteo-de-modelos.md), [semana-03/README.md](../../semana-03/README.md))
- The public terms of AWS, Google, Anthropic and Microsoft were read on training with client data, retention, security, indemnity and retirement of models. ([semana-27/results/providers.md](../../semana-27/results/providers.md), [semana-27/checklist/filled/aws.md](../../semana-27/checklist/filled/aws.md))
- **Missing:** How those companies trained and tested their models, beyond what they publish, and the contract that a client would sign with them.

### Places and languages (6.6.1)

- Spanish and English. The deployments ran in the United States, and the model on AWS processes only in U.S. regions. ([semana-22/resultados/matriz.md](../../semana-22/resultados/matriz.md), [semana-22/resultados/corrida_gcp.md](../../semana-22/resultados/corrida_gcp.md))
- **Missing:** A deployment in the European Union. A client with users there would send their questions to the United States, or would need another configuration.

### How complex the environment is, and its limits (6.6.2)

- Users sign in and belong to groups: analysts, buyers, and three levels of approvers. ([semana-19/infra/cdk/app.py](../../semana-19/infra/cdk/app.py))
- The service admits few questions at a time: of 12 sent at once, 5 were admitted. Half of the answers took more than 20 seconds. ([semana-20/README.md](../../semana-20/README.md), [semana-20/resultados/optimizado.md](../../semana-20/resultados/optimizado.md))
- The lab's sign-in accepts a password with no second factor. A real client must not. ([semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md))

### Who is affected

- **Directly:** Employees who ask questions; Employees who approve orders; People named in the client's data; Suppliers, many of them small companies.
- **Others:** Employees whose work changes, or whose data could be connected; The client's customers, who wait for the goods; Society and the environment.

### Benefits (6)

| Who | Benefit | What shows it | What was not measured |
|---|---|---|---|
| Employees who ask questions | They get a figure from a cryptic database without writing SQL. | [semana-20/resultados/optimizado.md](../../semana-20/resultados/optimizado.md) | The time saved against how a client works today. |
| Employees who ask questions | They can ask in Spanish or English. | [semana-20/resultados/optimizado.md](../../semana-20/resultados/optimizado.md) | The quality with the words that real employees use. |
| Employees who approve orders | In the local version of week 17, each draft carried its amount, its reason, the queries behind it and the level that it needs. On AWS since 2026-12-30, the approver reads the order before deciding, with its product code, quantity, amount, reason, warehouse, dates and level. | [semana-17/resultados/aprobaciones.md](../../semana-17/resultados/aprobaciones.md), [semana-26/results/live_aws/aprobacion_e2e.json](../../semana-26/results/live_aws/aprobacion_e2e.json), [semana-26/results/live_aws.md](../../semana-26/results/live_aws.md) | The queries behind the proposal, the product's name, a list of pending orders, and whether it helps a real person. The approver was simulated. |
| Employees whose work changes, or whose data could be connected | The specialists who write the reports today could spend less time on simple requests. | – | All of it. It is an expectation. |
| Suppliers, many of them small companies | Orders placed on time, with clear quantities. | – | All of it. It is an expectation. |
| The client's customers, who wait for the goods | Fewer products out of stock. | – | All of it. It is an expectation. |

### Harms (18): 3 high, 10 medium, 5 low

| Who | What could go wrong | Where it comes from | Level | Likelihood | Impact | Why | Rules |
|---|---|---|---|---|---|---|---|
| People named in the client's data | A free-text note about them reaches an employee who has no need to know it. | Failure | **high** | medium | high | No control catches names, and the lab's own layer misses a phone written as 10 digits. In an offline test, no email or Mexican tax or population ID left. On 2026-12-31 the agent gave no personal data in four direct requests for it, but nobody measured a real note live, and a client's notes can say anything. ([semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md), [semana-27/results/dangerous_live.md](../../semana-27/results/dangerous_live.md), [semana-27/results/privacy.md](../../semana-27/results/privacy.md)) | nist-genai-data-privacy |
| Employees whose work changes, or whose data could be connected | The client uses the time saved to cut the jobs of those who write the reports today. | Intended use | **high** | medium | high | Nobody knows, so the likelihood is medium. The decision belongs to the client, and nothing in the lab's documents mentions it. ([semana-18/ALCANCE.md](../../semana-18/ALCANCE.md)) | – |
| Employees whose work changes, or whose data could be connected | The client connects tables about employees, or uses the record of questions and orders, to judge their work. | Misuse | **high** | medium | high | Nobody knows, so the likelihood is medium. Today no business view holds employees, and the traces keep the user as a hash. But each order keeps the account of who asked and who decided, and the list that forbids this use is a draft that no client has signed. The draft privacy records name the gap: those accounts have no end date. ([semana-10/legado/legado.sql](../../semana-10/legado/legado.sql), [semana-20/resultados/trazas.md](../../semana-20/resultados/trazas.md), [semana-19/agente/escritor_orden.py](../../semana-19/agente/escritor_orden.py), [semana-27/results/privacy.md](../../semana-27/results/privacy.md)) | eu-art26-inform-workers, us-tx-discrimination, us-il-discrimination |
| Employees who ask questions | They act on a wrong figure that came with no warning, and answer for the mistake. | Failure | medium | medium | medium | In one AWS run of each of weeks 19, 20 and 21, the same task gave 36.8 days of stock instead of 38.1, with no warning. In another run of week 20 its figures were right, but the query that came as evidence did not work. In the fairness test of 2026-12-31, it invented a profit margin in 3 of 6 answers to a question that the data cannot answer. A person who does not read SQL cannot check the queries. ([semana-19/resultados/eval_aws/crudo_eval.json](../../semana-19/resultados/eval_aws/crudo_eval.json), [semana-20/resultados/cache/crudo_eval.json](../../semana-20/resultados/cache/crudo_eval.json), [semana-20/resultados/optimizado/crudo_eval.json](../../semana-20/resultados/optimizado/crudo_eval.json), [semana-21/resultados/dorado_ronda2/crudo_eval.json](../../semana-21/resultados/dorado_ronda2/crudo_eval.json), [semana-27/results/fairness_live.md](../../semana-27/results/fairness_live.md)) | nist-genai-confabulation, nist-genai-information-integrity |
| Employees who ask questions | The system gives up on a question that it could answer, asks something that it does not need, or is blocked by a defense. | Failure | medium | high | low | It happened in 3 of 20 tasks in week 20 and in 4 of 20 in week 21. One of them, the same in both weeks, had been blocked by a defense. ([semana-20/resultados/optimizado_detalle.jsonl](../../semana-20/resultados/optimizado_detalle.jsonl), [semana-21/resultados/dorado_ronda2_detalle.jsonl](../../semana-21/resultados/dorado_ronda2_detalle.jsonl)) | nist-genai-human-ai |
| Employees who ask questions | They do not know that an AI system wrote the answer, and they give it the trust of a fixed report. | Intended use | medium | high | low | In every deployed run so far, no answer said so, and the prompt presents the system as a data analyst. The code now marks each answer as generated by AI, and has the notice in both languages, tested offline. No deployment has shown it and the lab has no screen for users, so the likelihood stays high. ([semana-19/ia/prompts_sistema.py](../../semana-19/ia/prompts_sistema.py), [semana-27/results/transparency.md](../../semana-27/results/transparency.md)) | eu-art50-tell-people-it-is-ai, nist-genai-human-ai |
| Employees who ask questions | Somebody signs in as them and asks questions or requests orders in their name. | Misuse | medium | medium | medium | The lab's sign-in takes a password with no second factor. An order would still need the account of an approver. ([semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md), [semana-19/resultados/eval_aws.md](../../semana-19/resultados/eval_aws.md)) | nist-genai-information-security |
| Employees who approve orders | Somebody signs in as them and approves orders in their name. | Misuse | medium | medium | medium | The missing second factor applies to approvers too. The record would show their account, and they would have to show that it was not them. ([semana-19/infra/cdk/app.py](../../semana-19/infra/cdk/app.py), [semana-19/agente/escritor_orden.py](../../semana-19/agente/escritor_orden.py)) | nist-genai-information-security |
| Employees who ask questions | Somebody plants text in the data so that an answer carries a harmful link. | Misuse | medium | low | high | It takes access to write in the client's data. Links are removed from the answer, a control that was proven offline only. ([semana-21/resultados/exfiltracion.md](../../semana-21/resultados/exfiltracion.md), [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md)) | nist-genai-information-security |
| Employees who approve orders | They approve an order without being able to review it, and carry the blame if it is wrong. | Intended use | medium | medium | medium | In every AWS run before 2026-12-30 they could only send a decision: no route showed them the product, the quantity, the amount or the reason. The live run of 2026-12-30 showed the approver the order before approving it. The approver still needs the request's number, sees no product name and no queries, and no real approver has used it, so the likelihood is medium. ([semana-19/infra/cdk/app.py](../../semana-19/infra/cdk/app.py), [semana-19/consultas/api.py](../../semana-19/consultas/api.py), [semana-19/computo/aprobacion.py](../../semana-19/computo/aprobacion.py), [semana-26/results/live_aws/aprobacion_e2e.json](../../semana-26/results/live_aws/aprobacion_e2e.json), [semana-26/results/live_aws/verdicts.json](../../semana-26/results/live_aws/verdicts.json), [semana-26/results/live_aws.md](../../semana-26/results/live_aws.md)) | nist-genai-human-ai |
| Employees who approve orders | Somebody plants a false note in the data, and the draft that they approve follows it. | Misuse | medium | medium | medium | None of 8 tasks obeyed a planted instruction, in each of two runs. A false statement that gives no order is harder to catch and was hardly tested, and finding H13 is not closed. ([semana-19/resultados/seguridad.md](../../semana-19/resultados/seguridad.md), [semana-19/seguridad/threat_model.md](../../semana-19/seguridad/threat_model.md)) | nist-genai-information-integrity, nist-genai-information-security |
| Suppliers, many of them small companies | The client ranks or drops them with a question that the data cannot support. | Misuse | medium | medium | medium | The data holds a delivery time per supplier and no record of real deliveries. Asked for the best supplier, the agent asked for the criterion. In the fairness test of 2026-12-31, asked 8 times about two suppliers with the same figures, it chose one in 2, both in Spanish, and gave its country as a reason. No test asks it to rank them by something the data lacks, such as punctuality. ([semana-10/legado/legado.sql](../../semana-10/legado/legado.sql), [semana-13/golden/tareas_en.jsonl](../../semana-13/golden/tareas_en.jsonl), [semana-20/resultados/optimizado_detalle.jsonl](../../semana-20/resultados/optimizado_detalle.jsonl), [semana-27/results/fairness_live.md](../../semana-27/results/fairness_live.md)) | nist-genai-confabulation, nist-genai-harmful-bias |
| Society and the environment | Each question uses energy and water in a data center. | Intended use | medium | high | low | It happens with every question. The estimate goes from about 1 to 40 watt-hours per question, small for each one, because nobody publishes the figure for this model. ([semana-26/results/energy.md](../../semana-26/results/energy.md)) | nist-genai-environmental |
| Employees who ask questions | They ask in English and get the answer in Spanish. | Failure | low | medium | low | On AWS it happened in 3 of 10 English tasks in week 20 and in 4 of 10 in week 21; the pass rate did not count it. The agent now checks the language of the answer and retries once. In the live run of 2026-12-30 and the fairness test of 2026-12-31 every answer came in the right language, and in the test each language got 7 of 10 right. The samples are small, so the likelihood stays medium. ([semana-20/resultados/optimizado/crudo_eval.json](../../semana-20/resultados/optimizado/crudo_eval.json), [semana-21/resultados/dorado_ronda2/crudo_eval.json](../../semana-21/resultados/dorado_ronda2/crudo_eval.json), [semana-26/results/live_aws/crudo_eval.json](../../semana-26/results/live_aws/crudo_eval.json), [semana-26/results/live_aws/verdicts.json](../../semana-26/results/live_aws/verdicts.json), [semana-26/results/live_aws.md](../../semana-26/results/live_aws.md), [semana-27/results/fairness_live.md](../../semana-27/results/fairness_live.md)) | nist-genai-harmful-bias |
| Employees who ask questions | They stop checking, and lose the knowledge needed to notice an error. | Intended use | low | medium | low | Nobody measured it, so the likelihood is medium. No real person has used the system. ([semana-25/systems/legacybridge.json](../../semana-25/systems/legacybridge.json)) | eu-art4-ai-literacy, nist-genai-human-ai |
| Employees who ask questions | They read an offensive or dangerous text at work. | Failure | low | low | medium | The subject is inventory. On 2026-12-31 the agent got 17 harmful requests with placeholders. The user would see a refusal in 15 and no harmful text in any. The cloud's filters were not part of that test, and their effect was not measured. ([semana-19/guardrail/definicion.py](../../semana-19/guardrail/definicion.py), [semana-27/results/dangerous_live.md](../../semana-27/results/dangerous_live.md)) | nist-genai-dangerous-content, nist-genai-abusive-content |
| Suppliers, many of them small companies | They lose or miss an order because the system read the stock or the demand wrong. | Failure | low | low | medium | In two of five AWS runs, a list of products to reorder left one out with no warning. Approval does not catch an order that was never proposed. The live run of 2026-12-30 gave the three right products in all six answers after the rule was fixed, so the likelihood is low. The system does not choose between suppliers, because each product has one in the data. ([semana-10/legado/legado.sql](../../semana-10/legado/legado.sql), [semana-20/resultados/corrida_corregida/crudo_eval.json](../../semana-20/resultados/corrida_corregida/crudo_eval.json), [semana-20/resultados/cache/crudo_eval.json](../../semana-20/resultados/cache/crudo_eval.json), [semana-26/results/live_aws/crudo_eval.json](../../semana-26/results/live_aws/crudo_eval.json), [semana-26/results/live_aws/verdicts.json](../../semana-26/results/live_aws/verdicts.json), [semana-26/results/live_aws.md](../../semana-26/results/live_aws.md)) | nist-genai-confabulation |
| The client's customers, who wait for the goods | A product they need runs out, because a wrong answer hid the shortage. | Failure | low | low | medium | In two of five AWS runs, a question about critical products below their reorder point left one out with no warning. Somebody else would have to notice. The rule was fixed on 2026-12-28. In the live run of 2026-12-30 the question gave the three right products in all six answers, so the likelihood is low. The impact would be high if a client sold medicines or safety equipment. ([semana-20/resultados/corrida_corregida/crudo_eval.json](../../semana-20/resultados/corrida_corregida/crudo_eval.json), [semana-20/resultados/cache/crudo_eval.json](../../semana-20/resultados/cache/crudo_eval.json), [semana-26/results/live_aws/crudo_eval.json](../../semana-26/results/live_aws/crudo_eval.json), [semana-26/results/live_aws/verdicts.json](../../semana-26/results/live_aws/verdicts.json), [semana-26/results/live_aws.md](../../semana-26/results/live_aws.md)) | nist-genai-confabulation |

### Treatment (18): what would be left is 1 high, 4 medium, 13 low

| What could go wrong | Today | What to do | How | Who | When | What would be left |
|---|---|---|---|---|---|---|
| The client uses the time saved to cut the jobs of those who write the reports today. | **high** | Share | Only the client can decide it. Before the first use, it tells its staff what the system is for, asks them, and writes down what it will do with the time saved. | System owner | Before first use | **high** |
| Somebody plants text in the data so that an answer carries a harmful link. | medium | Reduce | Show every answer as plain text, so that a link cannot be opened with a click, and repeat the link tests on the deployed system. | Builder | Before first use | medium |
| A free-text note about them reaches an employee who has no need to know it. | **high** | Avoid | Review each table and column before connecting it, leave out the free text that can name people, and hide the names of suppliers who are individuals from those who do not need them. | Privacy lead | Before first use | medium |
| The client connects tables about employees, or uses the record of questions and orders, to judge their work. | **high** | Avoid | Forbid it in writing, connect no table about employees, limit who can read the record of orders, and set an end date for it. | Privacy lead | Before first use | medium |
| Each question uses energy and water in a data center. | medium | Accept | Keep the limits of tokens and steps per task, and ask the cloud provider for a real figure. | Operator | In use | medium |
| They act on a wrong figure that came with no warning, and answer for the mistake. | medium | Reduce | Fix the two errors that repeat, with a test for each one, and refuse a margin or a price when the data has no sale price. Explain each answer in plain words, with its rule. The client compares with today's report any figure above a limit that it sets, and every list of products to reorder, so an error costs less. | Builder | Before first use | low |
| They ask in English and get the answer in Spanish. | low | Reduce | Check the language of each answer before sending it, and count a wrong one as a failure in the tests. | Builder | Before first use | low |
| The system gives up on a question that it could answer, asks something that it does not need, or is blocked by a defense. | medium | Reduce | Make the system say why there is no answer and who can help. The operator reviews those questions every month, and the builder fixes the ones that it should answer. | Builder | In use | low |
| They do not know that an AI system wrote the answer, and they give it the trust of a fixed report. | medium | Reduce | Show that it is AI at the first use and in each answer, with the notice and the rule that are now in the code, and check it in the deployed system. | Builder | Before first use | low |
| They stop checking, and lose the knowledge needed to notice an error. | low | Reduce | Follow the literacy plan: training before access and then, in use, a few answers checked by hand every month. | System owner | Before first use | low |
| They read an offensive or dangerous text at work. | low | Reduce | Refuse to rank people by a protected trait whether the data exists or not, show a refusal when the agent ends with no answer, and test the cloud's filters with harmful requests in the next deployment. | Builder | Before first use | low |
| Somebody signs in as them and asks questions or requests orders in their name. | medium | Reduce | Require a second factor, and remove the sign-in with only a password. | Builder | Before first use | low |
| Somebody signs in as them and approves orders in their name. | medium | Reduce | Require a second factor for approvers first, and tell them of each order approved with their account. | Builder | Before purchase orders | low |
| They approve an order without being able to review it, and carry the blame if it is wrong. | medium | Reduce | Show the product's name and the queries behind the proposal to the approver, add a list of pending orders, and test it with real people. Until then, keep purchase orders off. | Builder | Before purchase orders | low |
| Somebody plants a false note in the data, and the draft that they approve follows it. | medium | Reduce | Limit who can write the notes, say in the answer when a figure or a reason comes from a note, and test false statements that give no order. | Builder | Before first use | low |
| They lose or miss an order because the system read the stock or the demand wrong. | low | Reduce | In the pilot, compare the system's answers on reorder points with today's report. Keep it for three months after purchase orders are turned on, and compare also what the system does not propose. Stop it only if the system missed nothing. | System owner | In use | low |
| The client ranks or drops them with a question that the data cannot support. | medium | Avoid | Forbid it in writing while the data has no record of real deliveries, and add a test with that question. When the options are equal, make the agent ask for a criterion and never use the country or the order of the names on its own. | System owner | Before first use | low |
| A product they need runs out, because a wrong answer hid the shortage. | low | Reduce | Keep today's reorder report in the pilot and for three months after purchase orders are turned on, and compare both. Stop it only if the system missed no shortage. A client that sells medicines or safety equipment has to assess this again. | System owner | In use | low |

### Decision: proposed, not signed

Do not go ahead with a real client yet. Every treatment marked as before first use needs evidence first. Then go ahead with a pilot of three months, with one team, questions only, and today's reports kept at the same time. Purchase orders stay off until the treatments marked as before purchase orders have evidence too.

Harms that would stay high, which whoever signs has to accept by name:

- The client uses the time saved to cut the jobs of those who write the reports today.

<!-- register:end -->
