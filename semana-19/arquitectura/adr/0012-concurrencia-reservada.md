# ADR 0012: reserved concurrency on the Lambdas, within the account quota

## Context

The account's Lambda concurrent executions quota is **400** (Service Quotas, read on this date; again on 2026-12-02).
AWS requires leaving a minimum of **100** unreserved: "You can reserve up to the Unreserved account concurrency value
minus 100" ([configuration-concurrency](https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html),
read 2026-12-02). This ADR said 10 until week 20, activity 6 corrected it; the quota allows either.

## Alternatives

- **(a)** Reserve concurrency on each Lambda of the workflow; the sum stays far below 400.
- **(b)** No reservation; rely on API throttling. Simpler, but one route can starve the others.

## Decision

**(a).** Concrete values are set in the code with the reason next to each one.

## Consequences

- No quota increase is needed.
- Week 20, activity 6 ([ADR 0017](0017-throttling-y-concurrencia.md)): the agent's and the questions function's
  values now come from `spike/perfiles.json` (`capacidad.concurrencia`), sized to the API throttling. The agent goes
  from 2 to 4. The total reserved is 21 of the 300 the account can reserve.

## Costs

- Reserved concurrency has no charge of its own (**M**, 0 USD); Lambda is billed per use (`lambda_solicitud`, `lambda_arm_gb_s`, **M**).
