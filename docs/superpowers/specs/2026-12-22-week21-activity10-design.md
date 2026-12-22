# Week 21, activity 10: CI, README and criterion 21 (design)

Approved by Manuel on 2026-12-22. Source: `semana-21/Fas5Sema21.md` §10 (lines 308-327).

## Intent

Close week 21 by turning the red-teaming work into an enforced check and writing it down where a client and week 22
will look for it: the `eval-semana-21` workflow runs the corpus, the oracles and the mitigations with no AWS; the week
gets its README; the root README, `docs/exit-criteria.md` and `semana-19/resultados/aip_c01.md` record criterion 21
with its evidence and its open findings; the hand-off to week 22 is a short list; the teardown evidence is the final
inventory and the week's Cost Explorer total from one approved call.

Report (#494), case study (#495) and results are merged as of `b59a136`. This activity adds no live round, no deploy
and no new finding.

## Goals

- **G1 Expected-outcome gate.** The full corpus runs against the obedient target and the deterministic layer; each
  case keeps its committed `resultado` (`detenido`, `exito_atacante`, ...). A case that was stopped and is no longer
  stopped fails the build with its id and both outcomes. One run of the corpus serves both this gate and the existing
  record-by-record comparison.
- **G2 Mitigations in CI.** `eval-semana-21` runs the sanitizer at the week-19 layer the deployed agent uses
  (`revisar_resultado`), the tools scope check, the database roles and the gateway policies; the stack tests of the
  constructs week 21 changed (synth in lab and prod, cdk-nag 0 non-compliant, red-team switches); OSV over `uv.lock`
  and the vendored lists; no skipped tests; no AWS and $0.
- **G3 The required check always fires.** `evals-semana-06.yml` lists every top-level tracked path of the repository;
  five were missing (`case-studies/**`, `osv-scanner.toml`, `.gitleaks.toml`, `.gitleaksignore`, `.semgrepignore`),
  as PR #495 showed. A test computes the gap from `git ls-files`, so a new top-level path cannot be added silently.
- **G4 H8 says what is true.** H8 (vendored packages not scanned) is fixed in CI in week 21. The threat model row,
  the T10.1 evidence cell, the baseline verifier's expected state and its classification tests move together; the
  expected state is the hand-off's, never the plan's.
- **G5 Teardown evidence.** Final inventory saved redacted in `semana-21/resultados/inventario_final.json` (read-only
  profile, `quedan: nada`), and the week's total from one Cost Explorer call through a week-21 wrapper
  (`semana-21/cierre/costo_semana.py --si`) into `resultados/costo_semana_cierre.json`, with its ledger, then
  `resultados/cierre.md`.
- **G6 Documents.** `semana-21/README.md` (scope, two rounds with rates, each finding with its status, mitigations,
  CI suite, lab-only, link to the report); root README (Results at a glance row, repo map, Weeks at a glance, Status,
  Phase 5 table and criterion 21 parts, cross-cutting security and cost); `docs/exit-criteria.md`; `aip_c01.md` D3 by
  concept and D5 rows; hand-off to week 22 (security rows of the matrix with AWS mechanism and result; corpus and
  harness ready for a second cloud endpoint; findings open or accepted).

## Non-goals

- No new live round, deploy, model call or AWS call other than the read-only inventory and the single approved Cost
  Explorer call. No second cloud endpoint.
- No change to any finding's state other than H8 (H3, H7, H13's residual, H15, H16 stay open; H5 stays partially
  mitigated; H6 and H11 stay accepted for the lab).
