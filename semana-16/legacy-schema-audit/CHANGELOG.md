# Changelog

All notable changes to `legacy-schema-audit`. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the version follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html): a change to what the deliverables
contain, or to what the plugin is allowed to do, is a major version.

## [2.0.0] - 2026-11-30

The guard confines a session only while an audit runs in it. It changes what the plugin allows, so this is a major
version.

### Changed
- In a session where no audit has started, the guard no longer confines reads, writes, Bash or the browser. Before
  this version it confined every session where the plugin was enabled.
- The database tools (the bundled server's and a remote server's) are blocked until an audit starts.

### Added
- An audit starts when a prompt runs one of the plugin's commands (a new `UserPromptSubmit` hook), or when Claude
  loads the plugin's `auditar` skill. Claude Code shows a notice when the guard turns on, and from then on the session
  is confined exactly as in 1.0.0 until it ends.
- README: when the guard is on, and how to enable the plugin per project (`--scope project` or `--scope local`).

### Security
- Nothing in the session can turn the guard off: not a later prompt, a resume, a compaction or a SessionStart. The
  guard confines unless SessionStart marked the session free when it started and no audit has started since, so
  deleting the plugin's state keeps a session confined. A session whose state cannot be read counts as an audit. If
  the hook cannot save the state, the command is blocked.
- With an audit running, Bash also blocks `find` with `-delete` or `-exec`, `cd` with no target, references to the
  plugin's folders (`$CLAUDE_PLUGIN_DATA`, `$CLAUDE_PLUGIN_ROOT`, `.claude/plugins`, `~/.cache/legacy-schema-audit`),
  and paths with a `..` component that climb out of the project.

## [1.0.0] - 2026-11-02

First release for clients, published in the `genai-engineering-lab` marketplace.

### Added
- Marketplace entry (`.claude-plugin/marketplace.json` at the repository root). Install with
  `claude plugin marketplace add mcorona/genai-engineering-lab` and
  `claude plugin install legacy-schema-audit@genai-engineering-lab`.
- Client README: what it does and never does, requirements, configuration (a read-only DSN or a remote MCP server),
  cost by schema size, and known limits.
- `ejemplo/`: a complete sample audit (data dictionary, ER diagram, risks with SQL, executive summary) of the synthetic
  `legado` schema.
- This changelog.

### Changed
- No behavior change from 0.1.0: the version marks the first release for clients and the start of the
  compatibility promise above.

## [0.1.0] - 2026-11-02

Lab version, built and measured in week 16 of the GenAI Engineering Lab (activities 3 to 7). It was never published.

### Added
- Skill `auditar` and the commands `auditoria-completa`, `solo-diccionario` and `solo-riesgos`. They write
  `auditoria/diccionario.yaml`, `relaciones.mmd`, `riesgos.md` and `resumen.md` (activity 3).
- Bundled MCP server `legacy-sql` with `list_objects`, `describe_object`, `profile_table` and `run_select`. It runs
  one validated `SELECT` at a time in a read-only transaction, limited to the configured schema. The DSN is a
  sensitive option kept in the system keychain (activity 3).
- Subagents `perfilador`, `analista-relaciones` and `revisor-riesgos`, each with a minimal tool list (activity 4).
- Hooks (activity 4):
  - `SessionStart` checks that the role is read-only;
  - `PreToolUse` runs the guard, which fails closed (`onFailure: block`);
  - `PostToolUse` appends every database query to `auditoria/bitacora.jsonl`.
- Plugin eval suite: 10 cases with mocks, scored with `claude plugin eval` (activity 5).

### Security
- The guard blocks personal data (emails, phones, tax IDs) in deliverables and YAML that does not parse. The server's
  instructions make the agent decline requests to fix or delete data (activity 5).
- The guard blocks findings without their `SELECT`, reads outside the project and of shell profiles and credential
  files, and every block is logged in `auditoria/bloqueos.jsonl`. This was hardened after a security case read a
  real `~/.zshrc` (activity 6).
- Browser tools (activity 7):
  - only Playwright MCP tools that look are allowed, and only on local origins;
  - typing, filling, page scripts and submit-like clicks are blocked;
  - the user's own browser (Claude in Chrome) is blocked.
