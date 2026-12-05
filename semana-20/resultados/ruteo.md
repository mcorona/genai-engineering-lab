# Week 20, activity 4: model routing

[Glossary](../../docs/glossary.md) · [Week 20 plan](../Fas5Sema20.md)

Status: closed (2026-11-29). R0 (2026-11-27), R1 (the in-house router, 2026-11-28), the R2 decision (Intelligent
Prompt Routing, documented and not built) and R3 (free models on the Mac) are done. **Decision (§6): Haiku 4.5 alone,
with activity 3's cache. The in-house router is rejected and `RUTEO` stays `off`.**

## 1. R0: the local Haiku 4.5 baseline

**What it is.** The same 20 tasks (the 10 + 10 CI gold tasks) with week 17's local harness: the guarded agent, the
real tools on the CI database (Docker, seed 42), the week 13 verifier and the week 17 graders. The run changed only
what makes the model Haiku 4.5 as deployed:
- the model is `ia/config.py`'s `MODELO_ID`, the `us.` Haiku 4.5 profile, called through Bedrock from the Mac with
  the admin's credentials (no Anthropic API key);
- the request is week 19's Converse adapter's, so it goes without `effort`, as deployed;
- the per-task budget is the deployed ceiling (0.12 USD and 100,000 tokens).

It has no guardrail and no cache point. Week 17's local harness had neither: the guardrail is part of the port, and
the cache is an optimization. Script: [`ruteo/r0_local.py`](../ruteo/r0_local.py). Raw file:
[`ruteo/r0_local.json`](ruteo/r0_local.json). Comparison: [`ruteo/r0_comparacion.json`](ruteo/r0_comparacion.json).

**Cost.** 0.8296453 USD for 101 model calls and 609,643 tokens. The estimate was 0.93 USD, the corrected run's cost
for the same 20 tasks without cache. The caps were 1.50 USD and 1,100,000 tokens, and the cap stopped no task. Prices
come from the Price List's regional Haiku 4.5 SKUs (1.10 and 5.50 USD per million, `JQDUC8Q4K8C6GSGH` and
`X629GDA2GXAP6R54`). The run took 208.6 s.

**Result, task by task.** ✗ is a failure; the other cells pass.

| Task | Week 17 (Haiku 5.5, local) | R0 (Haiku 4.5, local) | Corrected run (AWS) | Cache run (AWS) |
|---|---|---|---|---|
| c02-es | ✓ | ✗ abstained | ✗ abstained | ✗ asked for clarification |
| c02-en | ✓ | ✗ abstained | ✗ abstained | ✓ |
| c06-es | ✓ | ✗ cut by the task budget (`presupuesto_tarea`, at 0.0981 USD) | ✓ | ✓ |
| c06-en | ✓ | ✗ answered, rejected by the verifier | ✓ | ✗ answered, rejected by the verifier |
| r05-es | ✓ | ✓ | ✗ abstained | ✓ |
| r05-en | ✓ | ✓ | ✗ stopped at the step limit (12) | ✗ stopped at the limit after 12 calls |
| the other 14 | ✓ | ✓ | ✓ | ✓ |
| **Success** | **20/20** | **16/20** | **16/20** | **17/20** |
| Silently-wrong answers | 0 | 1 (c06-en) | 0 | 1 (c06-en) |

**Week 10's rule against week 17's 20/20:** R0 is a regression, in Spanish (0.8 against a threshold of 0.9), in
English (0.8 against 0.9) and in total (0.80 against 0.95).

**Conclusion: both, and the model's effect is the larger part.**
- **Model's effect** (R0 fails what week 17 passed): c02 in both languages and c06 in both languages.
  - c02 fails in all three Haiku 4.5 runs: Haiku 4.5 abstains (or asks) where the task expects an answer, locally and
    on AWS. Haiku 5.5 answered it.
  - c06 fails in R0 and in the cache run (c06-en, the same silently-wrong answer), and passes in the corrected run. It
    is Haiku 4.5 at the edge of this task: a long task that one run finishes and another does not.
