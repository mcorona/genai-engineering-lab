# Week 23, activity 7: three live checks on Amazon Bedrock

> Spanish names are explained in the [glossary](../../docs/glossary.md).

Run once on 2026-12-28 in `us-east-1`, by Manuel, with [`bedrock_checks.py`](../live/bedrock_checks.py) and invented text. The model
was Claude Haiku 4.5 through the `us.` profile. The script's own output is [live_checks.json](live_checks.json).

## 1. Streaming with `ConverseStream`

Nine whole answers of about 500 tokens, asked for from Mexico:

| | Median | Range |
|---|---|---|
| Time to the first text | 0.60 s | 0.507 to 0.996 s |
| Time to the whole answer | 3.65 s | 3.316 to 4.398 s |

- **What it means:** the user starts to read about six times sooner. The answer does not finish any sooner.
- **The limit probably cut some answers:** five of the nine used all the 500 tokens allowed.
- **The stream cut on purpose:** the client closed it after 5 pieces of text. CloudWatch recorded it with 4 output tokens or fewer
  (section 4). That is what the metric recorded; it does not prove what was billed.

## 2. Model invocation logging

- **The calls were found again:** CloudWatch Logs Insights returned 21 records for 20 model calls, and a search for a phrase of one
  prompt found that prompt (1 hit).
- **One record too many:** CloudWatch's `Invocations` metric counts 20 calls, so one record was not a model call. It was not
  examined, because the log group is deleted at the end.
- **A mistake of the script, fixed:** it expected tokens in every record and stopped at one that had none, after the three checks and before
  adding up the cost. The cleanup ran anyway. The corrected script counts such records apart; it has a test and did not run live again.

## 3. Bedrock Flows

- **5 of 5 messages took the expected branch:** a prompt node answers `complaint` or `order`, and a condition node chooses the next prompt.
- Each run passed through 5 nodes in the trace. Five easy messages show that the mechanism works, not how good the classifier is.

## 4. Cost

The tokens come from the `AWS/Bedrock` metrics in CloudWatch, read with the read-only role ([live_metrics.json](live_metrics.json)):

| | Tokens or units | USD |
|---|---|---|
| Input | 14,016 | 0.0154 |
| Output | 4,702 | 0.0259 |
| Flow transitions, at most | 50 | 0.0018 |
| **Total, at most** | | **0.0430** |

- **Against the estimate:** about 0.057 USD before the run, so 25% less. The answers inside the flow were shorter than assumed.
- **Against the cap:** 0.20 USD. The worst case computed before the run was 0.0626 USD.
- **Calculated, not billed:** the prices are the ones in the [plan](../Fas5Sema23.md), and Cost Explorer was not queried. The log group's own cost,
  for a few minutes of small records, is not included.
- **The metrics agree with the script:** for the first 8 streams, both give 10,924 input tokens and 3,967 output tokens.
- **The cut stream, by elimination:** in the second minute, 6 of the 12 calls had 4 output tokens or fewer. Five are the classifier's one-word answers,
  and the sixth can only be the cut stream.

## 5. What is left in the account

Nothing. The script checked it at the end, and the read-only role checked it again: no flow, no log group, neither of the two roles, and
invocation logging off, as it was before.

## Limitations

- One run, one model, one Region and short answers. The times include the network from Mexico.
- Streaming reached a script, not a browser: API Gateway and its response streaming were not tested.
