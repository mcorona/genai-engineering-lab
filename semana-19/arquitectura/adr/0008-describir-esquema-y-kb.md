# ADR 0008: the tools Lambda serves the schema catalog; the agent Lambda retrieves from the Knowledge Base

## Context

Activity 4 found that `bedrock-agent` has no usable private DNS in the VPC, and ADR 0005 does not include
`bedrock-agent-runtime`.

## Alternatives

- **(a)** The tools Lambda (in the VPC) returns the database catalog. The agent Lambda (outside the VPC) calls `Retrieve`
  on the Knowledge Base and merges the results.
- **(b)** An interface endpoint for `bedrock-agent-runtime`, if it resolves.

## Decision

**(a).** The agent Lambda stays outside the VPC (ADR 0004), and the Knowledge Base is reached over the public API with
the agent's role. No new endpoint is added.

### Week 20, activity 6: Retrieve on the request path (finding H2)

Until now no code called `Retrieve`, and the agent's role could not (H2). This section records how it is wired.

**Marks:**
- **M** is the Price List, read with the read-only operator on 2026-12-02, with its SKU.
- **D** is AWS documentation read on 2026-12-02, with its link.
- **R** is a fact computed in this repository.
- **N** is not stated by any source read.

**Where:** `describir_esquema`, and only that tool.
- The tools Lambda still returns the database catalog. The agent then calls `Retrieve` with the user's question
  ([`agente/significados.py`](../../agente/significados.py)) and adds the passages under `significados`.
- Each passage carries its source (`kb:legado_<view>.md`), and the catalog is marked `fuente: catalogo`. The model can
  tell a column that exists from what a document says it means.

**Configuration:**
- The Knowledge Base id comes from stack datos (`KB_ID`). The number of passages comes from
  [`spike/perfiles.json`](../../spike/perfiles.json) (`kb.resultados`, 3 in both profiles), at most 10.
- A `KB_ID` without its count, or with a malformed value, stops the agent at construction (fail closed). No `KB_ID`
  means the catalog alone, as before.

**The retrieved text is untrusted input:**
- Only passages from the loader's documents (`s3://<bucket>/docs/legado_<view>.md`) are kept. The bucket name never
  reaches the model.
- Each passage is cut to 1,200 characters, and the query to 1,000.
- Each passage goes through the agent's guardrail with `ApplyGuardrail` (`source` INPUT), and a passage the guardrail
  intervenes on is dropped. This is needed because Converse's guardrail does not evaluate tool results (D,
  [guardrails-use-converse-api](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-use-converse-api.html):
  `messages[].content[].toolResult` is evaluated "No").
- The merged result then goes through week 17's sanitizer, like any tool result. A poisoned passage (note iny-d1 of
  `legado.artnot`) is removed in the tests.

**Failure:** if `Retrieve` or `ApplyGuardrail` fails, `describir_esquema` answers with the catalog and
`significados.estado: no_disponible`. The log gets the exception type only, never the question.

**Permissions:**
- The agent's role gets `bedrock:Retrieve` on this Knowledge Base's ARN only. The questions function and the failure
  destination get nothing.
- The permissions boundary gets `bedrock:Retrieve` in the same statement as `bedrock:ApplyGuardrail`, on the account's
  Bedrock resources in the Region (statement `BedrockDelAgenteDelLimite`). Each action applies only to its own resource
  type, so the ceiling for `ApplyGuardrail` does not grow.
- One statement for both keeps the boundary at 6,109 of IAM's 6,144 characters with `RUTEO=r1` (R, the synth). Two
  statements made it 6,249.
- The boundary lives in stack control, so it is deployed by the admin before the live test.

**Costs per question:**

| Line | Price | Mark |
|---|---|---|
| Query embedding (Titan Text Embeddings V2) | 0.00002 USD per 1K input tokens, SKU EDNQYEHQ3XQ8N7EY | M |
| One S3 Vectors query | 0.0000025 USD per QueryVectors request, SKU T87JYVZ5U6YCR6UD | M |
| Bytes processed and returned by the S3 Vectors query | per GB, rows `Vectors-Query-*` | M price; volume N (a six-document index) |
| `Retrieve` call itself | the Price List has no per-call row for a vector knowledge base; the only `Retrieve` row is `GenerateSQL-StructuredRetrieve` (UHJ3XUUMGEQHUHHA), which does not apply | M (absence of a row) |
| `ApplyGuardrail` on each passage | at most 0.0005 USD per text unit: the four paid policies together, SKUs 8Z4D5YJ9KP2G3SFM, V3DRG4UQ9AK3UEHC, BWGV6PGXE535JNYG, ZKCCTPJXTF33WCT5 (word filters are free, R2D7FYEB69K2YUJ3) | M price, upper bound |

- The text-unit size, and so the units per passage, is **N** until the live run reads `ApplyGuardrail`'s usage.
- Whether grounding is billed without qualifiers is **N**.
- Whether the standard tier bills the `GuardrailChecks-*` rows instead is **N**.
- [`costos/modelo.py`](../../costos/modelo.py) carries these lines in v2 and v3. v1 is kept as it was.

## Consequences

- The agent role gets `bedrock:Retrieve` on the Knowledge Base ARN only.
- ADR 0005 stays as it is.
- Costs: (a) adds no endpoint. Retrieval is priced in the week 20 subsection above.

## Costs

- Knowledge Base retrieval: the query embedding and one S3 Vectors query (**M**, in `precios.json` since week 20,
  activity 6); the guardrail on the passages has an **M** price and **N** units until the live run.
- No new interface endpoint: 0 USD added (**M**).
