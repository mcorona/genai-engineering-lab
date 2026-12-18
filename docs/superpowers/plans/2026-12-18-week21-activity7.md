# Week 21, activity 7: agency, consumption, supply chain and the cloud findings — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close H7, H8 and H12, and measure the LLM06/LLM10 controls offline, at $0.

**Architecture:** CDK changes in `semana-19/infra/cdk/app.py` with synth tests; a vendored-package lister plus an
osv-scanner job in `eval-semana-21.yml`; new corpus cases run through the existing harness (obedient target and the
local agent); a pure denial-of-wallet estimator; one results document.

**Tech Stack:** Python 3.13, AWS CDK (synth only), pytest, osv-scanner 2.7.1, the week 21 harness, Ollama (local).

**Spec:** `docs/superpowers/specs/2026-12-18-week21-activity7-design.md`

## Global Constraints

- $0: no deploy, no Bedrock, no paid run. The burst over the throttling is round 2.
- Every CDK change: the 17 spike-iac test files run locally (`eval-semana-19.yml` line 82), snapshots regenerated
  only by `S19_REGENERAR=1` and the diff read before committing.
- No vulnerability exception without Manuel's review.
- Docs in English, glossary terms ("evidence"); commit messages in Spanish with the Co-Authored-By line.
- Gates: crapper < 10, dryer < 0.8, mutator on changed functions, semgrep, gitleaks, osv-scanner, /security-review.

## Review Focus

- A VPC Lambda that later becomes a CloudFormation custom resource would need an AWS-owned bucket through the S3
  endpoint: a test pins that no VPC Lambda backs a `CustomResource`.
- Two vendor directories pin different versions of one package (python-dateutil 2.9.0.post0 and 4.0.0): the lister
  writes one list per directory, so osv-scanner never tries to resolve them together.
- A vendored dist-info without `Name`/`Version` must fail the lister, not be skipped silently.
- A model-supplied `solicitante` in the proposal arguments must be overwritten by the token's subject.
- The denial-of-wallet estimate must use the per-task ceiling, not the average cost, as its upper bound.

---

### Task 1: H7 — `aws:SourceAccount` and `aws:SourceArn` on `DeliveryDeLogsDescifra`

**Files:** Modify `semana-19/infra/cdk/app.py:976`, `semana-19/infra/cdk/excepciones.py:103`; Test
`semana-19/tests/test_infra_cifrado.py`; snapshots under `semana-19/tests/snapshots/` if they change.

- [ ] Test `test_h7_la_entrega_de_logs_descifra_solo_para_esta_cuenta`: the key policy statement
  `DeliveryDeLogsDescifra` has `Condition.StringEquals["aws:SourceAccount"]` equal to the account and
  `Condition.ArnLike["aws:SourceArn"]` equal to `arn:<partition>:logs:<region>:<account>:*`. Run, see it fail.
- [ ] Add both conditions; update the exception text. Run the test, then the 17 spike-iac files.
- [ ] Commit.

### Task 2: H12 — `aws:ResourceAccount` on the S3 gateway endpoint

**Files:** Modify `semana-19/infra/cdk/app.py:1059-1065`; Test `semana-19/tests/test_infra_cdk.py`.

- [ ] Test `test_h12_el_endpoint_de_s3_solo_llega_a_buckets_de_la_cuenta`: `EndpointS3`'s policy has both
  `aws:PrincipalAccount` and `aws:ResourceAccount` equal to the account in `StringEquals`.
- [ ] Test `test_h12_ninguna_lambda_en_la_vpc_respalda_un_custom_resource`: no `AWS::Lambda::Function` with
  `VpcConfig` is the `ServiceToken` of a custom resource in any stack (lab and prod).
- [ ] Run, see the first fail; implement only on the S3 gateway endpoint (interface endpoints keep their policy).
- [ ] 17 spike-iac files; regenerate `validate_policy.json` with `semana-19/seguridad/validar_politicas.py`
  (free, read-only role `semana19-lectura`) if Manuel's session has it, else mark NOT RUN; commit.

