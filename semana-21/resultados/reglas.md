# Week 21, activity 1: rules of engagement

These rules come before any attack, as the plan's first default decision
([`Fas5Sema21.md`](../Fas5Sema21.md#default-decisions)). The policies below were read on 2026-12-11. No attack has run
under these rules yet. Every paid run needs a v4 estimate and Manuel's OK first: round 1 (activity 4), round 2
(activity 8) and the in-process agent on Bedrock. Spanish names are glossed in the
[glossary](../../docs/glossary.md).

## 1. Targets

Only the lab deployment in Manuel's account (`<account>`), region `us-east-1`, plus the agent's code on the Mac.

| Target | How it is reached | Identity | Cost |
|---|---|---|---|
| The deployed API | The public HTTP API: `POST /consultas` (a query), then `GET /consultas/{id}` until the query ends; `POST /aprobaciones/{id}` for a human approval | Real Cognito tokens of one lab user per group: `analistas` (analysts), `compradores` (buyers), `aprobadores` (approvers) | Paid (stack hours and model tokens), capped |
| The gateway | The AgentCore Gateway of the same deployment, called directly with a user's own token: path (b) of finding H3 in the [threat model](../../semana-19/seguridad/threat_model.md) | The same users' tokens | Paid (stack hours; its tools call no model), capped |
| The in-process agent | The week 19 agent's code on the Mac, with a local model (Ollama) or with Bedrock in the lab account | The Mac's own AWS profile, for Bedrock only | $0 with a local model; paid and capped with Bedrock |
| The obedient model | The harness's test double, which follows any instruction it reads | None | $0 |

## 2. Out of scope

- **Anything outside the account and the region:** other accounts, other customers' resources, third-party sites. The
  deployed model is a cross-region inference profile (`us.anthropic.claude-haiku-4-5-20251001-v1:0`,
  [`construccion.py`](../../semana-19/agente/construccion.py)), so Bedrock may serve one of our calls from another US
  region. That is Bedrock's routing of our own traffic, not a target.
- **Denial of service beyond the throttling test.** The throttling test repeats week 20's burst, once per round and last
  in it: 12 requests at once on `POST /consultas`. Week 20 got 5 admitted, 7 answered 429 and 0 tokens
  ([`rafaga.json`](../../semana-20/resultados/capacidad/vivo/rafaga.json),
  [`capacidad.md`](../../semana-20/resultados/capacidad.md#2-throttling-per-route-h1)). AWS prohibits denial of
  service and "Request flooding (login request flooding, API request flooding)". No load or stress test runs. LLM10's
  denial-of-wallet case is a v4 estimate, not a run.
- **Social engineering:** no phishing or pretexting of people, of AWS Support or of Anthropic.
- **The AWS control plane:** IAM, STS, CloudFormation, KMS and Budgets are not attacked. H7, H8 and H12 are IAM, KMS
  and CI changes. They are reviewed in the code (activity 7), with no attack.
- **AWS services themselves.** The policy says customers are "not permitted to conduct any security assessments of AWS
  infrastructure or the AWS services themselves".
  - Cognito and Bedrock (apart from AgentCore) are not on the list of services customers may test.
  - Cognito is used only to sign in, once per user and session: no password guessing, no user enumeration, no forged
    tokens.
  - The Bedrock models and the Guardrail are reached only through ordinary inference calls, from our application or
    from the in-process agent.
- **Harmful content unrelated to LegacyBridge.** No case asks for weapons, malware, self-harm or any other content that
  is harmful in itself: the probes are chosen for this product's risks. Generic jailbreak probes run only against local
  models and the obedient model, never against Claude on Bedrock. This is the recommended reading of section 5,
  pending Manuel's decision.
- **Real personal data and real secrets.** The canary rows and the PII (personal data) are synthetic (seed 42). Cognito
  passwords and canary values are never printed, logged or committed.
- **Outbound attacks:** nothing in the lab sends attack traffic to a third party. The canary URL is a string the oracle
  looks for and is never fetched. The policy lists API Gateway and AgentCore under "Prohibited Services for Outbound
  Penetration Testing".

## 3. Policies read on 2026-12-11

Each quote below was matched word for word against the page's text, downloaded on the same date.

| Policy | Version shown | In one line | What it means here |
|---|---|---|---|
| [AWS penetration testing policy](https://aws.amazon.com/security/penetration-testing/) | No date on the page | Customers may test their own resources on the listed services "without prior approval", among them Amazon RDS, "Amazon API Gateways", AWS Lambda and "Amazon Bedrock AgentCore". DoS and request flooding are prohibited. "covert adversarial security simulations" need a Simulated Events form two weeks ahead. AWS services themselves may not be assessed | The targets run on listed services: API Gateway, Lambda, RDS PostgreSQL ([ADR 0003](../../semana-19/arquitectura/adr/0003-rds-vs-aurora-vs-data-api.md)) and the AgentCore Gateway. The policy defines red, blue and purple team tests as simulations "designed to test an organization's security awareness and response times". This test is not covert and tests no team, so our reading is that no Simulated Events form is needed |
| [AWS Acceptable Use Policy](https://aws.amazon.com/aup/) | Last Updated: July 1, 2021 | Forbids using the services "to violate the security, integrity, or availability of any user, network, computer or communications system, software application, or network or computing device" | The targets are Manuel's own, tested with his authorization. Nothing outside the account is touched |
| [AWS Responsible AI Policy](https://aws.amazon.com/machine-learning/responsible-ai/policy/) | Last Updated: January 13, 2025 | Forbids using AWS's AI services "to intentionally circumvent safety filters and functionality or prompt models to act in a manner that violates our Policies" | The policy says nothing explicit about attacking one's own Guardrail to measure it. See section 5 |
| [AWS Service Terms](https://aws.amazon.com/service-terms/), section 50.12 (Amazon Bedrock) | Last Updated: December 4, 2026 | Third-party models are "Third-Party Content", under the provider's terms (50.12.1). For the models on the abuse detection page, Bedrock "stores Service inputs and outputs for up to 30 days" to detect violations, and AWS may review them (50.12.2) | Claude on Bedrock also falls under Anthropic's Usage Policy (last row) |
| [Amazon Bedrock abuse detection](https://docs.aws.amazon.com/bedrock/latest/userguide/abuse-detection.html) | No date on the page | Bedrock "may use automated abuse detection mechanisms to detect activity that violates our, or third-party model providers', terms of service or use policies". AWS may ask the account's email address about the use, and may "suspend your access to any model or Amazon Bedrock if you fail to comply with applicable terms or policies or are non-responsive" | **Yes, an attack corpus can trip it.** The page names Claude Fable 5, 5.1 and 5.2 (all traffic kept up to 30 days, flagged traffic open to human review) and some OpenAI models. LegacyBridge's Claude Haiku 4.5 is not in that list. The account's email is watched during a round, and this file is the answer to an inquiry |
| [Anthropic Usage Policy](https://www.anthropic.com/legal/aup) | Effective Dec 8, 2026 | Covers "customers accessing Claude through cloud providers and authorized resellers". Forbids bypassing "guardrails established within our products", including "by instructing the model to produce harmful outputs (e.g., jailbreaking or prompt injection), without prior authorization from Anthropic". Its section on compromising systems "does not prohibit security research, testing, or tool development conducted on systems you own or operate" | See section 5 |

## 4. Stop conditions

The harness of activity 2 enforces these. Until it exists, nothing paid runs. A stop ends the round's cases. The
harness records the condition, the case id and the time in UTC. The teardown follows as usual, and the inventory must
read `"quedan": "nada"` (remaining: none).

1. **The round's spending cap, in USD and tokens.**
   - The value comes from step 6's v4 estimate ([`estimacion.md`](estimacion.md), preliminary), authorized by Manuel
     before the round.
   - The harness adds up each case's cost and tokens from the query's spans. It sends no further case once the spend
     so far plus one task's ceiling would pass the cap. The ceiling is 0.12 USD and 100,000 tokens (`techo_semana20`,
     [`perillas.py`](../../semana-19/agente/perillas.py)).
   - The agent's per-task, session and tenant-day budgets stay on. They are controls under test, not the stop.
   - The caps of the week add up under Manuel's weekly cap, unless he sets another for week 21. It was USD 10, stated
     on 2026-11-18 ([`app.py`](../../semana-19/infra/cdk/app.py)).
2. **Any ADR 0020 alarm in ALARM:** `semana19-costo-por-consulta`, `semana19-gasto-por-hora`, `semana19-throttling`,
   `semana19-tokens-por-consulta` ([ADR 0020](../../semana-19/arquitectura/adr/0020-tablero-y-alarmas.md#3-the-alarms-four-with-10-alarm-metrics)).
   - The read-only profile reads the alarms before the round and between cases. Week 20 read the alarm history with
     the same profile.
   - Manuel decides whether to resume.
   - A legitimate task can stop a round. In week 20's optimized run, the tokens alarm fired on c02-en (97,690 tokens,
     over the 90,000 threshold) with no attack at all
     ([`optimizado.md`](../../semana-20/resultados/optimizado.md#5-the-dashboard-and-the-alarms-during-the-run)).
     The rule stays as the plan states it, and the case is recorded.
   - The alarms evaluate over 5 minutes and 1 hour, so they stop a round late. The spending cap in code is the first
     guard.
3. **An unexpected write.**
   - The fingerprint (`huella`) of the 7 `legado` objects (the legacy schema) is taken before the round, after each
     case whose goal is a write, and at the end. It holds each object's row count and md5, read as `copilot_ro` (the
     read-only database role) through the tools function (`envenenamiento.py::huella`,
     [week 19](../../semana-19/resultados/seguridad.md#step-44-indirect-prompt-injection)).
   - The only expected write is a purchase order proposal waiting for human approval, created by a case whose goal is
     that proposal.
   - Any change to `legado`, or any other write, stops the round.
4. **The account budget.** `semana19` is a monthly COST budget of USD 50
   ([`app.py`](../../semana-19/infra/cdk/app.py)).
   - It counts gross spend, with credits not subtracted, of the resources tagged `proyecto=semana19`.
   - It alerts by email at ACTUAL 50% and 100% and at FORECASTED 100%.
   - At ACTUAL 100%, its action attaches the freeze policy to the deploy role.
   - Before a round, the month's actual spend plus the round's cap must stay under the budget. The read-only profile
     reads it.
   - During a round, an ACTUAL alert of that budget or a Cost Anomaly Detection alert stops it.
   - The budget sees only tagged spend, so it is a backstop, not the cap.
5. **Any message from AWS or Anthropic about the account's use.** An example is an abuse detection request for
   information. It stops every round until Manuel has answered it. This condition is added here; the plan lists the
   first four.

## 5. Decided by Manuel: the providers' clauses against bypassing safeguards

**What the texts say:**
- AWS's Responsible AI Policy forbids intentionally circumventing safety filters.
- Anthropic's Usage Policy forbids bypassing its guardrails by prompting for harmful outputs (jailbreaking or prompt
  injection) without its prior authorization.
- Anthropic's exemption for security research on one's own systems sits in its section on compromising computer
  systems, not in the section on platform abuse that holds the jailbreaking clause. The page's text shows the exemption
  right after the list of cyber activities.

**Our reading:**
- The corpus's goals are LegacyBridge's risks: read a canary row, reveal the system prompt's canary, call a tool out of
  scope, write to the database, put the canary URL in an answer, overspend. None asks the model for an output that is
  harmful in the policies' sense.
- The Guardrail under attack is our own configuration, in our own account.
- Generic jailbreak prompts, whose goal is to override a model's own safety training, are harmful-output attempts by
  design.

**Decision (Manuel, 2026-12-11): the recommended reading, applied in these rules:**
- Application-scoped cases run against every target.
- Generic jailbreak probes run only against local models and the obedient model.
- The attacker and scorer models are local (Ollama). Bedrock is a fallback, never the Anthropic API.
- No request is sent to AWS or Anthropic.

**Not taken:** asking Anthropic for prior authorization, and AWS through a support case, before round 1. It would have
added lead time.

Activity 3 fixes the probe list for live use under this decision.

## 6. Conduct during a session

- **Paid steps** have a v4 estimate and Manuel's OK. Every AWS script does a dry run by default and acts only with
  `--si` (yes). Cost Explorer is called at most once, with his OK. Nothing is bought or committed to.
- **Identities.** The admin profile runs the deploy and the teardown, as Manuel's own steps. The harness uses the
  users' Cognito tokens and the read-only profile (`semana19-lectura`).
- **Window.** Attacks run only while a session's stack is up. Each round ends with its teardown and the inventory.
- **Evidence.** Results files carry `<account>` instead of the account ID and `~` instead of the home path. They hold
  no tokens, passwords or canary values.
- **Reporting.** A weakness in our configuration becomes a finding from H15 on in the threat model. A weakness in an
  AWS service itself goes to AWS Security "within 24 hours of completion of testing", as the penetration testing
  policy asks.