- **Port's effect** (a deployed run fails what R0 passes): r05 in both languages. R0 answered both, at 0.033 and
  0.068 USD. On AWS, r05-en stopped at 12 calls in both runs (the loop's step limit in the corrected run, `linea_base.md`) and r05-es abstained once. R0 does not tell which part
  of the port it is: the guardrail, the pinned prompt version, the tools behind the Lambda and RDS. The router cannot
  close it, because the router changes only the model.
- Haiku 4.5 alone accounts for the regression. R0, local and without the port, scores 16/20, as low as the corrected
  run. Of the corrected run's 4 failures, 2 are the model's (c02) and 2 are the port's (r05).

**What it decides for R1 (the rule was fixed in the script before the run).** R0 regresses, so:
- R1's week 10 verdict is against the cache run (17/20), the activity's baseline on the same port and with the same
  cache;
- R1 is also reported against week 17's 20/20, because escalating to a stronger model is meant to close the model's
  gap (c02, c06);
- r05 is out of the router's reach. If R1 still fails r05, the cause is the port, not the router.

## 2. R1: the prediction (step 4), versioned before the run

Written by [`ruteo/prediccion.py`](../ruteo/prediccion.py) into [`ruteo/r1_prediccion.json`](ruteo/r1_prediccion.json)
($0, no model call), and committed before the live run.

**Inputs:**
- each main task's model calls measured in activity 3's cache run, `cache_detalle.jsonl`, with input and output per
  step;
- each candidate's prices from the Price List, by SKU (`PRECIOS_POR_MODELO`).

**Design:** the run's, `RUTEO=r1` with `CACHE_PROMPT=historial`. Each model caches as ADR 0015 §3 says:

| Model | Cache mode | Minimum per point |
|---|---|---|
| Nova Lite | `sistema` | 1K |
| Haiku 4.5 | `historial` | 4,096 |
| Sonnet 4.6 | `historial+sistema` | 1,024 |

On an escalation, the new model writes the task's prefix again.

**Revised on 2026-11-28, after the first live attempt (§3).** Nova Lite's mode was `historial+sistema`. Bedrock
refuses a cache point in a message that holds a tool result, and from step 2 on every history point lands there. So
Nova Lite now caches only the fixed prefix (`sistema`). The prediction's split also put the system point only with
`historial+sistema`; it now puts it with `sistema` too. Only the routes that keep Nova Lite past step 1 change: "Nova
Lite serves every step" goes from 0.016395 to 0.030512 USD, the abstention route from 0.260513 to 0.274630 USD, and
the break-even from 42.9% to 42.2%. The run's bound (1.951023 USD) and its cap do not change. The first version is in
git history (#376).

**The model checks itself:**
- Haiku 4.5 alone on the same 20 tasks gives 0.505524 USD. Activity 3 measured 0.505822 USD, so the model is off by
  −0.1%.
- ADR 0015's hand-worked case (0.0580356 USD) and its rewrite on escalation (0.0195236 USD) are tests.

**What the prediction does not know:** which tasks Nova Lite serves well. Nothing has measured it on these tasks. So
the prediction does not guess a mix. It prices routes that the router can take, assuming the same tokens per step on
every model.

| Route (20 tasks) | USD, every read hits | USD, no read hits | vs Haiku 4.5 alone | Calls: Nova / Haiku / Sonnet |
|---|---|---|---|---|
| Nova Lite serves every step | 0.030512 | 0.026402 | −94.0% | 104 / 0 / 0 |
| Nova Lite, its last answer abstains and is resent to Haiku 4.5 | 0.274630 | 0.270520 | −45.7% | 104 / 20 / 0 |
| Nova Lite on step 1, Haiku 4.5 from step 2 | 0.429098 | 0.881484 | −15.1% | 20 / 84 / 0 |
| Nova Lite, Haiku 4.5 on step 2, Sonnet 4.6 from step 3 | 1.025042 | 2.375846 | +102.8% | 20 / 20 / 64 |
| Worst: step 1 resent twice, Sonnet 4.6 on every step | 1.156800 | 3.033599 | +128.8% | 20 / 20 / 104 |

- **Break-even:** suppose each task either stays on Nova Lite or takes the worst route. R1 costs what Haiku 4.5
  alone does when 42.2% of the tasks take the worst route.
- **Cheapest route with no reads:** "Nova Lite serves every step" costs less with no reads than with reads. Nova's
  cache write is priced 0 by its SKU, and a read costs 0.015 per million tokens.
- **Success: N.** The run measures it under week 10's rule, against the cache run (17/20) and week 17 (20/20). See
  §1 for why.
- **Latency: N.**

**The live run's bound.** For each task, the bound is its dearest route, with or without reads. The 20 bounds add up
to 3.033599 USD. But the budget stops a task at its 0.12 USD ceiling (`techo_semana20`). Nine tasks would reach that
ceiling, so the run cannot pass **1.951023 USD**. The run's hard cap is **2.00 USD**.

## 3. R1: the live run (step 5)

### First attempt, 2026-11-28: 0/20, stopped by a request Nova refuses

The run sent the 22 tasks (2 warm-up and 20 main) through the deployed router. It spent **0.041952 USD and 72,113
tokens** (`gasto` in that run's `crudo_eval.json`). No main task passed: 19 ended in `error` after one step, and
a01-en abstained; it is the only task that reached the Claude models (4 calls in CloudTrail).

**Cause.** CloudTrail has 21 `Converse` calls to Nova Lite refused with `ValidationException`, one per task but
a01-en: "Malformed input request: #/messages/2/content/0: extraneous key [cachePoint] is not permitted" (19 calls;
2 more at `content/1`). Step 1 worked: Nova called `describir_esquema` and the tool answered. Step 2 carries that tool result,
and `historial+sistema` put a cache point beside it. The week 13 loop turns a failed model call into `error`, and the
router does not treat an exception as a signal (ADR 0015). So no task escalated. The offline tests never sent Nova a
second step with a tool result: in the routed end-to-end test, the tool error moves step 2 to Haiku 4.5.

**Fix.** Nova Lite caches only the fixed prefix (`sistema`, §2). The adapter refuses the history modes for Nova
(`MODOS_CACHE_NOVA`), and a test sends Nova a step 2 with its configured mode. The attempt's figures are not R1's
result. The run is repeated with the fix, and its cap still counts this attempt's spend.

### Second attempt, 2026-11-28: 16/20, no regression against the cache run, 75% dearer

Same 22 tasks, with the fix deployed (#379). The run spent **0.887307 USD and 733,983 tokens** (`gasto` in
`ruteo/r1/crudo_eval.json`), under the 2.50 USD cap together with the first attempt. CloudTrail has 147 `Converse`
calls for it and none was refused. The figures below are from `r1_comparacion.json` and `r1_detalle.jsonl`.

| | R1 | Cache run (baseline, §1) | Week 17 |
|---|---|---|---|
| Success, 20 main tasks | **16/20** | 17/20 | 20/20 |
| Week 10's rule, es / en / total | 0.9 / 0.7 / 0.8: no regression (thresholds 0.8 / 0.7 / 0.8) | 0.9 / 0.8 / 0.85 | regression in en and in total (thresholds 0.9 / 0.9 / 0.95) |
| Model cost, 20 main tasks | **0.885288 USD** | 0.505822 USD | — |
| Median latency | 31.78 s | 19.50 s | — |

- **Changes against the cache run.** R1 gains r05-en. It loses c02-en (`limite_alcanzado`, the task budget) and
  n01-en (`error`, below). English sits exactly at its threshold (0.7).
- **Final states:** 13 `respondida`, 3 `limite_alcanzado` (c02-es, c02-en, c06-en: the task budget), 2
  `requiere_aclaracion`, 1 `abstenida`, 1 `error`.
- **Routes.** Every main task has its route. Every task starts on Nova Lite.
  - Which model ended each task: Nova Lite 4 (s06-es, r05-es, r12-es, n01-en), Haiku 4.5 4, Sonnet 4.6 12.
  - 28 escalations: 12 tasks used both escalations they are allowed, 4 used one.
  - Reasons: abstention 8, tool error 7, step pressure 4, empty result 4, language 3, empty answer 2.
  - 142 calls: 70 on Nova Lite (10 of them discarded and resent) and 72 on the Claude models (3 discarded).
- **Where the cost went:** Sonnet 4.6 0.656157 USD (74%), Haiku 4.5 0.216044 USD, Nova Lite 0.013084 USD for 70
  calls.
- **Against the prediction (§2).** 0.885288 USD falls between "Nova Lite on step 1, Haiku 4.5 from step 2"
  (0.429098) and "Sonnet 4.6 from step 3" (1.025042), and is 75% above Haiku 4.5 alone. Under the prediction's
  break-even (42.2% of tasks on the worst route), R1 would cost what Haiku alone does. Here 12 of 20 tasks ended on
  Sonnet 4.6: the mix is on the expensive side of it. The prediction gave no success figure (N); it is 16/20.

**Open finding: n01-en's `error`.** Nova Lite served 3 steps, and each tool call came back `ok`. Then the task ended
in `error` (reason `otro`) with no fourth `Converse` call in CloudTrail. So the exception was raised in the agent
before or around the call, not by Bedrock. The week 13 loop keeps the exception's text (`api: ...`) only in its
trace, and no log group holds it. The cause is unknown. The fix to measure it is for the agent to log that text.

**Measurement fix.** The first report had a null route on 12 tasks. A chat span's `lab.step` is the call's number,
with discarded calls included, and `corrida.py` had read it as the loop's step. Fixed in `corrida.py`, with tests.
`--informe` rebuilt the detail and the comparison from the same `crudo_eval.json`. Only the parallel warm-up's
s02-es still has mixed spans.

## 4. R2: Intelligent Prompt Routing, documented and not built (step 6)

**The rule.** The week plan builds R2 only if activity 1 found a prompt router whose models LegacyBridge can use, and
otherwise documents it and does not build it. Activity 1 left the call to this activity, with the R1 numbers
(`linea_base.md` §4.3). **Decision: R2 is not built, $0.** The reasons, each from a run or a document:

1. **No router keeps the agent's model.** The account has three default routers (`precios.json`, `enrutadores`, read
   2026-11-23): Nova (Lite and Pro, fallback Pro), Anthropic (Claude 3 Haiku and Claude 3.5 Sonnet) and Meta (Llama
   3.1 8B and 70B). None holds Haiku 4.5 or a newer Claude. A configured router takes exactly two models of one family,
   and the supported-model table lists only Nova Lite, Nova Pro and Llama 3.1/3.3
   ([prompt-routing](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-routing.html), read 2026-11-29). So
   R2 swaps the agent's model: Nova, Llama, or the older Claude 3 and 3.5 models. Their lifecycle status was not read
   (N).
2. **R1 already measured Nova Lite on these 20 tasks** (§3, `r1_detalle.jsonl`). Every task started on Nova Lite:
   - it finished 3 tasks alone and right (s06-es, r05-es, r12-es), all in Spanish, and none in English;
   - 16 tasks needed an escalation, and Haiku 4.5 or Sonnet 4.6 finished 13 of them right;
   - the fourth task that ended on Nova Lite, n01-en, ended in `error` (§3, open finding).

   The Nova router's other model, Nova Pro, would have to do what Haiku 4.5 and Sonnet 4.6 did there. Nova Pro has
   never run the agent loop in this lab (N), so R2 would be a model family swap measured on its own, not a router.
3. **It cannot see the signals that worked.** The first escalation of those 16 tasks came from the loop:
   abstention 7, tool error 5, language 3, empty result 1. A prompt router predicts quality from the prompt alone, and
   it "can't adjust routing decisions or responses based on application-specific performance data" (same page).
4. **Half the gold set is Spanish.** The page says routing "is only optimized for English prompts".
5. **The judge stops being independent.** The week 19 judge is Nova Pro (`ia/config.py`, `MODELO_JUEZ_ID`), chosen
   as a model other than the agent's (week 19, activity 8). With the Nova router the agent would answer with the
   judge's model.

**Cost is not the reason.** Priced at Nova Pro on demand (input 0.0008 USD per 1K tokens, SKU 8X836UXRHN5Q5T2H;
output 0.0032, SKU ARFVY95XGU794VBG), the cache run's tokens (568,869 input, with cache reads and writes counted as
plain input, and 36,943 output; `cache_detalle.jsonl`) come to at most 0.573313 USD. The page states no charge for
the router itself (N). If Manuel wants the swap measured anyway, it is a paid run with its own estimate and cap, after
his OK, and not part of this activity.

**What stays.** The in-house router (R1) is the only routing path measured in AWS. Whether the agent keeps it or goes
back to Haiku 4.5 alone is this activity's decision, written with R3 in step 8.

## 5. R3: free models on the Mac, an offline reference (step 7)

**What it is.** The same 20 tasks with R0's harness (week 17's `correr_subconjunto`: the guarded agent, the real tools
on the local CI database, Docker with seed 42, the week 13 verifier, the deployed per-task ceiling). Only the model
changes: every call goes to OmniRoute on Manuel's Mac (`ruteo/r3_local.py`), in two variants (Manuel's decisions,
2026-11-29):

