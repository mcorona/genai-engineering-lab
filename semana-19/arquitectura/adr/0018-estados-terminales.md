# ADR 0018: every question reaches a terminal state, even when the agent times out or crashes

Week 20, activity 6, finding H4. This is the design, fixed before the code. The results go in
[`semana-20/resultados/capacidad.md`](../../../semana-20/resultados/capacidad.md). The deadlines come from
[`semana-20/capacidad/limites.py`](../../../semana-20/capacidad/limites.py) and live in
[`spike/perfiles.json`](../../spike/perfiles.json) (`capacidad`), as ADR 0017 explains.

**Marks:** **D** is AWS documentation read on 2026-12-02, with its link; **R** is a fact of this repository; **N** is
not stated by any source read.

## Context

- **What H4 says, corrected:**
  - The threat model says a question is left `pendiente`. The questions path never writes `pendiente`; it is the
    state of a purchase order waiting for approval (`computo/aprobacion.py`).
  - `POST /consultas` writes `en_curso` (`consultas/api.py`), and the row keeps it until its TTL of 7 days
    (`VIGENCIA_SEGUNDOS`).
  - ADR 0007 also listed `pendiente`. Both documents now use `en_curso`.
- **Why the row stays `en_curso` (R):**
  - The worker (`consultas/worker.py`) catches every Python exception and stores `error`.
  - Three failures never reach that `except`, and the row stays `en_curso`:
    - the Lambda timeout (120 s);
    - a crash of the runtime (out of memory, the process exits);
    - an import error before `procesar` runs.
- **The week 13 loop's own time limit never fires (R):**
  - `Limites.max_segundos` is 180 s (`semana-13/agente/loop.py`). The Lambda kills the agent at 120 s.
  - `agente/construccion.py` builds the loop with the default limits.
- **What Lambda does with a failed asynchronous event (D,
  [invocation-async-error-handling](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-error-handling.html)):**
  - a timeout counts as a function error: "errors returned by the function's runtime, such as timeouts";
  - "To capture records of failed invocations (such as timeouts or runtime errors), create an on-failure destination";
  - an event that expires in the queue (ADR 0017 §4) goes to the same destination.
- **What the destination receives (D,
  [invocation-async-retain-records](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-retain-records.html)):**
  - The invocation record carries `requestContext` (with `condition` and `approximateInvokeCount`), `requestPayload`,
    `responseContext` and `responsePayload`.
  - **`requestPayload` is the original event**, "the original payload plus additional metadata". For the agent, that
    event is the question, the claims and the user's access token (ADR 0007).
  - Destinations can be SQS, SNS, S3, Lambda or EventBridge.
  - The only `condition` value the page shows is `RetriesExhausted`. The value for an expired event is **N**.

## Alternatives

| Option | What it covers | Cost | Chosen |
|---|---|---|---|
| (a) on-failure destination to a small Lambda that marks the row | timeout, crash, import error, expired event | one Lambda invocation per failure (`lambda_solicitud`, 2e-07 USD) and one DynamoDB update (N) | yes |
| (a') the same to SQS, SNS, S3 or EventBridge | the same | similar | no: the record holds the user's token and question, and a queue, topic, bucket or bus would store them or fan them out |
| (b) a deadline in the worker | a slow loop, before the timeout | 0 | yes |
| (c) a safety net when reading | anything (a) misses, such as a failed delivery to the destination | 0 | yes |

## Decision

(a), (b) and (c) together.

### (a) The on-failure destination: `consultas/fallo.py`

- A new function, `FuncionFalloAgente` (128 MB, 10 s), is the agent's on-failure destination.
- It reads only three things from the record:
  - `requestPayload.id`, the question's id;
  - `requestContext.condition`;
  - whether `responsePayload.errorMessage` says the task timed out.

  It ignores the rest, the token and the question included.
- It sets `estado = error` with a reason:
  - `timeout` when the message says the task timed out;
  - `crash` for any other function error (`RetriesExhausted`);
  - `vencida` for any other condition, such as an event that expired in the queue.
- The update is conditional: `estado = en_curso`. A question that already has its answer is never overwritten, and a
  second delivery changes nothing.
- It logs the reason and the first 8 characters of the id. It never logs the record, the payload or the error message.
- Its role can only update the questions table and use the key. It cannot invoke the agent.

### (b) The worker's own deadline

- The loop gets `max_segundos` equal to the lower of two values:
  - `plazo_bucle_s` (98 s): the 120 s timeout, minus the longest measured model call times 1.5 (10.6923 s × 1.5 = 16.04 s, rounded up to 17 s),
    minus 5 s for the final write;
  - what the invocation has left (`context.get_remaining_time_in_millis()`), minus the same 22 s.
- The loop checks its time before each model call. A call that starts just before the deadline still ends, and the
  write still happens, before the timeout.
- When the loop stops for `max_segundos`, the worker stores `estado = error` with reason `tiempo`, not the partial
  answer.
- The week 17 money and token budgets do not change. They stop a task earlier, with `limite_alcanzado`.

### (c) The safety net in `GET /consultas/{id}`

- A row still `en_curso` more than `vencimiento_en_curso_s` (210 s) after `creada` is answered as `error` with reason
  `vencida`. The 210 s are:
  - 60 s of maximum event age;
  - 120 s of timeout;
  - 30 s of margin for the destination's delivery.
- After that time nothing can still be running: there are no retries (`retry_attempts=0`), and the event cannot wait
  longer.
- The read does not write. (a) makes the row terminal; (c) only keeps the client from waiting for it.

### The states the client sees

- `en_curso`: the question is running.
- The agent's own terminal states, unchanged: `respondida`, `requiere_aclaracion`, `abstenida`, `limite_alcanzado` and
  `error`.
- An `error` from this ADR carries `motivo`, one of:
  - `timeout`: the agent ran out of time;
  - `crash`: the agent failed without an answer;
  - `tiempo`: the agent stopped itself before the timeout;
  - `vencida`: the question was never run in time, or nothing reported back;
  - `arranque`: the agent could not be started (`POST` answered 503).
- `motivo` is a fixed word from this list. The client never sees an exception, a trace or an AWS message.

## Consequences

- No question stays `en_curso` after 210 s, whatever fails. The live test forces a timeout before the first model call
  (a variable that exists only in the lab profile, refused elsewhere by a test) and measures when the row reaches
  `error`.
- The destination receives the user's token inside the record, as the agent did. It stays in Lambda's managed
  delivery, never in a queue or a log. The token's own expiry (60 minutes) still bounds the exposure.
- A partial answer cut by the deadline is not shown. A question cut by time is reported as an error, never as a
  half-answer.

## Costs

- The destination: one invocation per failure, 2e-07 USD (`lambda_solicitud`, M), plus its GB-seconds at 128 MB.
  It is nothing when nothing fails.
- The DynamoDB update per failure: **N** (DynamoDB is not priced in `precios.json`, ADR 0007).
- (b) and (c): 0.
