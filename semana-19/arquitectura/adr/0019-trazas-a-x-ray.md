# ADR 0019: how the agent's spans reach X-Ray, one trace per question

Week 20, activity 7. This is the design, fixed before the code. The results will go in
`semana-20/resultados/trazas.md`, written at the end of the activity.

**Marks:**
- **D** is AWS documentation read on 2026-12-06, with its link.
- **A** is a read-only API call made on 2026-12-06 with the read-only operator.
- **R** is a fact of this repository.
- **M** is the AWS Price List, with its SKU, as recorded in
  [`linea_base.md` §4.7](../../../semana-20/resultados/linea_base.md).
- **N** is not stated by any source read. The live run measures it.

## Context

- **What the agent writes today (R):**
  - `agente/handler._cerrar` builds the spans after the question ends: one `execute_tool` span per tool call, one
    `chat` span per model call, and one `invoke_agent` span.
  - `agente/exportador.py` checks them against week 17's locked shape (`semana-17/instrumentacion/esquema.py`) and
    writes one JSON line per span to CloudWatch Logs. The EMF metrics of activity 2 ride on the `invoke_agent` line.
  - The spans carry no trace id, no span id, no parent, and no start or end time. Only the model calls have a
    duration (`por_llamada[].ms`).
  - The Lambda asset packages `opentelemetry-api` only (`infra/paquete_agente.py`). It has no OpenTelemetry SDK and
    no exporter.
  - None of the stack's Lambdas has active tracing. The state machine does (`tracing_enabled=True`).
- **The API cannot start the trace (D,
  [http-api-vs-rest](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-vs-rest.html)):**
  - The API is an HTTP API (ADR 0002).
  - The comparison table says "AWS X-Ray tracing": REST API "Yes", HTTP API "No".
  - The Step Functions page says the trace header "is automatically done for you if you are using a HTTP API in API
    Gateway". That claim has no effect here, because the API does not call Step Functions.