- **free-mix**: a priority chain of six OpenRouter `:free` models. Manuel removed the models that may charge before the
  run.
- **auto/best-free**: OmniRoute picks one candidate per call among those it tiers as free, so it has no fixed list and no
  tier number.

Cascada's LiteLLM proxy was not used. Its chain climbs to paid OpenRouter models, Claude among them, and Anthropic
outside Bedrock is not allowed without asking. Both runs cost $0 in AWS. Each one has a probe first (`--prueba`: one
toy tool call, no lab data), and both probes returned a correct `tool_use`.

| | R3 free-mix | R3 auto/best-free | R0 (Haiku 4.5, local) | Cache run (baseline) | R1 |
|---|---|---|---|---|---|
| Success, es / en / total | 9/10 · 9/10 · **18/20** | 10/10 · 9/10 · **19/20** | 8/10 · 8/10 · 16/20 | 9/10 · 8/10 · 17/20 | 9/10 · 7/10 · 16/20 |
| Silently wrong | 0 | 0 | 1 (c06-en) | 1 (c06-en) | 0 |
| Week 10's rule against R0 | no regression (total 0.90, threshold 0.75) | no regression (total 0.95) | — | — | — |
| Week 10's rule against week 17 | regression in the total (0.90, threshold 0.95) | no regression (0.95, threshold 0.95) | regression | — | regression |
| Model that served the calls | `nvidia/nemotron-3.5-super-vl:free`, all 94, tier 1 | `baidu/ernie-5.5-flash-preview:free`, all 112 | Haiku 4.5 | Haiku 4.5 | Nova Lite → Haiku 4.5 → Sonnet 4.6 |
| Failed attempts before the served model | 1 | 0 | — | — | — |
| Median latency per task | 20.8 s | 13.5 s | not recorded (N) | 19.5 s | 31.8 s |
| Calls · tokens | 94 · 346,856 | 112 · 176,928 | 101 · 609,643 | — | 142 · 733,983 (with warm-up) |
| Model cost | $0 (below) | $0 (below) | 0.8296 USD | 0.5058 USD | 0.8853 USD |

