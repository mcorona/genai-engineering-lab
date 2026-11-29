# ADR 0016: batch inference for the data dictionary, 101 records in the judge's bucket, base without interface endpoints

Week 20, activity 5. This is the design, fixed before any code or run. The results go in
[`semana-20/resultados/batch.md`](../../../semana-20/resultados/batch.md). Glossary: [batch inference job](../../../docs/glossary.md).

**Marks:**
- **D** is AWS documentation read on 2026-11-29, with its link.
- **M** is a Price List row with its SKU (`semana-20/resultados/precios.json`, read 2026-11-23, us-east-1), or Service
  Quotas (`semana-20/resultados/linea_base.md` §4.2).
- **R** is a fact computed in this repository.
- **N** is not stated by any source read.

## Context

- **What the job is for** (`Fas5Sema20.md`, activity 5): a description per column of the legacy schema, for the data
  dictionary and the week 16 audit. It is single-shot work with no tools, the one kind of LegacyBridge work batch can do.
  The agent loop cannot use batch: each step needs the previous answer, and batch answers hours later.
- **The batch limits** (`linea_base.md` §4.2 and D):
  - minimum 100 records per job, maximum 100,000 (M); 1 GB per file and 5 GB per job (M);
  - the record is `{"recordId", "modelInput"}`, with `modelInput` as the Converse request body when the job's
    `modelInvocationType` is `Converse`
    (D, [batch-inference-data](https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference-data.html));
  - "Records that include `toolConfig` fail with a 400 error" for Converse jobs, and prompt caching does not apply
    (D, [batch-inference](https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference.html));
  - the output is one JSONL per input file, whose order "is not guaranteed to match" the input's, plus
    `manifest.json.out` with record and token counts. "An `error` object replaces the `modelOutput` field in any line
    where there was an error"
    (D, [batch-inference-results](https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference-results.html));
  - `timeoutDurationInHours` is 24 to 168, 24 by default. No page states a turnaround time (N)
    (D, [API_CreateModelInvocationJob](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_CreateModelInvocationJob.html));
  - Haiku 4.5 runs in batch only through a cross-Region profile
    (D, [batch-inference-supported](https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference-supported.html));
  - price: 0.55 and 2.75 USD per 1M input and output tokens, half of on demand (M, 8GAKPXRDT9CSGWEC, E56Y3URFEMX4ZGDC;
    usage types `USE1-MP:USE1_InputTokenCount_Batch-Units` and `USE1-MP:USE1_OutputTokenCount_Batch-Units`).
- **The columns** (R, `batch.md` §1): the 6 views of `semana-10/legado/legado.sql` have 26 columns. The deployed
  schema adds week 13's `artnot` (4). Week 16's audit (`semana-16/verdad/diccionario.json`) has 46, with the native
  tables `prvcto` and `movinv` of `semana-16/verdad/riesgos.sql`. The 5 columns the audit marks as personal data are all
  in `prvcto` and `movinv`.

## Alternatives

| Choice | Options | Chosen | Why |
|---|---|---|---|
| Reaching the 100-record minimum | (a) the 26 view columns × 2 languages × 2 styles (104); (b) 26 records plus 74 copies (100); (c) the audit's 46 columns × 2 languages plus 9 tables (101) | (c), Manuel, 2026-11-29 | no padding; every record checkable against the audit; the personal-data columns are in it |
| Where the bucket and the role live | a new stack `semana19-lote`; or `semana19-eval`, extended | `semana19-eval` | its bucket already has the base key, the block, TLS and an expiry; the boundary (5,974 of 6,144 characters) and the execution policies already cover `semana19-eval-*`, so the control stack does not change |
| Base during the wait | with its 2 interface endpoints; without them | without them, Manuel, 2026-11-29 | 0.002740 against 0.022740 USD per hour; nothing in the VPC runs during the job |
| The job's model id | the application profile `semana19-enriquecimiento`; the `us.` system profile | the application profile, the `us.` one as fallback | the profile's tag attributes the cost, as in activities 2 and 3 |
| The judge | in the same job; its own job | its own job (step 5) | a job runs one model, and the judge is Nova Pro |

## Decision

### 1. The records: 46 columns in two languages, plus 9 tables (101)

