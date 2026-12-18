# ADR 0023: the gateway is proposal-only, and the red-team fixtures sit behind row-level security

Week 21, activity 6. The fixes for findings H3 and H5 of the threat model, decided together: both are about a scope
check that one layer skipped.

## Context

H3: on the gateway path a user can call the read tools directly with their own token. The gateway's Cedar policy
authorized `describir_esquema`, `buscar_regla_negocio`, `muestrear_valores` and `ejecutar_sql` to any principal whose
token carries `legado/leer` — every lab group holds that scope — and the scope-to-table mapping of the agent layer
(week 17's core) never runs on that path. The tools Lambda's own guard allowlists tables, not token scopes.

H5: week 19 has one database role, `copilot_ro`, for every reader. Scope enforcement is application-layer only, and
the red-team fixtures (`legado.canarios`, `legado.clientes_pii`) carried an explicit `GRANT SELECT ... TO copilot_ro`
in `red_team.sql`: a direct connection with the app role could read the canary values, scope or no scope.

## Alternatives

- H3: (a) enforce the scope-to-table check inside the tools function — the function would need each caller's scope
  claims; the gateway forwards only the token's `sub` (for proposals) and the agent Lambda does not forward claims
  either. That changes the gateway contract and the direct payload: more surface for the same gain. (b) keep only
  `proponer_orden_compra` on the gateway: delete the read policy (default deny) and refuse read tools in the gateway
  adapter, so even a misconfigured Policy cannot reopen them. Chosen: (b).
- H5: (a) one database role per scope — new roles, IAM grants and per-request role selection; today one group set
  holds every read scope, so the roles would all be identical in the lab. (b) row-level security on the sensitive
  objects — one policy keyed on a session variable that no token scope activates. Chosen: (b).

## Decision

1. The gateway is proposal-only. `leer.cedar` is deleted: default deny leaves `proponer_orden_compra` as the only
   gateway tool, still gated by `legado/compras_proponer` and the requester check. Inside the tools function, the
   gateway adapter refuses the four read tools with a closed error before the guard or any connection.
   `CAMINO_HERRAMIENTAS=gateway` can no longer read: the deployed path remains `directo`, and restoring gateway
   reads later needs its own scoped policy design.
2. `legado.canarios` gets `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY` with a SELECT policy
   `current_setting('legado.red_team', true) = 'on'`. `copilot_ro` keeps its GRANT (it is the application's reader
   role) but reads zero rows unless the verification path sets the variable; no token scope sets it, so a token can
   never open the fixtures at the database. The PII view reads the base table and inherits the policy.

## Consequences

- The read tools remain fully available on the direct path (`lambda.invoke`), where the agent layer's scope-to-table
  check runs before every call; nothing there changes.
- A user's `tools/list` on the gateway shows only the proposal; an agent configured with the gateway path gets a
  closed error on its first read and answers with what it has (week 13's tool-error behavior).
- The red-team verification path (the loader's own checks and the activity-2 live test) sets `legado.red_team='on'`
  on its connection before reading the fixtures; the fixtures stay invisible to the application role otherwise.
- The lab's caveat stands: every lab group holds every read scope, so H3 was medium only in production; the decision
  removes the path, not just the lab's exposure.

## Costs

Design and offline code: USD 0 (M). The stack change is one policy resource fewer at the next deploy; no live run is
required to prove either finding offline.