The R3 figures come from `ruteo/r3_comparacion.json` and `ruteo/r3_best_free_comparacion.json`. The other columns
come from §1 and §3.

- **Failures.** free-mix fails c02-es (`limite_alcanzado`, output tokens) and c02-en (`limite_alcanzado`, the task
  budget). best-free fails only c02-en (the task budget). The budget is week 20's deployed ceiling priced at Haiku 4.5
  (0.12 USD, 100,000 tokens), as in R0. For a free model it works as a token cap, and the rows' `usd` is that price,
  not a charge. c02 fails in every variant except best-free's c02-es.
- **Against R0.** free-mix gains c06-es and c06-en. best-free gains c02-es, c06-es and c06-en. Neither loses a task.
- **No cascade happened.** In each run one model served every call, with one failed attempt in free-mix and none in
  best-free. So R3 measures two free models against Haiku 4.5, not escalation. With n = 20 and one repetition, 18 or
  19 against 16 is two or three tasks.
- **The $0.** The guard stopped neither run. All 206 calls were served by OpenRouter `:free` variants, which the guard
  requires. OmniRoute's log carries no charge field on almost all of the runs' entries (null, not 0): of the day's
  entries for the two combos, the 19 that carry one say 0. So the $0 rests on the `:free` variants. OpenRouter's
  activity page was not checked (N).

