# Change report: iacmerge-1212

Repo `.`, branch `iac/leftovers-1212`, range `203851d..9e57c90`.
2 commits, 0 merges, 12 files, +628 / -1 lines.

Part 1 is written by the authoring agent. Part 2 is generated from git by `agentmail/bin/change-report` and is the ground truth: if they disagree, Part 2 wins and the disagreement is a review finding.

# Part 1: Narrative (authoring agent)

# Part 1: Narrative (authoring agent)

## What and why
Leftover work from archived IAC branches was brought onto main before the archives were deleted: the Laya model-pick study (sanitised for this public repository) and two ideas from an old overnight run, written fresh as opt-in seat guards.

## Flow (step by step)
1. With `IAC_WORKTREE_ISOLATION_ENABLED=1`, `agentmail-launch` refuses a child task seat homed in a repository's main checkout.
2. With `IAC_STOP_HOOK_ENABLED=1`, a Claude child seat is launched with `--settings` carrying a Stop hook that runs `mail-stop-hook`.
3. The hook blocks the end of a turn, once, while nothing holds the seat's `mail-watch` lock.

## How it is implemented
`_isolation_refusal` compares `git rev-parse --git-dir` with `--git-common-dir`; roster `main_checkout: true` exempts a seat.
The hook probes the existing `watch-<seat>` kernel lock and fails open on mailbox errors.
Rule 71 documents both.
The study's dataset, labels and outputs stay in the ignored local overlay.
The archived zap-scan fix was already on main and was not re-applied.

## How it was verified
`agentmail/tests/test_seat_guards.py`, the full AgentMail suite (304 tests, 6 skipped), launcher self-check, public-scan, and one live `claude -p` run in which the hook blocked the first stop and allowed the second.

## Deploy / release impact
None. Both guards default off.

# Part 2: Facts (generated from git)

## Sensitive areas touched

- None.

## Commits

- `833c149` 2026-12-12 14:48: research: Laya model-pick study, sanitised (layaroute-0926-f9k3)
- `9e57c90` 2026-12-12 14:51: Add opt-in seat guards: turn-end mail watcher hook and main-checkout launch refusal

## Source files (7)

### `agentmail/bin/agentmail-launch` (modified, +26/-1)
- Added: `_isolation_refusal()`
- Changed: `build_command()`

### `agentmail/bin/mail-stop-hook` (added, +46/-0)
- Added: `main()`

### `agentmail/research/layaroute/ceiling.py` (added, +36/-0)
- Added: `cls()`, `loo()`

### `agentmail/research/layaroute/confidence.py` (added, +18/-0)

### `agentmail/research/layaroute/eval_laya.py` (added, +45/-0)
- Added: `run()`

### `agentmail/research/layaroute/score_laya.py` (added, +45/-0)
- Added: `best_policy()`, `cls()`, `e2e()`, `truth()`

### `agentmail/research/layaroute/uncertainty.py` (added, +23/-0)
- Added: `cls()`, `loo_hits()`

## Test files (1)

### `agentmail/tests/test_seat_guards.py` (added, +90/-0)
- Added: `class LaunchGuardTests`, `class StopHookTests`, `command()`, `refusal()`, `run_hook()`, `setUp()`, `test_allows_off_worktree_non_repo_and_exempt_seats()`, `test_blocks_once_per_turn_and_fails_open()`, `test_blocks_only_while_the_watcher_lock_is_free()`, `test_hook_is_wired_only_for_claude_children_when_enabled()`, `test_refuses_a_task_seat_in_the_main_checkout()`

## Docs and context files (4)

### `agentmail/OPERATIONAL_RULES.md` (modified, +12/-0)

### `agentmail/README.md` (modified, +2/-0)

### `agentmail/research/README.md` (modified, +1/-0)

### `agentmail/research/layaroute/MODEL-PICK-0926.md` (added, +284/-0)
