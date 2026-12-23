# Recommended agent tooling (for IAC)

Generic, portable catalog of the agent/dev tools an IAC site can install to write
and review code better. All are **machine-global** installs (not part of any repo),
so each machine installs them once — cloning IAC does **not** bring them; run the
commands below, or use the opt-in installer.

`IAC_BOOTSTRAP_ENABLED=1 agentmail/bin/agentmail-bootstrap` lists what is present or missing and how to install it.
It changes nothing.
Add `--install` to install the missing helpers; the two binary installer scripts must first be downloaded, read, and passed with `--reviewed-installers DIR`.
Without `IAC_BOOTSTRAP_ENABLED=1` the command does nothing.
Package and skill installs are not version-pinned, so review sources before `--install`.

> Interim note: some of these (worktree pooling, zero-token supervision,
> heterogeneous workers) are being **folded natively into IAC**. Until that lands,
> use the standalone tools below. `firstmate` (a separate crew-orchestration distro)
> was the idea donor for that work and is intentionally *not* listed as a standing
> tool.

Skills and CLIs run with full agent permissions — review a tool before relying on
it, and check each project's own security scan.

## The code-quality core (use where it applies, not on trivial edits)

- **treehouse** — a pool of reusable, pre-warmed git worktrees so agents get an
  instant isolated environment (`treehouse get` / `treehouse return`) instead of
  re-cloning or hand-rolling `git worktree`. **Standing rule: when an agent needs
  an isolated or parallel worktree, it uses `treehouse`, never a hand-rolled
  `git worktree add`** — the raw command leaves orphan worktree dirs + branches to
  clean up, gets no warm cache, and is exactly what treehouse replaces. `git
  worktree` is only for inspecting an existing checkout; any new isolated
  environment goes through `treehouse get`/`return` (`treehouse init` writes the
  per-repo config the first time). Install: `curl -fsSL
  https://kunchenguid.github.io/treehouse/install.sh | sh` (review the script
  first) or `go install github.com/kunchenguid/treehouse@latest`.
- **gh-axi** (from AXI, https://axi.md) — wraps the official `gh` with
  token-optimized, agent-ergonomic output for issues/PRs/CI/releases; roughly half
  to a fraction of raw `gh --json`/MCP tokens for the same result. Prefer it over
  raw `gh` for GitHub ops. Needs `gh` installed + authed. Install:
  `npm install -g gh-axi`.
- **no-mistakes** — a push-gate: intercepts `git push`, runs review/tests/lint/docs
  in a throwaway worktree, and only forwards + opens a clean PR if it passes. The
  pre-ship validation gate; don't bypass it for "quick fixes". Skill:
  `npx skills add kunchenguid/no-mistakes -g`; CLI: review + run its
  `docs/install.sh`.
- **lavish** (lavish-axi) — turns design/review decisions and reports into
  structured, inspectable records instead of prose lost in scrollback. Install:
  `npm install -g lavish-axi` (needs Node ≥ 22).

## Long unattended work
- **gnhf** — runs an agent autonomously in a loop toward an objective, one small
  committed change per iteration. Auto-commits + runs unsupervised, so point it at
  an **isolated worktree** and treat output as a **draft for review**, never an
  auto-merge. Set `GNHF_TELEMETRY=0`. Install: `npm install -g gnhf`.

### Running a long / overnight autonomous run safely
An autonomous loop optimizes its literal per-iteration reward ("one green commit"),
NOT value-per-hour — so without guardrails it chases the cheapest next commit
(endless edge-case hardening on already-done work) instead of advancing, never
converges, and burns the budget. (Learned the hard way: a run once spent ~6 of ~10h
gold-plating finished phases and never started the last one.) When you launch one:
- **Scope to ONE phase per run; review between** — don't hand it a whole multi-phase
  job open-ended.
- **Cap iterations to the real size of the work** (~15–25). The cap is the true
  stopper — do NOT trust `--stop-when` to fire.
- **Name what's DONE and off-limits** ("Phases A/B are finished — do NOT touch or
  harden them") and add an **anti-gold-plating** rule ("a reasonable, tested
  implementation is the goal; if you're closing a gap on already-working code, STOP;
  prefer finishing over polishing").
- **Order + advance:** do phases in order; when a phase's core works, move on.
- Keep the guardrails: isolated worktree, flags default-off, no push/merge (draft for
  review), stop-and-report on genuine decisions.
- Judge the run by "did it advance the objective," not commit/test count — those
  inflate with gold-plating.

## Adjacent (not part of the code loop)
- **skill-creator** — author/improve agent skills. `npx skills add
  anthropics/skills --skill skill-creator -g`.
- **OpenSuperWhisper** — local (on-device) voice dictation for the human operator.
  `brew install --cask opensuperwhisper` (Apple Silicon, macOS ≥ 14; needs mic +
  accessibility permissions granted by the human).

## gstack: choose by role and host

[GSTACK.md](GSTACK.md) defines the inspected source revision, selective registration, host install commands, per-role skill matrix and the security limits of the safety skills.
Adopt its investigation, gate-integrity, READY, flaky-ledger and SPEND practices through IAC rules 45, 47, 48 and 52.
Use [FLAKY_LEDGER.md](FLAKY_LEDGER.md) for each project's rerun history.
Enable only the skills the role needs, retain the site's existing design system, and follow its browser and cloud restrictions.
The <project> recommendation is deliberately narrower than the portable catalog: careful, freeze and investigate, with test-audit and modernize used once for a named task.

## Supporting AXI tools (dependencies of the above / of firstmate)
`tasks-axi` (backlog), `quota-axi` (quota-aware dispatch data),
`chrome-devtools-axi` (browser automation, optional): `npm install -g <name>` /
`npx -y chrome-devtools-axi`. The AXI design guidelines skill: `npx skills add
kunchenguid/axi -g`.

## When to reach for which
Typical shippable task: `treehouse get` → work (using `gh-axi` for GitHub, `lavish`
to record real decisions) → `no-mistakes` to validate + open the PR →
`treehouse return`. Use `gnhf` for long unattended objectives. Skip whatever a
given task doesn't need — the point is the right tool at the right moment, not
ceremony. (A ready-to-use skill encoding this, `iac-dev-workflow`, can be installed
into an agent's skills directory.)

## Apify (web scraping and data actors, via MCP)

- What it is: Apify runs ready-made scrapers called "actors" (for example YouTube search and stats, and YouTube transcripts). The hosted MCP server is https://mcp.apify.com.
- Connect: put an `.mcp.json` in the project folder:
  `{"mcpServers":{"apify":{"type":"http","url":"https://mcp.apify.com","headers":{"Authorization":"Bearer ${APIFY_TOKEN}"}}}}`
  Then load APIFY_TOKEN from that folder's `.env` (mode 600, gitignored) before starting the session.
- The token is the owner's. Ask for it only with the secret-box tool, never in chat. Never commit it or put it in mail.
- Without MCP, the REST API also works: https://api.apify.com/v2/ with an `Authorization: Bearer` header. Check the token with GET /v2/users/me.
- Cost: every actor run uses Apify credit. The free plan has a small monthly credit. State the expected cost before any large run.
