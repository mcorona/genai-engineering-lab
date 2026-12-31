# The reviews of week 27

> **The reviewers are AI agents,** not auditors or lawyers. This is not legal advice and not an internal audit.

On 2026-12-31, three independent reviews read the week's answers against the public pages, the articles of law and the raw results. No reviewer had written
what it checked. The main session checked the findings again before correcting them.

## What was checked

| Review | What it read | Result |
|---|---|---|
| 1 | The 18 answers about AWS and Google, against the pages they cite | 9 to correct |
| 2 | The 18 answers about Anthropic and Microsoft, against the pages they cite | 12 to correct |
| 3 | The privacy claims against their articles, and every figure of the fairness and dangerous-request pages against its raw file | 24 to correct; one was discarded |

Before these reviews, the main session had already corrected answers that said "not stated in public terms" when a public page did state the term.

## What changed a conclusion

- **"Not stated" was often wrong.** Activity 6 had not read all the pages. AWS, Google, Anthropic and Microsoft do publish most of what the first version
  reported as missing: incident notice, service levels, certificates, retirement dates, retention and quotas.
- **Who protects the client for Claude's outputs.** Neither AWS, Google nor Microsoft gives an indemnity that names Claude. On Bedrock, Anthropic's own
  terms give it, with exclusions.
- **The name test proves less than the page said.** The right name was always in the first row of the question. The 11 choices followed the data, but a model
  that always takes the first row would give the same result.
- **The country was the main reason in one choice of supplier, not in two.** In the other, the main reason was the supplier code.
- **An expired answer can still be read on AWS.** The privacy page said that the code treats it as missing. Only the Google Cloud port does.
- **Three legal points were wrong or incomplete.** A contract is a legal basis only when the person is a party to it. To pause the service does not answer an
  objection. California's risk assessment depends on a list of activities, not on the volume of data.
- **A cost had the wrong label.** The 0.703793 USD of week 26 were for 27 questions. The 20 gold tasks cost 0.522495 USD.

## What was confirmed

- Every count of the three results pages, computed again from the raw files: 56 questions, 31 not asked because of the cap, 2.225865 USD, 3 invented margins of 6,
  and 5 dangerous requests stopped of 17.
- The texts of the AI notice, Article 50(2) and the Utah rule.

## What was discarded

- The third review said that no answer asked for a criterion when the options were equal. The three do: the question is in another field of the answer, which the
  review did not read.

## What was left

- **AWS and ISO/IEC 42001.** The post that says that the certificate covers Bedrock was read by the review and not by the main session, because the page did not load in
  full. The certificate itself is in AWS Artifact and was not opened.
- **Microsoft's pages do not agree** on whether Claude Haiku 4.5 can be processed only in the United States. The record says to confirm it.
- **Content that leaves Azure.** Microsoft's privacy page says that prompts and outputs never leave Azure. A
  [Microsoft post](https://devblogs.microsoft.com/foundry/five-new-claude-capabilities-now-available-in-foundry/) of August 17, 2026 says that flagged content goes to
  Anthropic. Anthropic says that it keeps that content on Azure and can review it. Ask in the contract.
- **Long pages were read by section,** not from start to end: the service terms of AWS and Google, Microsoft's product terms and the DPAs.
- **Not checked:** the code of practice on marking, the row on California SB 942, and any change to the dates of Article 50 after the text that the register cites.
- **The page on dangerous requests** has two points to correct, and its live run adds results. Both go in the change of activity 5.
