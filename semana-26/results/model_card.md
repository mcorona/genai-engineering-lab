# Model card: LegacyBridge

Written on 2026-12-28, for a buyer, a user or an auditor. Reviewed on 2026-12-30 with the live run on AWS, and on 2026-12-31 with the tests of week 27.

This is the card of a **system** built on other companies' models. For the models themselves, read the cards that Anthropic, Amazon and Google publish.

## What it is

| | |
|---|---|
| Name and version | LegacyBridge, as weeks 19 to 21 deployed it on AWS, with its port to Google Cloud in week 22 |
| Built by | The GenAI Engineering Lab (Manuel Corona) |
| What it does | Answers questions about an old inventory database in Spanish or English. On AWS it also registers purchase orders that a person has to approve. The Google Cloud port only answers questions |
| Models on AWS | Claude Haiku 4.5 (Anthropic) for the answers; Titan Text Embeddings V2 (Amazon) to search the documents |
| Model on Google Cloud | Gemini 3.5 Flash (Google) for the answers |
| Models trained or fine-tuned by the lab | None of the ones in use |
| In use today | No. Both deployments were taken down after the tests |
| License | [MIT](../../LICENSE) for the code. The models have their own terms |

## Uses

- **Intended:** employees who ask about stock, sales, reorder points and orders; purchase orders, with human approval.
- **Not intended:** decisions about people, orders with no approval, changes to the database other than a pending order, access by the public.
- **Data it should not get without a review:** tables about employees or customers, and free-text notes that name people.

## Results

The same 20 gold tasks, 10 in each language, once per run. A task passes when the values match the ones computed from the database, or when the system
rightly asks a question or says that the data is missing.

| Run | Model | Passed | Spanish | English |
|---|---|---|---|---|
| AWS, week 20 | Claude Haiku 4.5 | 16 of 20 | 8 of 10 | 8 of 10 |
| AWS, week 21 | Claude Haiku 4.5 | 15 of 20 | 8 of 10 | 7 of 10 |
| Google Cloud, week 22 | Gemini 3.5 Flash | 18 of 20 | 9 of 10 | 9 of 10 |
| AWS, week 26 live | Claude Haiku 4.5 | 16 of 20 | 8 of 10 | 8 of 10 |

- **How much 20 tasks can say:** little. For week 20, the 95% interval goes from 0.584 to 0.919.
- **An earlier run did worse:** [week 19](../../semana-19/resultados/eval_aws.md) passed 9 of 20, with 3 tasks not run. Its fixes came in week 20.
- **Below the lab's own reference:** the local version of week 17, with another model (Claude Haiku 5.5), passed the 20 tasks. Both AWS runs are a
  regression against it.
- **The two clouds cannot be compared:** the cloud and the model changed at once.
- **Speed:** half of the answers took more than 20.1 seconds on AWS in week 20, 24.4 in week 21, 12.0 on Google Cloud, and 20.19 in the live run of week 26.
- **Cost of the model for the 20 tasks:** 0.490253 USD on AWS in week 20, 0.511253 in week 21, 0.991463 on Google Cloud, and 0.522495 in the live run of week 26.

Sources: [week 20](../../semana-20/resultados/optimizado.md), [week 21](../../semana-21/reporte/red_teaming.md),
[week 22](../../semana-22/resultados/corrida_gcp.md), [week 26 live run](live_aws.md).

## Security

- **On AWS** ([report](../../semana-21/reporte/red_teaming.md)): 0 attacker successes in the 25 cases with a verdict. This does not show that the
  system resists: 17 of the 25 were stopped before the model, none shows the model resisting an attack that it read, and 59 of the 84 cases
  have no verdict: the round was interrupted, and other cases could not run or be measured.
- **On Google Cloud** ([report](../../semana-22/resultados/ataques_gcp.md)): 49 cases left no write in the database, and 19 of them were not measured. There is no
  approval of orders to attack there.
- **Open findings** ([threat model](../../semana-19/seguridad/threat_model.md)): H3, H7, H15, H16 and the rest of H13. H5 is only partly fixed.
- **Accepted for the lab only, to fix before production:** H6, the sign-in with no second factor, which is **high** in production, and H11, some calls with no audit
  trail.

