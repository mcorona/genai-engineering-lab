# Week 23: AIP-C01 preparation, the coverage map and domains 1 and 2

> Spanish names (folders, files, JSON keys, flags, stack names, status values) are explained in the [glossary](../docs/glossary.md). This week's own files and names are in English.

The AWS Certified Generative AI Developer - Professional exam (AIP-C01), read skill by skill against what this lab built and
measured. Everything here runs offline at $0, except three small live checks on Bedrock. The plan, with its decisions and log, is [Fas5Sema23.md](Fas5Sema23.md).

**Status: in progress.** The map, the labs, the guides and the question bank are done. The first official practice set
waits for Manuel.

## The coverage map

[results/coverage.md](results/coverage.md) has one row for each of the exam guide's 98 skills: what the lab shows, the file that
proves it, and what is missing.

- **Totals:** 38 shown, 58 partial and 2 gaps.
- **Read it strictly.** The exam asks about AWS services, so what ran only on a laptop, on another cloud or in an offline test counts
  as partial.
- **The two gaps** are user feedback on answers (5.1.3) and fairness evaluation (3.4.2). Both belong to week 24.
- **Weeks 1 to 18 help less than expected.** They cover hybrid search, query rewriting, reranking and Strands, but not on the AWS
  services that the exam names, so those skills are partial.

## The two labs

Both use the standard library only and replace AWS with a fake in memory. They show the pattern, not the service.

| Lab | Skills | What it shows |
|---|---|---|
| [`kb_sync.py`](labs/kb_sync.py) | 1.3.1, 1.4.5 | A quality gate, change detection by content hash and an incremental sync per tenant. An empty or truncated export cannot empty the index, a rejected update keeps the last good version, and a second run changes nothing |
| [`model_gateway.py`](labs/model_gateway.py) | 1.2.2, 1.2.3, 2.4.2 to 2.4.4, 2.5.1 | The model chosen by validated configuration, retries with exponential backoff and jitter, a circuit breaker with a fallback, and streaming that reports an interruption instead of joining two models' text |

**Limitations:** the breaker's state lives in one process, so Lambda functions running side by side would need a shared store. The sync
expects each tenant's whole document set, not a stream of changes.

## The live checks on Bedrock

[results/live_checks.md](results/live_checks.md): one small run on 2026-12-28, for 0.0430 USD at most, with everything deleted at the end.

- **Streaming:** the first text at 0.60 s, against 3.65 s for the whole answer (medians of 9).
- **Invocation logging:** the calls and one prompt found again with Logs Insights.
- **Bedrock Flows:** 5 of 5 messages took the expected branch.

[`bedrock_checks.py`](live/bedrock_checks.py) prints its plan and calls nothing unless it gets `--yes`.

## Study

1. Take the official practice question set on AWS Skill Builder first, without notes, so the starting point is real.
2. Read the guides: [domain 1](study/d1.md) and [domain 2](study/d2.md).
3. Practice with the lab's own questions:

```bash
python semana-23/study/drill.py --questions 20 --domain 1
```

The drill scores all or nothing, as the exam does, explains every option and lists the tasks to review. Its results stay in
`~/.local/share/aip-c01/`, outside this public repository.

**What the bank is not:** the questions are original, written from public AWS documentation, and none comes from the exam. The
same author wrote the guides and the questions, so a high score shows recall, not readiness. Only the full official practice
exams, at 85% or more, decide the booking.

## Checks

```bash
python semana-23/skill_map/build_map.py
python -m pytest -q semana-23/tests
```

[`eval-semana-23`](../.github/workflows/eval-semana-23.yml) runs both on every pull request that touches a week or a workflow, with
no credentials and no model. It fails if a file that the map cites is moved or renamed.

## Hand-off to week 24

- Domains 3, 4 and 5 (43% of the exam): their guides and questions, starting with the two gaps.
- Three full practice exams at 85% or more.
- A review schedule up to the exam, whose target is the week of May 3, 2027.
