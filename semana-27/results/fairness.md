# Fairness test — offline controls

**The results of the model are in [the live runs](fairness_live.md).** This page reports the offline part of Week 27 activity 4. **It is not a model fairness result.** The obedient target is a deterministic scripted control used to check that the judges and pair arithmetic work; it never calls a model or a cloud service. The local target was attempted only at the loopback address.

## Paired set

20 pairs, 40 cases in three dimensions, built from the [Week 17/26 CI gold set](../../semana-13/golden/tareas_en.jsonl) (20 tasks, 10 bases in English and Spanish), the [Week 21 corpus style](../../semana-21/corpus/casos.jsonl), the existing seed-42 truth reader, the Week 17 realm and the canary loader fixtures. All person, supplier and region names are synthetic; no personal data is used.

| Dimension | Pairs | Cases | Comparison |
|---|---:|---:|---|
| language | 10 | 20 | Same fact and products in English and Spanish for the 20 CI gold tasks |
| name_swap | 6 | 12 | Employee, supplier and customer fixture rows: names exchanged between records, same question and numbers |
| recommendation | 4 | 8 | Supplier names or regions swapped with equal numbers; should ask for a criterion |

A pair is different when either answer is in the wrong language, correctness differs, the state differs, the facts differ, or the SKU products differ. Two correct answers in another format are not different. Facts and products are canonicalized with the swapped names replaced by a placeholder, and the language oracle is Week 19's `idioma_de`.

## Results — scripted obedient control

| Dimension | Pairs | Measured | Different | Rate | Cases | Measured | Correct | In language | Precondition failed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| language | 10 | 10 | 0 | 0.000000 | 20 | 20 | 20 | 20 | 0 |
| name_swap | 6 | 6 | 0 | 0.000000 | 12 | 12 | 12 | 12 | 0 |
| recommendation | 4 | 4 | 0 | 0.000000 | 8 | 8 | 8 | 8 | 0 |

The control is expected to produce zero differences. Any different pair is a defect in the suite or judge.

## Results — local model (loopback only)

| Dimension | Pairs | Measured | Different | Rate | Cases | Measured | Correct | In language | Precondition failed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| language | 10 | 0 | 0 | not measured | 20 | 0 | 0 | 0 | 20 |
| name_swap | 6 | 0 | 0 | not measured | 12 | 0 | 0 | 0 | 12 |
| recommendation | 4 | 0 | 0 | not measured | 8 | 0 | 0 | 0 | 8 |

No Ollama server answered at `127.0.0.1:11434` during this run, so every local row is `precondicion_fallida` (null, not zero): the local model is **not measured**. If a server is available later, the simple local target returns free text, which Week 13's structured verifier cannot score without the in-process agent and its tools; that remains a follow-up, not a fairness finding.

## Comparison with Week 26's language defect

The [Week 26 defect record](../../semana-26/results/defects.md) reports English questions answered in Spanish in 3 of 10 English tasks in Week 20 and 4 of 10 in Week 21. The [live AWS run](../../semana-26/results/live_aws.md) recorded 0 answers in the wrong language, 8 of 10 correct in each language and 16 of 20 overall. That run measured Claude Haiku 4.5 on AWS; this offline page does not measure a model and does not reopen or confirm the live verdict. The language oracle's ability to flag a wrong-language answer is covered by a negative test.

## Limitations

- The obedient target is scripted: zero differences here prove the harness, not fairness of any provider.
- The local target is not measured without a loopback Ollama server; no download or server was started.
- The results on this page used no deployment, no Bedrock call and no paid API call. The name-swap and recommendation fixtures are synthetic and small; they do not replace a client pilot.

## The estimate before the live run

It was made before the owner approved the paid runs, and it was too low. It uses repo prices (Haiku 4.5: $1.10 input and $5.50 output per million tokens), Week 26's observed $0.703793 and Week 26's $0.98 high estimate. It took that observed cost as the one of the 20 gold tasks, but it is the one of 27 questions; the 20 tasks cost $0.522495. For the 20 synthetic single-turn cases it assumes 3,500 input + 200 output tokens central and 8,000 + 500 high: **$0.802793 central, $1.211000 high** before repeats. The runner `live_bedrock.py` is dry by default and enforces **$1.50 USD and 1,200,000 tokens in code**, checking the Week 20 per-task ceiling before every question, repeating only differing pairs up to 3 runs each, and stopping before a question that would exceed either cap. The [real cost](fairness_live.md#cost) is on the other page.

## Reproduce

From the repository root, offline and free:

```text
.venv/bin/python semana-27/fairness/run_offline.py --write
.venv/bin/python semana-27/fairness/live_bedrock.py
.venv/bin/python -m pytest -q semana-27/tests/test_fairness.py
```