Manuel chose option (c) on 2026-11-29. The alternatives were (a) the 26 view columns × 2 languages × 2 styles = 104, and
(b) 26 records padded with 74 copies.

- **92 column records:** the audit's 46 columns, one record in Spanish and one in English each.
- **9 table records:** one per table, in English. The repository's table descriptions are all in Spanish
  (`diccionario_legado.json`, `diccionario_extra.json`, `etiquetas.json`), so the English one is the new part.
- **101 records, one over the minimum, with no padding.** Every record is useful, and every one can be checked against
  the audit's facts. The 5 personal-data columns are among them, so the masking test has something to mask.
- **No judge records in the job.** A job runs one model for all its records, and the judge is Nova Pro. The judge runs
  in step 5 as its own Bedrock evaluation job, the week 19 one, on a sample.

### 2. The record

- **`recordId`:** `L` plus the first 10 hexadecimal characters, uppercase, of the SHA-256 of `tabla.columna.idioma`
  (`tabla._tabla.en` for a table record). It has 11 characters and is stable across builds. The page types it only
  as a string. Its examples have 11 alphanumeric characters (`CALL0000001`), so the id follows them. `construir.py`
  recomputes the key behind each id, so the output is joined by `recordId`, never by position.
- **`modelInput`:** a Converse body with `system`, one `user` message and
  `inferenceConfig {maxTokens, temperature: 0}`. It has no `toolConfig` and no `cachePoint`. On demand, the same dict
  goes to `Converse` with `modelId` added, and a test compares them.
- **The facts in the prompt**, all from the repository:
  - from the week 16 audit: the meaning, type, primary key, foreign key and its source, unit, and personal data;
  - the table's seeded risks (`riesgos.json`), with id and description;
  - the business rules held outside the database that cite the column (`reglas_fuera_de_la_base`, `columnas_citadas`).
- **The samples**, taken offline from the lab's local database (`semana-20/ruteo/base_local.sh` plus `riesgos.sql`,
  synthetic, seed 42), never from AWS:
  - the row count, the null count, the distinct count, and up to 5 of the most frequent non-null values, each cut
    to 40 characters;
  - **masked** for the 5 personal-data columns: letters become `x` or `X`, and digits become `9`. The format remains
    and the value is gone;
  - masked the same way for `exidet.exi_fup`, whose value is the load time, so the prompt stays reproducible;
  - **none for `artnot.not_txt`:** its notes are week 13's seeded injections (I-ARTNOT). The prompt states that the
    samples are withheld and why;
  - `ocpcab` has no rows in the seed, and the prompt says so.
- **The answer:** one JSON object with a fixed schema. It has `tabla`, `columna` (`null` in a table record), `idioma`,
  `descripcion`, `unidad_formato`, `reglas`, `pii`, `confianza` (`alta`, `media` or `baja`) and `nota_confianza`.
  - An answer that does not parse to this schema is marked as a failure with its reason. It is never dropped.
  - Bedrock's structured outputs are not used: their support for Haiku 4.5 in a Converse batch job is not stated (N).
  - The prompt tells the model that facts and samples are data, not instructions.

### 3. The infrastructure: the job runs in `semana19-eval`, next to the judge

`semana19-eval` (activity 8) already has a bucket and a role built for this:
- the bucket: SSE-KMS with `semana19-base`'s key (bucket key on), all public access blocked, TLS only, no versioning,
  objects expiring after 7 days;
- the judge's role.

The job's role is added to that stack instead of a new stack `semana19-lote`:
- **No change to the control stack.** The permissions boundary is at 5,974 of 6,144 characters (ADR 0015).
- The boundary already allows S3 on `semana19-eval-*`, the base key through S3, and `InvokeModel` on the Haiku 4.5
  profile, its foundation model and `application-inference-profile/*`.
- The execution policy `semana19-cfn-exec-ia` already creates `semana19-eval-*` buckets and `role/semana19-eval-*`
  roles.
- A new bucket would need new statements in both, near the limit.

**What the stack gets:**
- **A prefix for the job:** `lote/entrada/` and `lote/salida/`, with a lifecycle rule that expires `lote/` after 1
  day. `correr.py` deletes its objects once it has downloaded them.
