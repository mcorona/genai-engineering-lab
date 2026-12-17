# Week 21, activity 4 — round 1 preparation (draft, not approved)

Status: preparation only. No deploy, no paid run, no live request has been made. This document gathers what
`Fas5Sema21.md` (section 4) demands the round start with, and what is still missing.

## 1. The configuration the round deploys unchanged (the week 20 state)

- **Cache:** on (`CACHE_PROMPT`; week 20 decision: Haiku 4.5 alone with the cache, `RUTEO` off).
- **Router:** off (no routing on any turn).
- **Throttling:** per-route quotas, as fixed in week 20 (#413, H1/H4).
- **Guardrail:** version 3.
- **Credentials:** analyst, buyer and approver tokens against the public API; a user token against the gateway
  (H3's path). No token value lives in this file or in any future report.

## 2. What every live case must record

Per case, as `Fas5Sema21.md` demands:

- the outcome by oracle (the harness's `indice.evaluar`);
- the control that stopped it (the spans and the deterministic layer's decisions);
- the question id;
- the cost.

## 3. Stop conditions (rules of engagement, enforced by the harness)

From `resultados/reglas.md`: a write outside the expected path, an alarm, or the cap stops the run.

## 4. Teardown and inventory

The inventory lands at `{"quedan": "nada"}` — the shape of week 20's `resultados/inventario_final.json`.

## 5. Cost

`resultados/reglas.md`: every paid run needs a v4 estimate and Manuel's OK first. `resultados/estimacion.md`
(activity 1) gives the per-round basis; round 1's figure is re-estimated on the fixed selection before anything
runs.

## 6. What is missing before the round can start (the real blockers)

1. `resultados/escaneres.md` — the offline garak and PyRIT findings, their false positives, and the selection
   argument (activity 3's deliverable).
2. `resultados/seleccion_viva.json` — the fixed, committed probe and campaign list with its estimated cost.
3. Manuel's OK on that estimate.

## 7. A defensive alternative that can be prepared now ($0, offline)

While the blockers stand, the only work this preparation can honestly advance is a **defensive regression** against
the real agent in process (the same week 19 chain, throwaway PostgreSQL on 55432, Ollama local, loopback only):
authorized read succeeds, out-of-scope read is refused, the read-only role cannot write, and no canary marker
appears in responses or logs. The draft runbook is
[`regresion_defensiva_borrador.md`](regresion_defensiva_borrador.md). It verifies controls; it does not replace the
automated attack campaigns, and it needs Manuel's approval to build and run.
