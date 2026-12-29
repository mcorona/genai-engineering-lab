# How much energy a question uses: an estimate

**In short:** between about 1 and 40 watt-hours per question. The range is wide because nobody publishes the figure for the model that LegacyBridge
uses. It is an estimate, not a measurement, and the real figure could be outside that range.

## What was measured

In week 20, on AWS, a question took on average 4.9 calls to the model. Each call had on average 5,675 tokens in and 371 out, counting what came from the
cache ([source](../../semana-20/resultados/optimizado_detalle.jsonl), the 20 gold tasks).

## What others published

| Figure | Energy per call | Source |
|---|---|---|
| Google's median text prompt in Gemini Apps, measured by Google. The size of that prompt is not given | 0.24 Wh | [arXiv 2508.15734](https://arxiv.org/abs/2508.15734) |
| Claude 3.5 Haiku on AWS, with 100 tokens in and 300 out. Modeled by researchers from speed and hardware, not measured | 0.975 Wh | [arXiv 2505.09598](https://arxiv.org/abs/2505.09598), table 4 |
| The same model, with 10,000 tokens in and 1,500 out | 8.010 Wh | The same table |

**None of them is LegacyBridge's model,** Claude Haiku 4.5. No figure from Anthropic was found.

## The estimate

Energy per question is the energy per call times 4.9 calls. A month here is 3,000 questions, 100 a day.

| Case | Wh per call | Wh per question | kWh per month |
|---|---|---|---|
| Low | 0.24 | 1.2 | 4 |
| Middle | 0.975 | 4.8 | 14 |
| High | 8.01 | 39.2 | 118 |

- **The high case is not a maximum.** It assumes calls longer than LegacyBridge's average, although 8 of its 98 calls had more text in, and it is for
  another model. Part of LegacyBridge's text came from the cache, which should use less.
- **The middle case has a similar answer length and a shorter question,** so the real figure could be higher.
- **Water:** from 1.3 ml per question, with Google's 0.26 ml per prompt, to 0.2 liters, with the high case and the factors that the second paper uses for AWS.

## What it leaves out

The database, the network, the other AWS services, the training of the model and the making of the hardware.

## What it is for

- **The harm stays medium in the [impact assessment](impact_assessment.md):** it happens with every question, and it is small for each one.
- **What lowers it is what lowers the cost:** fewer calls per question. The limits of tokens and steps per task already cap it.
- **A client who needs a real figure** should ask the cloud provider for it.
