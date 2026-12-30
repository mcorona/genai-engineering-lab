# The live run on AWS: what it costs, how to run it and what it says

Written on 2026-12-28. **It ran on 2026-12-30.** The results are in [live_aws.md](live_aws.md): all three [defects](defects.md) closed, and the model cost 0.730481 USD (0.703793 for the questions and 0.026688 for the approval check). This page keeps the plan and the steps that were run. The estimate below was for the run before it started; the infrastructure bill was not read.

## What it was expected to cost

| Item | Expected (USD) | High (USD) | Where the figure comes from |
|---|---:|---:|---|
| The 20 test tasks and 2 warm-ups | 0.55 | 0.98 | 0.546 in [week 20](../../semana-20/resultados/optimizado.md) and 0.555 in [week 21](../../semana-21/resultados/cierre.md); high: week 20's pessimistic prediction |
| Calls that correct the language | 0.03 | 0.10 | 3 or 4 expected and 10 at most, at about 0.01 each |
| The list question, 5 more times | 0.12 | 0.24 | 0.024 the last time |
| The approval check | 0.05 | 0.20 | Two questions; high: the limit in its code |
| The infrastructure, 3 to 6 hours | 0.16 | 0.32 | 0.054 per hour |
| Reading the bill, once | 0.01 | 0.01 | The price of one call |
| **Total** | **0.92** | **1.85** | |

- **Limits in the code:** 1.50 USD for the questions and 0.20 USD for the approval check. A question that does not fit is not sent.
- **Prices were not read again** for this estimate.
- **Time:** in week 20, from the deployment to the end of the teardown took about 2 h 20 min.

## What was needed before the run

- Manuel's approval of the cost and of the deployment.
- The code of `main` with no local changes, because the run compares the deployed agent with the repository.
- `aws login --profile manuel-admin`, and `ALERTA_EMAIL` set in the terminal.
- `S19_BUCKET_PLANTILLAS` set to a temporary bucket: the template of the control stack is too large to send directly.

## The steps that were run

Manuel ran them, from the root of the repository.

1. **Build the agent's package and deploy the base.** Wait until the Knowledge Base has read its documents.

   ```bash
   python3 semana-19/infra/paquete_agente.py
   semana-19/infra/desplegar.sh --si
   ```

2. **Deploy the application.** It uses week 20's configuration, plus a wait of 5 minutes for approvals. The last step of the approval check needs that short wait.

   ```bash
   COMPUTO=1 CAMINO_HERRAMIENTAS=directo CACHE_PROMPT=historial PRESUPUESTO_TAREA=techo_semana20 S19_ESPERA_APROBACION_S=300 \
     cdk deploy semana19-computo --exclusively --app "$PWD/.venv-cdk/bin/python $PWD/semana-19/infra/cdk/app.py" \
     --profile semana19-despliegue --region us-east-1 --toolkit-stack-name semana19-cdktoolkit --require-approval never
   ```

3. **Create the test users.** `<pool-id>` is an output of `semana19-computo`.

   ```bash
   .venv/bin/python semana-19/infra/usuarios.py --pool <pool-id> --perfil manuel-admin --si
   ```

4. **Read the plan, which costs nothing, and then run it.** The first command only simulates.

   ```bash
   .venv/bin/python semana-20/defects/run.py
   S19_PERFIL=manuel-admin .venv/bin/python semana-20/defects/run.py --yes
   ```

5. **Run the approval check.**

   ```bash
   S19_PERFIL=manuel-admin .venv/bin/python semana-19/eval/aprobacion_e2e.py --yes --output semana-26/results/live_aws
   ```

6. **Read the verdicts,** offline.

   ```bash
   .venv/bin/python semana-20/defects/run.py --report
   ```

7. **Remove everything, also when a step fails.** The inventory has to say `"quedan": "nada"` (nothing left). Then delete the temporary bucket.

   ```bash
   semana-19/infra/destruir.sh --si --todo
   semana-19/infra/destruir.sh --inventario
   ```

## What the verdicts mean

[run.py](../../semana-20/defects/run.py) writes `live_aws/verdicts.json` with one verdict per defect.

| Verdict | Meaning |
|---|---|
| `closed` | Everything was measured, and nothing shows the defect |
| `open` | Something shows the defect |
| `not_measured` | Nothing shows it, but a question or a step is missing |

| Defect | What closes it |
|---|---|
| The approver's view | The six steps of the approval check pass. Step 3 reads the order before it approves it |
| The language | No answer in the other language, and a pass rate not lower than week 20's by the lab's rule |
| The list | Six right answers out of six |

## Limitations at the time of the plan

- **Six right answers are not a guarantee.** If the list still failed in 2 of every 5 runs, six right answers in a row would happen by chance about 5% of the time.
- **The language check needs enough text.** It cannot tell the language of a very short answer. The verdict says how many English answers it could confirm.
- **It is one run of 20 questions,** with synthetic data and no client. It does not cover Google Cloud.