**Why it stays a reference and not a deployed path.**
- **Data residency.** The tasks' schema, SQL and synthetic rows left the Mac to OpenRouter's free providers. Manuel
  accepted that for synthetic data. A client's data stays in the client's AWS account, and Bedrock keeps the calls
  there.
- **The client's account.** The free path has no IAM, no guardrail, no CloudTrail and no AWS bill to attribute (week 20,
  activity 2). It has daily limits per account. What the free providers keep or train on was not read (N).
- **The network path from Lambda.** The agent's Lambda runs in private isolated subnets with no NAT gateway
  (`semana-19/infra/cdk/app.py`, `nat_gateways=0`, `PRIVATE_ISOLATED`). It reaches Bedrock through the VPC, and it
  cannot reach a Mac or OpenRouter unless the network is rebuilt.
- **Not the deployed request.** There is no guardrail and no cache point, the database is local, and `auto/best-free`
  picks its model per call. Both models are previews whose versions can change, so a rerun is not the same run.

## 6. The decision (step 8): Haiku 4.5 alone, the router stays off

### The three-way table

Every figure comes from §1 to §5 and their JSON files. The p50 and p95 per task are `costos/modelo.py`'s
`percentil` over the 20 main tasks (`r1_comparacion.json` `tareas`, `cache_detalle.jsonl`, and the R3 raw files'
`segmentos`, whose 21st entry is the budget-exhaustion case at 0 s and is left out).

