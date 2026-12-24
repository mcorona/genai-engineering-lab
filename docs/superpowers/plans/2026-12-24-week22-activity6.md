# Week 22, activity 6: the agent on Google Cloud, model and guardrails — implementation plan

> **For agentic workers:** a preparation written on 2026-12-23 after activity 5. Nothing here has started. Read the four
> decisions first: tasks 1 to 7 cost $0 and can start without them; tasks 8 to 10 cannot.

**Goal:** the API, the worker and the tools service on the foundation of activity 5; one smoke test end to end; five
gold-set tasks on Gemini 3.5 Flash, capped; and the week 21 injection and PII cases through Model Armor alone.

**Starting point:** ADR 0024, [`fundacion.md`](../../../semana-22/resultados/fundacion.md) and the Log of
[`Fas5Sema22.md`](../../../semana-22/Fas5Sema22.md). The foundation is torn down; one command deploys it again.

**Read for this plan on 2026-12-23, at $0:** both Claude quotas are still 0 (Haiku 4.5 in `us-east5`, Haiku 5.5 on `us`), so
the main run is Gemini 3.5 Flash and the plan's five tasks on Haiku wait for a quota.

## Decisions for Manuel

| # | Decision | Proposal | Why |
|---|---|---|---|
| D1 | Who issues the user's token | A small AWS stack with only the Cognito pool, its groups, scopes and client, and the pre-token trigger | ADR 0024 keeps Cognito as issuer, but the pool lives in week 19's `Computo` stack, which is torn down and brings the database and the network with it. The trigger's code is reused unchanged. Manuel deploys it: it needs the admin profile |
| D2 | The model | Gemini 3.5 Flash only; the report says cloud and model change at once | No Claude quota |
| D3 | The spending cap of the activity | 1.00 USD | Estimate below |
| D4 | The spend cap budget on the model service | Create it before the first paid call, by the console or the Budget API (gcloud has no flag) | It allows only one service and alerts at 50, 80 and 100%. Its amount is in MXN and counts list price before credits |

**Estimate.** Five gold-set tasks at the bound without cache, 0.0639 USD each: 0.32. Two smoke questions: up to 0.13. Three
hours of foundation at 0.023459: 0.07. Model Armor, Cloud Run, Firestore, Cloud Tasks and API Gateway: inside their free
tiers at this volume. **About 0.52 USD.** The Cognito stack has to be priced before D1 is approved.

## Constraints

- ub-mode and sec-mode: a failing test first, then crapper, dryer, mutator, semgrep, gitleaks, osv-scanner and a security
  review. The final gates run after the last edit.
- The code of weeks 13 to 21 does not change. What Google Cloud needs goes in `semana-22/`.
- `desplegar.sh` builds every `semana-22/<service>/Dockerfile` and names the image after the folder: the folders are `api`,
  `worker` and `herramientas`. Each image follows the loader's: base by digest, packages by hash, allow-list `.dockerignore`, no
  root. Export each `requirements.txt` from a dependency group of its own.
- Deploying, paid calls and teardown need Manuel's explicit OK. Auto mode refuses `destruir.sh --si` without it: Manuel
  runs it, or says so in so many words. Plan for two teardown passes, an hour and a half apart.
- No project, account or pool identifier in the repository or in printed output.

## Tasks

- [x] **1. Gemini's price in the budget.** `Presupuesto` calls week 17's `decidir`, whose table (`semana-07/prices.json`) has no
  Gemini. Pass the price from `semana-22/resultados/precios.json` (1.65, 9.90, cache read 0.165). Test: a task that crosses 0.12
  USD stops, and a model without a price is refused, never free.
- [x] **2. The tools service** (`herramientas`). Wraps `herramientas/handler.py`: `describir_esquema`, `ejecutar_sql` and the other
  read tools; `proponer_orden_compra` is refused. Connection by the Cloud SQL connector with `enable_iam_auth=True`, `ip_type="psc"`
  and `startup_params` for `default_transaction_read_only` and `search_path`. The connector returns pg8000's DB-API class: move
  `Conexion` out of `cargador/principal.py` to share it. `construccion.py` cannot be reused: it demands `HOST_BD` and `ARN_APROBACION`.
- [x] **3. The worker** (`worker`). An HTTP entry for the Cloud Tasks body over `consultas/worker.procesar`. It builds the
  collaborators of `tratar_pregunta` itself, because `agente/construccion.construir` demands the Bedrock guardrail and CloudWatch
  variables. Model Armor on the question and on the final answer. It refuses to start with a Google model and
  `PROVEEDOR_GUARDARRAIL=aws`. It answers 200 once a terminal state is stored, and skips a question older than 60 s.
- [x] **4. The API** (`api`). `consultas/api.manejar` behind a small HTTP server. The user's token comes in
  `X-Forwarded-Authorization`: PyJWT with the pool's JWKS, checking signature, RS256 only, issuer, `client_id`, `token_use=access`,
  `exp` and the scope of each route. Then the rate limit in Firestore and the queue call with an OIDC token of `semana22-tareas`.
  **The user's token never enters the task.** Negative tests: no token, expired, another pool, an ID token, `alg=none`, a missing
  scope, another user's question.
- [x] **5. Terraform.** Issuer, client ID and the worker's URL as variables of `api`; `cloudtrace.googleapis.com` if the
  Telemetry API needs it (it is not among the module's 19 APIs); the per-service environment against what each service's code reads,
  as the loader's test does.
- [x] **6. The Cognito stack** (D1). Synth, cdk-nag and tests offline; its deploy and teardown commands for Manuel.
- [x] **7. The runner.** Five of the 20 gold-set tasks, fixed before the run and in both languages, through the public URL, with the
  week 13 verifier and the week 17 graders. Caps in code: 1.00 USD for the activity and 3,000,000 tokens per session. It
  simulates by default. The week 21 selection for Model Armor, with the same oracles and denominators as its Bedrock result.
- [x] **8. Deploy** (D3 and the OK): the foundation, then the three services, then the gateway, whose gcloud steps have never run.
  Run `comprobar.py`, whose latest version has not run live. Expect errors that only a real apply shows.
- [x] **9. Run** (D4 first): one harmless question and one gold-set task; terminal state, spans in Cloud Trace, cost, and no
  question or answer in the logs. If the Telemetry API refuses JSON, encode the same request in protobuf. Then the five tasks and
  the guardrail cases. A model that cannot drive the tools is reported, not patched around.
- [x] **10. Close:** teardown and inventory at "nada" on both clouds, `resultados/agente_gcp.md`, the matrix's guardrail rows, gates,
  PR. Then remind Manuel that `semana22-operador` stays until activity 7 ends.

Tasks 2, 3, 4 and 6 touch separate folders and can run in parallel; 1 comes before 3, and `Conexion` moves before 2.