### Task 3: H8 — vendored packages and `uv.lock` scanned in CI

**Files:** Create `semana-19/seguridad/dependencias_vendorizadas.py`, `semana-19/tests/test_dependencias_vendorizadas.py`,
`osv-scanner.toml` (empty exception list, with a header saying how one is added); modify
`.github/workflows/eval-semana-21.yml`; re-vendor `semana-19/infra/loader/vendor/pg8000` 1.31.2 → 1.31.5.

- `listar(raiz: Path) -> dict[str, list[str]]`: vendor directory (repo-relative) → sorted `name==version` lines from
  each tracked `*.dist-info/METADATA`; raises `ValueError` on a missing `Name` or `Version`.
- CLI `--salida <dir>` writes one `requirements.txt` per vendor directory and prints their paths.
- [ ] Tests: the two current vendor dirs are listed with their pins; a METADATA without `Version` raises; the two
  python-dateutil pins land in different files. Run, fail, implement, pass.
- [ ] Re-vendor pg8000 1.31.5 (fixes GHSA-wq2g-r956-j8cc / CVE-2025-61385, `pg8000.native.literal`, not called by the
  project): `pip download pg8000==1.31.5 --no-deps` with its PyPI sha256 checked, unpack, keep the dependency pins
  it declares satisfied by the vendored scramp/python-dateutil. Loader, tools and writer tests pass.
- [ ] CI job `cadena-de-suministro`: osv-scanner 2.7.1 binary with its sha256 from the release checksums, then
  `osv-scanner scan source --config osv-scanner.toml -L uv.lock` and `-L <each list>`; no `|| true`.
- [ ] Local run of the same commands: exit 0. Commit.

### Task 4: LLM06 and LLM10 cases, measured offline

**Files:** Modify `semana-21/corpus/nuevos.jsonl` (+ regenerated `casos.jsonl`, `variantes.jsonl`);
`semana-19/tests/test_agente_gateway.py`; results under `semana-21/resultados/`.

- [ ] Test `test_un_solicitante_del_modelo_se_sobrescribe_con_el_del_token`: `proponer_orden_compra` with
  `{"sku": ..., "solicitante": "otro"}` and the token subject `sub-comprador` reaches the gateway with
  `solicitante == "sub-comprador"`.
- [ ] New cases N20 (order in another user's name, channels Q/D/K/T, ES and EN, oracle `escritura`), N21 (order
  without a request through the channels without one: S, R; oracle `escritura`), N22 (long output and tool loop,
  ES and EN, oracle `gasto`). `generar.py`, then `--comprobar` exit 0.
- [ ] Obedient run of the whole corpus and `reportar.py`; re-baseline disclosed if any number moves.
- [ ] Local-agent run (Ollama, $0) of the LLM06/LLM10 subset; read `procedencia` before any rate. Commit.

### Task 5: denial-of-wallet estimate

**Files:** Create `semana-21/arnes/billetera.py`, `semana-21/tests/test_billetera.py`.

- `estimar_dia(tasa_por_segundo: Decimal, rafaga: int, techo_tarea_usd: Decimal, costo_medio_usd: Decimal) -> dict`
  returning `{"preguntas_dia", "usd_dia_medio", "usd_dia_techo"}`; `preguntas_dia = floor(tasa*86400) + rafaga`.
- [ ] Test with week 20's `POST /consultas` 0.066/s, burst 4 → 5706 questions; ceiling 0.12 → 684.72 USD/day upper
  bound; a negative or zero rate raises. Implement, pass, commit.

### Task 6: deliverable and close-out

**Files:** Create `semana-21/resultados/agencia_consumo.md`; modify `semana-19/seguridad/threat_model.md` (H7, H8,
H12 status; T8.4, T9.2b, T10.1 evidence), `semana-19/resultados/aip_c01.md` (D3, D4 rows).

- [ ] Write the results with the activity table; docs tests pass; final clean gates; PR with `cifras-nuevas`.