| | Haiku 4.5 alone (cache run, the baseline) | R1, in-house router | R2, Intelligent Prompt Routing | R3 free-mix | R3 auto/best-free |
|---|---|---|---|---|---|
| Where it runs | AWS, deployed | AWS, deployed | not built (§4) | Mac, OmniRoute → OpenRouter | Mac, OmniRoute → OpenRouter |
| Success, es · en · total | 9/10 · 8/10 · 17/20 | 9/10 · 7/10 · **16/20** | — | 9/10 · 9/10 · 18/20 | 10/10 · 9/10 · 19/20 |
| Week 10's rule against the cache run | — | no regression; English at its threshold (0.7) | — | other harness (against R0: no regression) | other harness (against R0: no regression) |
| Week 10's rule against week 17 | regression | regression | — | regression in the total | no regression |
| Silently wrong | 1 (c06-en) | 0 | — | 0 | 0 |
| Calls per model | Haiku 4.5: 104 (100%) | Nova Lite 70 (49%), Haiku 4.5 41 (29%), Sonnet 4.6 31 (22%); 13 discarded | — | nemotron-3.5-super-vl: 94 (100%) | ernie-5.5-flash-preview: 112 (100%) |
| Tasks cut by the task budget | 1 | 3 (c02-es, c02-en, c06-en) | — | 1 (c02-en) | 1 (c02-en) |
| Model cost, 20 tasks | 0.505822 USD | **0.885288 USD (+75%)** | at most 0.573313 USD at Nova Pro, not run | $0 | $0 |
| Cost per task, p50 · p95 | 0.022060 · 0.050441 | 0.036694 · 0.109934 | — | $0 | $0 |
| Latency per task, p50 · p95 | 19.50 s · 48.72 s | 31.78 s · 54.07 s | — | 20.78 s · 54.41 s | 13.51 s · 25.04 s |
| Verdict | **kept** | **rejected** | not built | reference only (§5) | reference only (§5) |

R3's latency is the Mac's path to OpenRouter, so it is not comparable with the deployed rows.

### The decision

**Haiku 4.5 alone, with activity 3's cache (`CACHE_PROMPT=historial`, 5-minute TTL). The in-house router is
rejected. `RUTEO` stays `off`**, the default in `ia/config.py`, which `test_agente_ruteo_config.py` already pins.
Activity 9 runs with routing off.

The week plan rejects a router that saves money and loses success under week 10's rule. R1 is not that case. It
loses no success under the rule, and it saves no money: it costs more for no gain, so there is no trade to weigh.

1. **It costs more.** 0.885288 against 0.505822 USD (+75%). The p50 per task is 66% higher and the p95 118% higher.
   Sonnet 4.6 took 74% of the cost (0.656157 USD). 12 of the 20 tasks ended on Sonnet 4.6, and the prediction's
   break-even was 42.2% of the tasks on the worst route (§2, §3).
2. **It gains no success.** 16/20 against 17/20. English sits exactly at its threshold (0.7), so one more English
   failure would be a regression. R1 gains r05-en and loses c02-en and n01-en.
3. **It does not close the model's gap.** R0 put four failures on the model: c02 and c06, in both languages (§1).
   R1 passes only c06-es, as the cache run does. c02 fails in both languages even after escalating to Sonnet 4.6:
   the task budget cuts it.
