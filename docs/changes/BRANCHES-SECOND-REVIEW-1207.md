# Second review of the 14 unmerged branches

Task `branchmerge-1207`, branch `consolidate/useful-1207`, base `main` at `b363746` (started at `793ace8`, rebased when main moved).
This review was derived independently of the first one, then compared with it.
Nothing was merged, pushed or deleted.

## Result

- 25 items: 12 already on main, 5 useful and brought over, 8 not worth bringing.
- The first review imported nothing; this one disagrees on 5 points that matter (marked **yes** below).

## How "on main" was proved

Main's history was rewritten, so commit ids and `git cherry` do not match.
The tree of `backup/pre-rewrite-main` (`a17ba77`) is byte-identical to main commit `5d177a0` (`git rev-parse a17ba77^{tree} 5d177a0^{tree}` prints `257d8ea6` twice).
Twelve of the 14 branches are ancestors of `a17ba77`, so their history is inside what main was rebuilt from.
Content removed afterwards was removed by later commits on main (public hygiene), not lost by a missed merge.
Only `gnhf/objective-fully-impl-583f49` and `research/layaroute-0926` hold work outside it.

## Items

| # | Item | Source | Decision | Reason | Where | Disagrees with first review |
|---|---|---|---|---|---|---|
| 1 | Pre-rewrite main | `backup/pre-rewrite-main` `a17ba77` | ON MAIN | Identical tree | `5d177a0` | Label only: not "useless", it is wholly on main |
| 2 | Generic onboarding and bootstrap docs | `docs/iac-onboarding-1021` `85c8c6b` | ON MAIN | Identical tree | `1c59d2b` | no |
| 3 | Handoff and tooling templates | `docs/iac-tooling-and-conversation-context` `ed1a4c6` | ON MAIN | Identical tree | `98c2400` | no |
| 4 | Outcome events | `feat/outcomes-1122` `f651a58` | ON MAIN | Ancestor of the identical tree | `f18df42` | no |
| 5 | Security and privacy baseline | `feat/secbaseline-1124` `bf71f03` | ON MAIN | Same | `ff68a0b` | no |
| 6 | App and web scan wrappers, ZAP fix round | `feat/secscan-1124` `f256f0d` | ON MAIN | `zap-scan` has `-silent`, `--autooff`, log capture, `--workdir` | `7d4e1a7` | no |
| 7 | Multi-level test queue | `feat/testlane-mlfq-1106` `d585270` | ON MAIN | Ancestor | `445d8b0` | no |
| 8 | Shared warm test lanes | `feature/testlane-1019` `0f99fbc` | ON MAIN | Ancestor | `262f54b` | no |
| 9 | Integrator rule 31 | `fix/crsha-1020` `8802759` | ON MAIN | Ancestor | `223120b` | no |
| 10 | Account-aware headroom and test-lane output | `fix/iac-headroom-testlane-1105` `d3c2d20` | ON MAIN | Ancestor | `f8736e6` | no |
| 11 | Interactive diagrams | `gnhf/objective-implement-d67118` `3909d12` | ON MAIN | Identical tree | `af6bd96` | no |
| 12 | Catalogue check, model guard, decision log | `research/modelpick-0927` `d45dc1c` | ON MAIN | Merged | `b5415a7` | no |
| 13 | Private model-selection data and site originals | `research/modelpick-0927`, cleanup commit | USEFUL (private) | Main says they are under `local/site-originals/`, but the main checkout had no such folder; the only copy was in one leased worktree | Copied to ignored `local/site-originals/` | **yes** |
| 14 | Classifier routing study: findings, data, scripts | `research/layaroute-0926` `a8a9ba9` | USEFUL | Main has none of its measurements; active routing work needs the baseline | `2fcc12b` (generic lessons), ignored `local/laya/study-0926/` (data) | **yes**: it is not superseded by the guard |
| 15 | Published copy of the same study | `origin/research/layaroute-0926` `af39489` | NOT BROUGHT | Same study with partly replaced names; the local copy is the better source | Archived | no |
| 16 | Unreadable inbox reported as empty | overnight run, iterations 88 and 92 | USEFUL | The defect class the run stopped on still existed in `mail-check`, `mail-read`, `mail-watch` and `mail-bridge` | `4d9d680` | **yes** |
| 17 | Watcher that does not wake for bare acks | overnight run `b0349a0` | USEFUL, default off | Saves a model wake per routine ack; main's watcher wakes for every message | `815352c` | **yes** |
| 18 | Tool-stack installer | overnight run `fe69fc3`, `2eeda81` | USEFUL, default off | `bin/iac-bootstrap` only clones projects; `agent-tooling.md` still said an installer was planned | `c23ffd0` | **yes**: it was not on main |
| 19 | Turn-end Stop hook | `768bf90` | NOT BROUGHT | Claude-only hook that blocks a seat from ending its turn and needs settings changes; `fleet-guard` already reports idle seats and unread mail | | no |
| 20 | Worktree isolation check and lease lifecycle | `d8c4da1`, `118ee51` | NOT BROUGHT | Only used by the headless runner in item 21; seats lease worktrees themselves | | no |
| 21 | Headless pooled-task runner and its preflight | `85996b8` onwards | NOT BROUGHT | Runs workers out of sight, against the visible-seat rule | | no |
| 22 | Harness field, worker adapters, per-task model override | overnight run, phase 2 | NOT BROUGHT | Roster runtime and model plus the guard already cover selection; two adapters were dormant | | no |
| 23 | Codex configuration and policy inventory | `86e33bc`, `74d54c2` and many hardening commits | NOT BROUGHT | Large subsystem that only protects item 21 | | no |
| 24 | Delivery gate (validate, pull request, merge proof) | `138e92c` to `b76d987` | NOT BROUGHT | Depends on item 21 and on a pull-request flow the operator does not use | | Reason differs |
| 25 | Run progress log and docs for the above | `IAC_INTEGRATION_PROGRESS.md`, `DELIVERY.md` | NOT BROUGHT | Describes code that was not brought | | no |