- **The OTLP endpoint for traces (D,
  [CloudWatch-OTLPEndpoint](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-OTLPEndpoint.html),
  [CloudWatch-OTLPGettingStarted](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-OTLPGettingStarted.html)):**
  - The URL is `https://xray.<region>.amazonaws.com/v1/traces`. SigV4 is "the recommended authentication method".
  - "The endpoint supports only HTTP and doesn't support gRPC". The payload format is binary or JSON, and the
    compression is gzip or none.
  - The limits per request are 5 MB uncompressed, 10,000 spans and 200 KB per span. Span timestamps can be at most
    14 days in the past.
  - "Make sure Transaction Search is enabled before you use the OTLP Endpoint for traces."
  - The IAM action is **N**, because two pages disagree:
    - "`xray:PutTraceSegments` is the action that authorizes sending spans to the OTLP traces endpoint" (D,
      [xray-opentelemetry-bearer-token](https://docs.aws.amazon.com/xray/latest/devguide/xray-opentelemetry-bearer-token.html)).
    - The Service Authorization Reference lists `xray:PutSpans`, "Grants permission to upload OpenTelemetry spans to
      AWS X-Ray", and links it to the OTLP endpoint page (D,
      [list_awsx-ray](https://docs.aws.amazon.com/service-authorization/latest/reference/list_awsx-ray.html)).
    - `PutTraceSegments`, `PutTelemetryRecords` and `PutSpans` have no resource type there, so only `*` applies.
  - The agent's role gets both actions, and the live run records which one AWS checks.
  - The SigV4 signing name is **N**. The host is `xray.*`, so the design signs as `xray`, and the live run confirms it.
- **Transaction Search is already on (A):**
  - `xray get-trace-segment-destination` returns `CloudWatchLogs`, `ACTIVE`.
  - The `Default` indexing rule is probabilistic at 1%, modified 2026-10-09. That is the documented default: "By
    default you will also index 1% of ingested spans for free as trace summary" (D,
    [CloudWatch-Transaction-Search](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-Transaction-Search.html)).
  - The log group `aws/spans` exists, with 30 days of retention, 0 stored bytes, the standard class and no
    customer-managed key. It is outside the stack's IaC. The logs resource policy `TransactionSearchXRayAccess`
    exists.
  - Transaction Search "is configured for the entire account". This activity changes nothing at the account level.
- **The ADOT Lambda layer (D, [aws-otel Lambda](https://aws-otel.github.io/docs/getting-started/lambda),
  [Application Signals for Lambda](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-Application-Signals-Enable-Lambda.html)):**
  - The legacy Python layer with an embedded collector "is deprecated and is no longer maintained". The current
    layer is the one for Application Signals: `AWSOpenTelemetryDistroPython`, with
    `AWS_LAMBDA_EXEC_WRAPPER=/opt/otel-instrument`.
  - It auto-instruments the function. "To reduce Lambda cold starts, by default only AWS SDK and HTTP
    instrumentations are enabled." No page gives a cold start figure or a size.
  - Application Signals is on by default, and `OTEL_AWS_APPLICATION_SIGNALS_ENABLED=false` turns it off.
  - Version 33 in us-east-1 is 15,123,684 bytes (A, `lambda get-layer-version-by-arn`, `Content.CodeSize`), for
    Python 3.10 to 3.14.
  - For agent observability, `AGENT_OBSERVABILITY_ENABLED=true` applies
    `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true` unless it is already set (D,
    [aws-otel-python-instrumentation README](https://github.com/aws-observability/aws-otel-python-instrumentation)).
- **How the trace context moves:**
  - X-Ray's header is `X-Amzn-Trace-Id: Root=1-<8 hex>-<24 hex>;Parent=<16 hex>;Sampled=<0|1>` (D,
    [xray-concepts](https://docs.aws.amazon.com/xray/latest/devguide/xray-concepts.html)).
  - Inside a Lambda, botocore 1.43.122 adds that header to every AWS call, from the `_X_AMZN_TRACE_ID` variable,
    unless the request already has one (R, `botocore.handlers.add_recursion_detection_header`, registered on
    `before-call`). So `lambda.invoke` with `InvocationType=Event` carries the header.
  - Whether Lambda keeps the same `Root` across an asynchronous invocation is **N**. Neither the Lambda async page
    nor the X-Ray Lambda page says so.
  - Step Functions: "if you're using a Lambda function and/or an SDK, you need to set the `traceHeader` on the
    StartExecution or StartSyncExecution API calls yourself", in the format `Root={TRACE_ID};Sampled={1 or 0}`. It
    also says that "all AWS services use the `X-Amzn-Trace-Id` header", and that the header wins when both are
    present (D, [concepts-xray-tracing](https://docs.aws.amazon.com/step-functions/latest/dg/concepts-xray-tracing.html)).
  - Whether the AgentCore Gateway (path b) carries an incoming trace header to its target Lambda is **N**.
- **A Lambda inside the VPC (R, D):**
  - The tools Lambda has interface endpoints for Logs and Step Functions only, and no internet.
  - An X-Ray interface endpoint exists (`com.amazonaws.<region>.xray`) (D,
    [xray-security-vpc-endpoint](https://docs.aws.amazon.com/xray/latest/devguide/xray-security-vpc-endpoint.html)).
    No page says whether active tracing needs it. It would add an hourly charge, like the two endpoints the stack
    already pays for (ADR 0005, ADR 0006).
- **Bedrock model invocation logging is off (A):** `bedrock get-model-invocation-logging-configuration` returns an
  empty configuration. It is account-wide per region, and it can log the input and output text (D,
  [model-invocation-logging](https://docs.aws.amazon.com/bedrock/latest/userguide/model-invocation-logging.html)).

## Alternatives

| | (a) ADOT Lambda layer | (b) OpenTelemetry SDK and OTLP exporter, with a SigV4 hook | (c) the lab's own OTLP/JSON exporter, signed with botocore SigV4 |
|---|---|---|---|
| New code in the asset | layer of 15,123,684 bytes (A) | `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http` and their dependencies (`protobuf`, `requests`, …) | none: botocore is in the Lambda runtime |
| Cold start | not documented; not measured (not chosen) | not measured (not chosen) | measured in the live run (`Init Duration`) |
| Spans exported | the layer's own spans for every AWS SDK and HTTP call, plus ours only once they are rewritten as SDK spans | ours, once they are rewritten as SDK spans | ours, as they are, after the locked shape |
| Keeping week 17's schema | the layer's attributes are outside the locked shape and would need pinning (like `ATRIBUTOS_SDK`) | the locked shape stays the one door | the locked shape stays the one door |
| Content capture | on by default when agent observability is on (D) | off: nothing writes content | off: nothing writes content |
| Extra charges | Application Signals, unless turned off | none | none |
| Price per trace | spans as logs in `aws/spans`, more spans per question | spans as logs | spans as logs, fewest spans per question |

## Decision

**(c): the agent exports its own locked spans as OTLP/JSON to the X-Ray endpoint, signed with botocore's SigV4. No
layer and no new dependency.**

### (1) Where the trace starts

- The questions Lambda (`consultas/api.py`) gets active tracing, so it is the root of the trace (the HTTP API cannot
  be).
- `POST /consultas` reads its own `_X_AMZN_TRACE_ID`, parses it, and puts it in the asynchronous event as `traza`
  (`{"root", "padre", "muestreada"}`). botocore also sends it as the header of the `Invoke` call.
- A malformed or absent header gives a new trace id (from `secrets`) and no parent. A question is never refused
  because of its trace.

### (2) The asynchronous hop

- The worker reads `traza` from the event and checks it where it enters: `root` is 32 hex digits and not all zeros,
  `padre` is 16 hex digits and not all zeros, and `muestreada` is a boolean. Anything else is dropped, and a new trace
  starts.
- The `invoke_agent` span is the child of `padre`. The `chat` and `execute_tool` spans are children of
  `invoke_agent`.
- The event decides, not the agent's own `_X_AMZN_TRACE_ID`. The event is what the offline test can pin, and it
  holds even if Lambda starts a new root on the asynchronous hop (**N**).
- The agent Lambda also gets active tracing, so its own `AWS::Lambda` segments exist. If their `Root` differs from
  the event's, that is a finding of the live run.

### (3) The spans get ids and times

- Each span gets a span id of 16 hex digits from `secrets.token_hex(8)` and a parent id.
- Each span gets a start and an end time, recorded when the span happens:
  - `invoke_agent`: from the worker's start to `_cerrar`;
  - `chat`: around each model call, where `presupuesto` already measures `ms`;
  - `execute_tool`: around each tool call, in `HerramientasCapadas.llamar`.
- Times are wall-clock nanoseconds for the OTLP fields, and they live outside `attrs`. The locked shape does not
  change: no new attribute.

### (4) Downstream calls carry the question's trace

- Direct path:
  - The agent registers a botocore `before-call` handler on its `lambda` client.
  - The handler sets `X-Amzn-Trace-Id` to the question's `Root`, the `invoke_agent` span as `Parent`, and the
    sampling flag. The parent is the agent's span, not each tool call's: the header is fixed once per question.
  - The same handler is registered on the Bedrock clients, so the model calls also carry the question's trace.
  - The tools Lambda's `AWS::Lambda` segments then join the question's trace.
- Gateway path (b):
  - The MCP client sends the same header, and a W3C `traceparent` made from the same ids, to the gateway.
  - Whether the gateway passes them on is **N**. The live run records what it finds.
- Step Functions:
  - The tools Lambda passes `traceHeader=Root=…;Sampled=…` to `StartExecution`, as the page asks, from its own
    `_X_AMZN_TRACE_ID`.
  - The value is checked first. A malformed value is not sent, and the execution starts without it.
- The tools Lambda gets active tracing, with no X-Ray interface endpoint. If its function segments do not arrive
  from inside the VPC, the trace still has the Lambda service's segments and the agent's `execute_tool` spans. The
  live run records which ones arrive. An endpoint is not added: it costs per hour, and this activity has no OK for it.

### (5) The exporter

- `agente/otlp.py` is pure. It turns the spans that passed the locked shape into one OTLP/JSON
  `ExportTraceServiceRequest`:
  - resource attributes: `service.name` (the agent's name) and `cloud.region`;
  - span attributes: the kept `attrs` only;
  - the status: `ERROR` when `error.type` is set.
- The sender signs the request with `botocore.auth.SigV4Auth` (service `xray`, the Lambda's credentials) and posts it
  once.
- Caps (fail closed):
  - at most 256 spans per question (a question has at most 1 + 2 × the loop's steps);
  - at most 512 KiB per request, against the endpoint's 5 MB;
  - a 3 s timeout;
  - no retry.
  - Over a cap, nothing is sent, and the drop is counted.
- A failed export is logged by error type only. It never changes the answer, as `_vaciar_spans` already does for
  CloudWatch Logs.
- The CloudWatch Logs line stays. The EMF metrics (activity 2) and activity 8's dashboard read it, and X-Ray is an
  added copy.

### (6) Content capture stays off

- No OpenTelemetry auto-instrumentation runs. The only attributes sent are the locked shape's, which has no free
  text (week 17).
- Bedrock model invocation logging stays off. It is account-wide and would store the text.
- A test sends a question and an answer with a known marker through the whole path, with a stubbed transport, and
  checks that the marker is in no byte of the OTLP request.

### (7) CloudWatch generative AI observability

- Its prerequisite, Transaction Search, is already on (A).
- Its "Model Invocations" view needs Bedrock model invocation logging (D,
  [model-invocations](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/model-invocations.html)). With
  all its data flags off, whether it still logs the metadata is **N**. The view is not turned on: (6) wins.
- Its agent views direct agents outside AgentCore to the ADOT SDK or layer (D,
  [observability-configure](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html)).
  Whether plain OTLP spans with the `gen_ai.*` attributes appear there is **N**.
- The live run opens the console on the same questions. `trazas.md` records what it shows that activity 8's
  dashboard does not, and what it costs. It is kept only if it adds something.

### (8) Reading the traces back

- With Transaction Search on, `BatchGetTraces` does not find the traces: "You cannot find traces through this API if
  Transaction Search is enabled since trace is not indexed in X-Ray" (D,
  [API_BatchGetTraces](https://docs.aws.amazon.com/xray/latest/api/API_BatchGetTraces.html), read 2026-12-06).
- The spans are in the `aws/spans` log group (D,
  [Transaction Search](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-Transaction-Search.html)).
  `StartTraceRetrieval` reads them for up to 100 trace IDs and a time range, and `ListRetrievedTraces` returns them,
  in `XRAY` or `OTEL` form, once the retrieval is `COMPLETE` (D,
  [API_StartTraceRetrieval](https://docs.aws.amazon.com/xray/latest/api/API_StartTraceRetrieval.html),
  [API_ListRetrievedTraces](https://docs.aws.amazon.com/xray/latest/api/API_ListRetrievedTraces.html)).
- The trace IDs come from `GetTraceSummaries`, which sees the indexed spans. For the run, the indexing goes from 1% to
  100% and back (Manuel's OK, 2026-12-06), so every question's trace has a summary.
- The read-only operator can do all of it: `ReadOnlyAccess` (version v192) lists `xray:Get*`,
  `xray:StartTraceRetrieval` and `xray:ListRetrievedTraces` (A, read with `semana19-lectura` on 2026-12-06).
- A charge for the retrieval itself is not stated on those pages: **N**, left to Cost Explorer.
- The tool is `semana-20/trazas/en_vivo.py`.

## Consequences

- One question gives one trace: the questions Lambda, the asynchronous hop, the agent's loop, the model calls, the
  tools and the state machine, as far as each service carries the header. Every hop whose continuity is **N** is
  measured and recorded, not assumed.
- The offline tests pin what the lab owns:
  - the parentage across the asynchronous hop, through the event;
  - the header the agent sends downstream;
  - the OTLP request's shape;
  - the absence of content.
- The account-level setting (Transaction Search) and `aws/spans` are outside the stack and stay as they are.
  `aws/spans` has no customer-managed key, which is acceptable because the spans carry no text (users as keyed
  hashes, week 17).
- The tools Lambda's function segments may be missing from the VPC. That is accepted over an hourly endpoint.
- With `TRAZAS_OTLP=on` at synth time, the questions, agent and tools functions get active tracing, and each of their
  roles gets one statement, Sid `TrazasAXRay`, with `xray:PutTraceSegments` and `xray:PutTelemetryRecords`. The
  agent's role also gets `xray:PutSpans`, and so does the permissions boundary. All three only accept `*`.
  - The statement is written by the stack, not by CDK's `tracing` argument: CDK's grant has no Sid, so it would not
    match the register of wildcards (`infra/cdk/excepciones.py`).
  - The cdk-nag IAM5 suppression on each role carries the register's reason. Manuel approved it on 2026-12-06.
  - Nothing else is granted, and nothing to read.
  - With `off`, the default, the templates do not change (`tests/test_infra_trazas.py`).

## Costs

- Per trace: X-Ray traces recorded, 0.000005 USD per trace beyond 100,000 per month (M, `Y6TW3M2TDT7SJYK8`,
  [linea_base §4.7](../../../semana-20/resultados/linea_base.md)).
- Per span: ingestion into `aws/spans` as CloudWatch Logs, 0.50 USD per GB beyond 5 GB per month (M,
  `S8QGXX5R2BKKMDSJ`). The bytes per span are measured in the live run.
- 1% of the spans are indexed by the default rule, 0.00000075 USD per span (M, `FBU5ADNKR93A95EP`).
  During the run every span is indexed (100%), at the same price; the count of spans is measured.
- No layer, no Application Signals, no endpoint and no model invocation logging: 0.
- The run's estimate, with the stack's measured cost per hour and its margin, goes to Manuel before any deploy.
