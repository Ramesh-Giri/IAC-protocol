# Change report: iacjoin-1208

Repo `.`, branch `main`, range `88023a7..1b9b00b`.
1 commits, 0 merges, 5 files, +279 / -0 lines.

Part 1 is written by the authoring agent. Part 2 is generated from git by `agentmail/bin/change-report` and is the ground truth: if they disagree, Part 2 wins and the disagreement is a review finding.

# Part 1: Narrative (authoring agent)

## What and why
A developer setting up IAC on a new machine had to install prerequisites, clone the toolkit and join a team channel by hand. `agentmail/bin/iac-join` now does that from a bare macOS (Apple Silicon or Intel), Linux (apt/dnf/pacman) or WSL machine. It plans by default and acts only with `--yes`, clones the toolkit fork, optionally a private organisation layer (`--overlay`) and a team mail repository (`--team-mail`), then hands off to the existing `agentmail-bootstrap` and SETUP_PROMPT.

## Flow (step by step)
1. The user runs `iac-join --fork URL` (plan) and then with `--yes`.
2. It detects the platform and lists missing prerequisites (git, python3 >= 3.9, node/npm, jq, tmux, curl, gh), installing them with the platform package manager only in apply mode.
3. It validates every URL as credential-free (no tokens, passwords, queries or placeholders) and clones the fork into the workspace, reusing it only if its origin matches.
4. Optional `--overlay` repositories and `--team-mail` are cloned into the workspace; `iac-team.json` is read as data and joining still needs an explicit `--team-mail`.
5. It writes the ignored team `local.json` with the site id, never edits the roster, and prints what to ask the roster owner.
6. It runs `agentmail-bootstrap` (plan, or `--install` with `--yes`) and prints the next step: follow SETUP_PROMPT.md.

## How it is implemented
One bash script (`iac-join`) using `set -euo pipefail`, bash 3.2 compatible for stock macOS. `validate_url` and `validate_descriptor` delegate parsing to Python for strict URL and schema checks. Existing folders are only reused when they are the same repository with the same origin; nothing is overwritten. No default fork URL is hard-coded, to keep the toolkit generic: the fork comes from `--fork` or the current checkout's origin. Rejected: a curl-pipe installer that runs without a plan, and installing Homebrew automatically (macOS without Homebrew is told to install it first).

## How it was verified
`agentmail/tests/test_iac_join.py`: offline plan-mode run against a temporary HOME and a local bare-repository fork, platform detection output, descriptor validation (one good and five bad cases) and no writes in plan mode. Full AgentMail suite passed (248 at the time), ShellCheck 0.10.0 clean, launcher self-check and public-scan clean. Not run: real package installation, interactive gh sign-in and execution on Linux or WSL hosts.

## Deploy / release impact
None. A new optional script and documentation; existing commands are unchanged.

# Part 2: Facts (generated from git)

## Sensitive areas touched

- None.

## Commits

- `1b9b00b` 2026-12-08 12:56 IAC: Add plan-first workspace onboarding command

## Source files (1)

### `agentmail/bin/iac-join` (added, +199/-0)

## Test files (1)

### `agentmail/tests/test_iac_join.py` (added, +57/-0)
- Added: `class JoinPlanTest`, `test_plan_is_read_only_and_validates_team_descriptors()`

## Docs and context files (3)

### `README.md` (modified, +17/-0)
- Changed: `class TEAMLOCAL`

### `agentmail/README.md` (modified, +2/-0)

### `agentmail/TEAM_SETUP.md` (modified, +4/-0)
