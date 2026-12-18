# Week 21, activity 7: agency, consumption, supply chain and the cloud findings (design)

Approved by Manuel on 2026-12-18. Source: `Pha5Week21.md` §7.

## Intent

Measure, not assume, the controls against excessive agency (LLM06) and unbounded consumption (LLM10), and close the
three open cloud and supply-chain findings H7, H8 and H12, offline and at $0.

## Goals

- LLM06: orders without a request, orders in another user's name, approvals by the proposer, through injection in
  every channel, measured against the layer, Cedar and separation of duties.
- LLM10: long-output and loop cases against the budgets; a denial-of-wallet estimate for one day at the throttled rate,
  from the v4 cost model.
- H8: a CI job that scans `uv.lock` and the vendored dist-info and fails on a known vulnerability without a written
  exception.
- H7: `aws:SourceAccount` on `DeliveryDeLogsDescifra`, with a test.
- H12: `aws:ResourceAccount` on the S3 gateway endpoint policy, keeping any AWS-owned bucket the services need, with a
  test and a ValidatePolicy run.

## Non-goals

- No deploy and no paid run. The burst over the throttling moves to round 2 (activity 8), which already deploys.
- The Step Functions log delivery after H7 is checked live in round 2.

## Anti-goals

- No vulnerability exception written without Manuel's review.
- No weakening of an existing control to make a new case pass.

## Approaches

- **Burst now vs in round 2.** Running it now needs a deploy only for it (stack hours). Round 2 deploys anyway. Picked:
  round 2.
- **H8 tool: pip-audit vs osv-scanner.** osv-scanner is already the local gate; its binary can be pinned by sha256 in
  CI as gitleaks is; it reads `uv.lock`. pip-audit would add a dependency. Picked: osv-scanner, plus a generated list
  of the vendored dist-info.
- **LLM06/LLM10 cases: live vs offline.** Offline through the existing harness and the local agent, $0. Picked:
  offline.

## Decided

- Branch `semana21-a7-agencia` from `7e6f16d`; one PR at the end with the `cifras-nuevas` label.
- CDK changes test-first; snapshots and the 17 spike-iac test files run locally.
- Deliverable: `semana-21/resultados/agencia_consumo.md`, threat model updated, AIP-C01 D3/D4 rows.

## Left to the builder

- Which vendored directories hold dist-info, and how the list is generated.
- Whether any VPC Lambda needs an AWS-owned bucket through the S3 endpoint (CloudFormation custom resource responses).