Two further commits are not from a branch and fix intermittent failures already on main that the test runs here hit: `974f3a7` (macOS process-group signal) and `8766d62` (test reading stdin).

## The preflight the overnight run stopped on

Iteration 92 was terminated while fixing two false successes, and that fix was never committed.
The preflight belongs to the headless runner (item 21), which was not brought, so that path does not exist here.
The first false success (an unlistable mail folder passing as empty) did exist in the current mail tools and is fixed in `4d9d680`.
The second (superseding mail escaping a task scan) has no counterpart, because the current tools do not select tasks.
A later eight-iteration run built on the branch and recorded a green suite; no result is recorded for the final test-pruning commit `ff53fe6`.

## Test evidence

- `python3 -B -m unittest discover -s agentmail/tests`: 244 tests on `8766d62`, 3 of 3 runs passed.
  Before the rebase, 2 of 8 runs had one error, traced to a test on main that let `git hash-object --stdin` read the runner's own stdin; fixed in `8766d62`.
- `agentmail/bin/agentmail-launch --self-check`: passed, with the expected warning that this worktree has no site model policy.
- `agentmail/bin/public-scan`: clean, including the private denylist.
- The inbox test was seen failing before the fix.

## Archive

- Local tags `archive/<branch>-1207` for all 14 tips, plus `archive/origin/research/layaroute-0926-1207`.
- Bundle: `local/archive/unmerged-branches-1207.bundle` (ignored).
- `git bundle verify`: "is okay", "contains these 30 refs", "records a complete history".

| Tip | Ref |
|---|---|
| `a17ba77f0472` | `backup/pre-rewrite-main` |
| `85c8c6b54932` | `docs/iac-onboarding-1021` |
| `ed1a4c627423` | `docs/iac-tooling-and-conversation-context` |
| `f651a5835c1e` | `feat/outcomes-1122` |
| `bf71f03ef2ba` | `feat/secbaseline-1124` |
| `f256f0dfc42b` | `feat/secscan-1124` |
| `d5852705dcc6` | `feat/testlane-mlfq-1106` |
| `0f99fbcf4eb9` | `feature/testlane-1019` |
| `88027592d4f6` | `fix/crsha-1020` |
| `d3c2d20c6911` | `fix/iac-headroom-testlane-1105` |
| `ff53fe60a41e` | `gnhf/objective-fully-impl-583f49` |
| `3909d123ff2d` | `gnhf/objective-implement-d67118` |
| `a8a9ba9cb0ab` | `research/layaroute-0926` |
| `d45dc1cfaa0d` | `research/modelpick-0927` |
| `af394895031e` | `origin/research/layaroute-0926` |

## Before deleting the branches

- Four of them are checked out in worktrees (three pool slots and the overnight-run worktree), so detach those first.
- Do not destroy those worktrees without checking ignored files: one holds the private site overlay, one holds the run records.
- Never push the `archive/` tags; the old history holds private names.