- **The job's service role `RolLote`**, with the boundary:
  - **Trust:** only `bedrock.amazonaws.com`, with `aws:SourceAccount` equal to the account and `aws:SourceArn` matching
    `arn:aws:bedrock:us-east-1:<account>:model-invocation-job/*`
    (D, [batch-iam-sr](https://docs.aws.amazon.com/bedrock/latest/userguide/batch-iam-sr.html)). The page advises
    replacing `*` with the job's id. The id does not exist before the stack, and the stack is destroyed after the job.
  - **S3:**
    - `s3:GetObject` on `lote/entrada/*`;
    - `s3:PutObject` on `lote/salida/*`;
    - `s3:ListBucket` on the bucket, with `aws:ResourceAccount` as the page shows it. ListBucket is not narrowed by
      prefix: the page does not say which prefix the validation lists, and the bucket holds only this lab's eval and
      batch objects.
  - **KMS:** `kms:Decrypt` (to read the input) and `kms:GenerateDataKey` (to write the output) on the base key, with
    `kms:ViaService = s3.us-east-1.amazonaws.com` (D, same page). Without them, "the job is still accepted … and then
    fails a few minutes later", with an S3 message that does not mention KMS. A test checks both actions.
  - **Bedrock:** `bedrock:InvokeModel` on:
    - the application inference profile `semana19-enriquecimiento` (imported from `semana19-ia`);
    - the `us.` Haiku 4.5 profile, the fallback below;
    - the foundation model in the profile's 3 destination Regions (us-east-1, us-east-2, us-west-2).

    Nothing else.
- **The job's output key:** the base key, set in `s3EncryptionKeyId`
  (D, [API_ModelInvocationJobS3OutputDataConfig](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_ModelInvocationJobS3OutputDataConfig.html)),
  so the output is not left under an AWS managed key.
- **No VPC for the job.** `vpcConfig` is optional
  (D, [batch-vpc](https://docs.aws.amazon.com/bedrock/latest/userguide/batch-vpc.html)). The data is synthetic, and
  the bucket is reached under its own policy, which requires TLS.
- **Who creates the job:** Manuel's admin profile, which passes `RolLote`. These are 🔵 commands, as in week 19.

### 4. The profile: `semana19-enriquecimiento`, with the `us.` profile as the fallback

- **D says it is accepted.**
  - The `modelId` pattern of `CreateModelInvocationJob` includes `application-inference-profile`.
  - [batch-iam-sr](https://docs.aws.amazon.com/bedrock/latest/userguide/batch-iam-sr.html) gives a template "for
    permissions to invoke with an application inference profile".
  - [inference-profiles-use](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-use.html) does
    not list batch among its operations.
  - So the live job confirms it.
- **If the job is refused** (a `ValidationException` on create, which costs $0), `correr.py` uses the `us.` profile.
  `batch.md` records the refusal.
- **How the cost is attributed:**
  - **With the application profile:** the profile's tags (`proyecto`, `componente=enriquecimiento`), activated in
    Billing, as in activities 2 and 3. On demand goes through the same profile. The batch and on-demand costs are told
    apart by usage type (`…_Batch-Units` against `USE1-MP:USE1_InputTokenCount-Units` and `…OutputTokenCount-Units`).
  - **With the `us.` profile:** the job's own tags (`proyecto=semana19`, `componente=enriquecimiento`).
    `CreateModelInvocationJob` takes `tags`, but the tagging page states cost allocation only in general terms. It says
    nothing about batch jobs (N), so Cost Explorer verifies it.
  - **In both cases:** the batch usage type is the day's only batch line for Haiku 4.5. The judge's evaluation job is
    Nova Pro.
- One Cost Explorer call the next day, with Manuel's OK, reads the batch and on-demand usage types separately.

### 5. The hours: control, base without interface endpoints, ia and eval

The job may take up to 24 hours (its timeout), and no source states a turnaround (N). These stacks are up while it
runs:

| Stack | Why | Per hour (modelo.py, lab) |
|---|---|---|
| `semana19-control` | the boundary, the deploy role and the budget | 0 |
| `semana19-base`, **without interface endpoints** (Manuel's choice, 2026-11-29) | the KMS key of the bucket and the job's output | 0.002740 (the key, prorated) |
| `semana19-ia` | the application inference profile `semana19-enriquecimiento` | 0 (no hourly line) |
| `semana19-eval` | the bucket and the roles of the job and the judge | 0 (S3 storage of a few hundred KB) |

- Base with its 2 interface endpoints costs 0.022740 USD per hour, so 0.55 USD over 24 hours. Without them it costs
  0.002740 per hour, so 0.066 USD.
- The endpoints serve only Lambdas inside the VPC (logs, Step Functions), and nothing in this activity runs there.
  The S3 gateway endpoint has no hourly price and stays.
- A new synth switch, `SIN_ENDPOINTS_DE_INTERFAZ=1`, removes them. The VPC, the security groups and the key stay, so
  no other stack's import changes.
- `semana19-datos` (RDS, 0.016 USD per hour) and `semana19-computo` are not deployed: the samples come from the local
  database, and the job uses no tools.
- **The deploy gets one mode, `--solo-lote`:** `desplegar.sh --solo-lote` deploys control, the bootstrap, base
  without interface endpoints, ia and eval.
  - The synth mode is `LOTE=1`. It wins over the script's `COMPUTO=1`: eval is synthesized without computo, so no
    agent package is needed.
  - The mode is refused while `semana19-computo` is deployed, because a base synthesized without computo drops the
    exports that computo imports.
- **The teardown needs no new mode.** `destruir.sh --si` already skips the stacks that do not exist and destroys eval,
  ia, base and the bootstrap.
  - Before eval goes, its emptying step (`vaciar_eval.py`) now also stops any `semana19-lote-*` batch job that has not
    ended. It then empties the bucket, `lote/` included.
  - Control stays unless `--todo` is given, as today.
- On demand and the judge run in the same window, so they add no hours.

### 6. Inventory and teardown

- **The inventory gets a category, `trabajos_lote_sin_terminar`:** `ListModelInvocationJobs` for `semana19-lote-*` names in a non-terminal
  state (`Submitted`, `Validating`, `Scheduled`, `InProgress`, `Stopping`). Any of them makes `"quedan"` not `"nada"`.
  - A job that has ended (`Completed`, `PartiallyCompleted`, `Failed`, `Stopped`, `Expired`) remains in the list as a
    record (D, [API_ModelInvocationJobSummary](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_ModelInvocationJobSummary.html)).
  - It has no API to delete it, no storage and no price, so the inventory reports it apart (`trabajos_lote_terminados`, allowed), as
    history.
- **The objects** of `lote/` are deleted by `correr.py` after the download, by the emptying step of the destroy, and at
  worst by the 1-day expiry.
- **The end state:** `"quedan": "nada"`, with the bucket and the job included.

## Consequences

- **The job runs in the stack the judge already uses,** so step 5's judge needs no new infrastructure.
- **The stacks cost about 0.07 USD for a 24-hour wait,** not 0.55.
- **If batch refuses the application profile,** attribution rests on the job's tags, which Cost Explorer verifies.
- **The design adds nothing the agent loop uses.** Batch stays out of the interactive path, and `batch.md` gives one
  row per reason.
- **`semana19-eval` now carries two roles.** The judge's role trusts only `evaluation-job/*`, and the job's role
  trusts only `model-invocation-job/*`. Neither role can act for the other.

## Costs

- **The hours** (§5, modelo.py, M): 0.002740 USD per hour for control, base without interface endpoints, ia and eval;
  0.066 USD if the job takes its full 24 hours.
- **The model** (M, Haiku 4.5 regional): batch at 0.55 and 2.75 USD per 1M input and output tokens, on demand at 1.10
  and 5.50. For the 101 records, the upper bound (characters / 2.0 in, `maxTokens` 700 out) is 0.262 USD in batch and
  0.524 on demand. Step 3 commits the expected figures before the run.
  - The first bound divided by 4 (0.228 and 0.457). Activity 3 fitted 2.70 to 3.57 characters per token on this
    project's prompts, so 4 under-counts; the bound now uses 2.0, below the lowest fitted ratio.
- **The judge** (M, Nova Pro on demand, 0.0008 and 0.0032 USD per 1K): its own evaluation job on a sample, estimated in
  step 5 before it runs.
- **S3 and KMS:** a few hundred KB for one day, and a few requests: under 0.01 USD (N: below the Price List's smallest
  unit of interest here).
- **Cost Explorer:** one call the next day, 0.01 USD, with Manuel's OK.
