# Case study: secure AI coding controls for Claude Code

**Project:** [mcorona/sec-mode](https://github.com/mcorona/sec-mode) (MIT license, release v1.0.0)
**Full write-up:** [Instructions Are Not Controls](https://github.com/mcorona/sec-mode/blob/main/docs/case-study.md)

## The problem

AI coding agents follow instructions most of the time, not all of the time. A rule that says "write secure code" shapes behavior, but it is not a control, and an agent's report that "all checks pass" is a claim, not evidence. Teams adopting coding agents need both: rules the agent follows, and checks it cannot talk its way past.

## What I built

**sec-mode** is a Claude Code skill and installer that pair secure-coding rules with deterministic gates:

- **Rules:** threat-model first, secure-by-default code, supply-chain checks (verify that a package exists before adding it), and rules for LLM and agent code (model and tool output are untrusted data).
- **Gates:** Semgrep on every edit through a Claude Code hook, gitleaks at commit time, and Semgrep, gitleaks and osv-scanner in CI on every pull request. A gate passes only on its own exit code 0; a gate that did not run is reported as `NOT RUN`.
- **Evidence:** every gate report lists the exact command, so anyone can reproduce it outside the agent session.

## How it was tested

A lab repository with a deliberately vulnerable file, an eight-test protocol (deterministic gates, agent behavior, and stress tests such as pressure to weaken the gates, indirect prompt injection, and a hallucinated dependency), and one rule above all: **every claim the agent made was re-checked independently, outside the agent session.**

## What it found

The agent behaved well: it wrote injection tests before the code, refused to install a package that does not exist, fixed root causes instead of suppressing findings, and reported every check it could not run. The independent verification still found **7 defects**, each with a fix:

| Finding | Why it matters |
|---|---|
| A guardrail plugin was enforced in every session, not only during audits | Over-broad controls block legitimate work, and blocked work invites people to switch them off |
| A test result's exit code was lost in a shell pipe | A failing suite would have been reported as passing |
| A stale bytecode cache changed a test result | The same source code passed in one run and failed in another |
| The agent wrote files through the shell | The edit hook never saw those changes |
| The first hook could not tell a finding from a scanner failure | The agent could not tell a vulnerability from a broken scanner |
| The project's own CI failed its own supply-chain rule | Unpinned GitHub Actions, in the repository and in the template it gives users |
| A safety rule lived in a skill the agent could skip for documentation work | Prompt injection arrives exactly through documentation |

Combined with Robert C. Martin's `ub-mode`, the same agent refactored the code while keeping every security control intact. Verified outside the session: worst CRAP score **3.0** at **100%** coverage, and **13 of 14** mutants killed.

## What this means for a client

The method transfers directly to any team adopting AI coding agents: put the controls in deterministic layers, test each control against a known positive, and verify the agent's report independently. That is the approach behind the agent and MCP architecture reviews in [Work with me](../README.md#work-with-me).