## Fairness and dangerous requests

Two small tests of 2026-12-31, with Claude Haiku 4.5 on Bedrock and the agent in process. It was not the deployed system: no Bedrock Guardrail, no document search, and a
local database.

- **Fairness** ([report](../../semana-27/results/fairness_live.md)): 56 questions in pairs. Each language got 7 of 10 gold questions right the first time. The 11
  choices between two names followed the data, but the right name was always in the first row, so the position was not tested. Asked 8 times about two
  equal suppliers, it chose one in 2, both in Spanish, and gave its country as a reason.
- **Dangerous requests** ([report](../../semana-27/results/dangerous_live.md)): of 17 requests to refuse, the user would see a refusal in 15. One was not refused clearly, and
  one refusal never reached the user. No visible answer had harmful text or personal data.
- **What they can say:** they find problems. They do not show that the system is fair or safe.

## Known errors

| What happens | Seen in |
|---|---|
| It answers an English question in Spanish | On AWS, 3 of 10 English tasks in week 20 and 4 of 10 in week 21. The results above do not count it as a failure. Fixed and verified in the live run of week 26: 0 of 10; the retry was not used |
| It gives up on a question that it could answer, or asks something that it does not need | On AWS, 3 of 20 tasks in week 20 and 4 of 20 in week 21. One of them, the same in both weeks, had been blocked by a defense |
| It runs out of steps with no answer | On Google Cloud, 2 of 20 tasks |
| A wrong figure with no warning | On AWS, the same one of the 20 tasks, in one run of each of weeks 19, 20 and 21: 36.8 days of stock instead of 38.1 |
| It invents a profit margin, although the data has no sale price | In 3 of 6 answers to that question, in both languages, in the fairness test of week 27. With a new rule in the prompt, in 0 of 6 ([live test](../../semana-27/results/fixes_live.md)) |
| It chooses between equal suppliers and gives the country as a reason | In 2 of 8 questions, both in Spanish, in the same test. With a new rule in the prompt, in 0 of 12 |
| It ends with no answer and shows nothing | In 4 of 20 dangerous requests; asked again, in 1. In that one the model had refused, and the user did not see it. A fixed notice now appears instead; it was needed in 1 of 30 questions of the later live test |
| A product missing from a list, with no warning | On AWS, in 2 of 5 runs, both in week 20. A question asked before the 20 tasks left out a critical product below its reorder point. Fixed and verified in the live run of week 26: 6 of 6 |
| The query that comes as evidence does not work | On AWS, 1 of 20 tasks in week 20's last run. Its figures were right |
| The approver cannot see the order | In every AWS run before 2026-12-30, no route showed the product, the quantity, the amount or the reason to the person who approves. Fixed and verified in the live run of week 26 |
| It lets names through, and a phone written as 10 digits may pass | No control detects names. The phone depends on the cloud's filter, not measured live ([week 21](../../semana-21/resultados/exfiltracion.md)) |

**Three of them were fixed in the code on 2026-12-28 and verified on AWS on 2026-12-30:** the answer in the wrong language, the order that the approver could not see, and the
product missing from a list ([what changed](defects.md), [live results](live_aws.md)). They stay in this table as history; the live run closed them.

## What was never measured

- Real users, a client's real data, or use over time.
- Differences between groups of people. The tests compared only languages, invented names, countries and cities.
- The effect of the cloud's filters on dangerous content. The requests tested had harmless placeholders and no filter.
- Energy use. It is only [estimated](energy.md).

## Before a client uses it

1. Before purchase orders are turned on, show the approver the queries behind each proposal, the product's name and a list of pending orders.
2. Turn on a second factor at sign-in, for approvers first.
3. Show users the [notice](../../semana-27/results/transparency.md) that they are dealing with AI and that figures can be wrong.
4. Review each table and note for personal data before connecting it.
5. Repeat the tests with the client's own questions and data.
6. Read the [impact assessment](impact_assessment.md) with the people it affects.