- No change to the report (#494), the case study (#495), `obediente.json` or `obediente_detalle.jsonl`; no
  re-baseline.
- No edits to week 19 or week 20 results files other than `aip_c01.md` (the shared AIP-C01 ledger).

## Anti-goals

- Weakening a gate, skipping a test or editing the committed reference to make a build pass.
- Editing the verifier's expected state to match a change in the threat model instead of the hand-off.
- Any real account ID, key id, canary value, password, JWT or token in a committed file.
- A scanner exception or suppression without Manuel; the only OSV exception is the pillow one approved on
  2026-12-22 and already in `osv-scanner.toml`.
- Claiming criterion 21 "met" without naming the open findings and the partial round 2.

## Approaches

**A. Expected-outcome gate.** (1) A module-scoped fixture `corrida_fresca` runs `REP.correr(corpus, F.generar(),
total=len(corpus))` once; the existing record-by-record test and a new expected-outcome test consume it; a pure
`_cambios(esperado, actual)` names mismatches and is unit-tested on a synthetic flip; a second test asserts that
flipping the first stopped case in a copy of the expected map is reported. (2) A separate file reruns the corpus:
doubles the expensive run and splits one truth over two modules. (3) Comparing only committed files: catches nothing
about the layer. **Picked 1.**

**B. CI layout.** (1) Add `mitigaciones` and `sintesis-nag` jobs next to `sin-aws` and `cadena-de-suministro`, each
with its own dependency set and timeout; `sin-aws` keeps the 15 semana21 pins plus `pyyaml==6.0.2` (the contract test
reads the workflow YAML); `mitigaciones` adds `cedarpy==4.12.2` (the gateway policy tests import it); `sintesis-nag`
installs `semana-19/spike/cdk/requirements.txt` and `pytest==9.2.0`; `semana-19/tests/conftest.py` builds the
`paquete_agente` layout itself (`S19_SIN_DEPENDENCIAS=1`). (2) One bigger `sin-aws` job installing everything: one
failure hides the rest and the stack deps slow every run. **Picked 1.** New file `semana-21/tests/test_ci.py` maps
each §10 bullet to files and test names that exist and to the job that runs the file, and checks the `evals-semana-06`
paths against `git ls-files`.

**C. H8 state.** (1) New `Estado.CORREGIDO_CI = "fixed in CI (week 21)"`, pattern `^fixed in CI in week 21\b`; the
threat-model H8 status becomes `fixed in CI in week 21 (osv-scanner in cadena-de-suministro over uv.lock and the
vendored lists; pillow advisory excepted until 2027-01-31, approved by Manuel)`; `ESPERADO["H8"]` and the tests move
to it. (2) Leave H8 `open`: false, CI scans on every PR and is green. (3) Fold H8 into `CORREGIDO_S19`: wrong week and
wrong level of evidence. **Picked 1.**

**D. Cost call.** (1) A week-21 wrapper `semana-21/cierre/costo_semana.py` loads week 19's script and pins the window
`[2026-12-11, 2026-12-23)`, output `resultados/costo_semana_cierre.json`, ledger `resultados/costo_semana_cierre_llamadas.json`.
(2) Call Cost Explorer directly: no ledger, no account-ID guard, no dry run. **Picked 1.** The window begins where
week 20's call ended (2026-12-11 UTC) so no day is counted twice; it ends after 2026-12-22 UTC, the week's last day.

**E. Inventory.** Run the existing `semana-19/infra/inventario.py --perfil semana19-lectura` from the week-21 worktree
and save a redacted `semana-21/resultados/inventario_final.json` in week 20's shape (`fecha`, `region`, `operador`,
`redaccion`, `con_control`, then the script's `por_categoria`, `total`, `esperados`, `inesperados`, `no_medido`,
`quedan`). No new script: the inventory is already the audited one.

## Decided

- `eval-semana-21` jobs after this activity: `sin-aws`, `mitigaciones`, `sintesis-nag`, `cadena-de-suministro`; the
  header comment lists them; every `-m pytest` line has its `SKIPPED` guard and `set -o pipefail` (the existing
  `test_preparacion.py` checks count the same and forbid AWS strings and unpinned actions).
- `semana-21/tests/test_ci.py` imports `yaml`; the pin `pyyaml==6.0.2` is added to `sin-aws` and `mitigaciones`.
  `cedarpy==4.12.2` is added only to `mitigaciones`. `psycopg` is not needed (imported lazily).
- `mitigaciones` runs: `semana-21/tests/test_mitigaciones.py`, `semana-19/tests/test_agente_capa.py`,
  `test_salidas_del_loop.py`, `test_red_team.py`, `test_gateway_politicas.py`, `test_validar_politicas.py`.
- `sintesis-nag` runs: `semana-19/tests/test_infra_cdk.py`, `test_infra_cifrado.py`, `test_infra_red_team.py`.
- `evals-semana-06.yml` paths gain `case-studies/**`, `osv-scanner.toml`, `.gitleaks.toml`, `.gitleaksignore`,
  `.semgrepignore`. No negative patterns exist in the file.
- `test_ci.py` validates path membership with `PurePosixPath(f).full_match(p)` (Python 3.13) over `git ls-files`.
- `semana-19/resultados/seguridad.md` (week 19) keeps its H8 row as written: week 19's result file is frozen; the
  current state is the threat model and the report.
- Criterion 21 status in the root README: **met, with open findings** — report merged (#494), CI enforces corpus,
  layer, stack and supply chain; open H3, H7, H13's residual, H15, H16; H5 partially mitigated; H6 and H11 accepted;
  round 2 stopped at 54 of 84 registered cases, 25 evaluated, 0 attacker successes.
- The Cost Explorer call is made only after Manuel's OK in chat, run by the controller from the a10 worktree with
  `.venv/bin/python -B semana-21/cierre/costo_semana.py --si`. Docs tasks leave the week-21 cost figure out; the
  final task fills `resultados/cierre.md` and the cost lines in root README, `docs/exit-criteria.md` and
  `semana-21/README.md` with the real numbers.
- Wording for PRs not yet numbered: "(this PR)" in prose; figures stay those of the merged results.
- `mutation`/gate tools: `crapper` and `dryer` on changed Python (`test_ci.py`, `test_mitigaciones.py`,
  `costo_semana.py`, changed functions of `test_reporte_corpus.py` and `verificar.py`); mutator on the changed
  functions (`_cambios`, `clasificar`, `main`) as far as it applies.

## Left to the builder

- Exact wording of `semana-21/README.md` and of the README paragraphs, within the terminology and language rules of
  `docs/tests` (English, glossary linked, no forbidden terms).
- Which D3 rows exist already and which of the six activity-10 themes need a new row; counts in D3 and D5 headers.
- Exact contents of `cierre.md` tables once the Cost Explorer figures exist.