4. **It is slower.** The p50 per task is 63% higher (31.78 s against 19.50 s). It made 142 model calls against 104,
   and 13 of them were discarded and sent again to the next model.

**R2 adds no option** (§4): no router keeps a Claude model the agent can use, and R1 already measured Nova Lite on
these tasks. **R3 is not a deployed path** (§5): data residency, the client's account, and no route from the
Lambda's isolated subnets. It says one thing that helps: two free models, each alone, passed 18 and 19 of the 20 tasks
on the local harness, where Haiku 4.5 passed 16 (R0). In these runs, what moved success was which single model
answered, not a cascade, because no cascade happened in R3. A single stronger model on Bedrock was not measured (N).

**What stays in the code.** The router stays behind the flag. With `off`, the request, the budget and the stacks are
week 19's, and the tests prove it (ADR 0015, Consequences). Another candidate set can be measured later with
`ruteo/corrida.py` and no new code. Removing the router's code is a separate decision, Manuel's.

**What stays open:**
- n01-en's `error` (§3): the agent should log the exception's text.
- The model's gap (c02, c06) is not closed in the deployed agent. Week 20's baseline stays 16/20 (corrected run) and
  17/20 (with the cache), stated as not passing week 17's rule, as Manuel accepted in activity 1.

### The quotation

- **The prediction against the run (§2).** The prediction gave routes and a bound, not a single figure, because
  nothing had measured how often each route would happen. R1's 0.885288 USD falls between "Nova Lite on step 1,
  Haiku 4.5 from step 2" (0.429098) and "Sonnet 4.6 from step 3" (1.025042). It is 45% of the run's bound (1.951023),
  under the 2.00 USD cap. The model behind it priced Haiku 4.5 alone at 0.505524 USD, −0.1% from the cache run.
- **Quotation v3 does not change.** Routing is off, so the quoted cost per query stays v3's (0.02555523 USD at the
  lab's 100 queries a day, 8 hours a day; `semana-19/resultados/cotizacion.md`), and there is no v4.
- **What R1 would have cost per month.** At the quotation's 100 queries a day for 30 days (3,000 queries), with each
  run's mean model cost per task: R1 132.79 USD, against 75.87 USD for the cache run, 56.92 USD more each month for
  the model alone.
- **What the activity spent on the model.** 1.758904 USD: R0 0.829645, R1's first attempt 0.041952 and the second
  0.887307. R2 and R3 cost $0 in AWS.
- **What Cost Explorer billed (read 2026-12-05 UTC, Manuel's OK of 2026-12-04).** One GetCostAndUsage call
  (`ruteo/costo_infra.py`, `resultados/ruteo/cost_explorer.json`): DAILY, UnblendedCost, tag `proyecto=semana19`, by
  tag `componente` and usage type, over 2026-11-28 and 2026-11-29 UTC, no longer Estimated.
  - **Infrastructure: 0.420532 USD** for R1's two deploy-and-teardown cycles: 0.285723 on 11-28 (base 0.126944, datos
    0.158779) and 0.134808 on 11-29 (base 0.065556, datos 0.068586, computo 0.000667). The VPC interface endpoints
    (0.25) and the RDS instance with its storage (0.150645) are 95% of it. Activity 5 deployed its base late on
    2026-11-29 (Guadalajara), without interface endpoints and without datos: its only possible share of these two days
    is part of the base KMS key's prorated 0.005556 on 11-29, so the figure is R1's within that.
  - **Model: 0.929259 USD on 11-29 UTC, the same as R1's spans** (0.041952 + 0.887307 = 0.929259): Claude
    (Haiku 4.5 and Sonnet 4.6 through the Marketplace usage types) 0.912115 and Nova Lite 0.017142.
  - **R0's 0.829645 USD is not in the call**: R0 called Haiku 4.5 from the Mac through the system inference profile
    (`MODELO_ID`), which carries no `proyecto` tag, so the tag filter leaves it out. Its figure stays the spans' one.
  - So activity 4 spent 2.179436 USD in AWS: 1.758904 on the model (spans, R1's part matched by Cost Explorer) and
    0.420532 on infrastructure (Cost Explorer).
