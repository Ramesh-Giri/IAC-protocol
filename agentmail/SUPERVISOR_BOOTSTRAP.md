# Supervisor bootstrap and handoff

This procedure verifies actual host capabilities before a supervisor accepts a handoff.
It grants no operating-system permissions and never overrides cloud, key or repository ownership boundaries.
See [ONBOARDING.md](../ONBOARDING.md) for portable local settings and [OPERATIONAL_RULES.md](OPERATIONAL_RULES.md) for the fleet rules.
Supervisors and launcher maintainers use it to verify host control, startup input guards and task handoff evidence.

## Permission profiles

The supervisor and unattended children have different responsibilities and separate launch profiles.
The supervisor needs an operator-approved host-control path for its owned agent processes, tmux sessions and dedicated terminal windows.
Children remain within delegated work and escalate by mail without prompting a human.
A workspace-write/never profile may allow mail but block process enumeration or tmux; a writable directory does not prove host control.
Internal managed subagents do not satisfy a request for a visible terminal fleet.
Respect an enforced denial; preserve context and report the precise blocker instead of bypassing it through a helper.

## Launch the incoming main

The human launches the incoming supervisor from their own terminal, outside a restricted outgoing worker's tool.
Set `IAC_ROOT` and `IAC_MAIN_SEAT` using the local settings described in onboarding.
Select an installed, approved model explicitly and store its ID in the private `IAC_MAIN_MODEL` setting:

```sh
cd "$IAC_ROOT"
codex --sandbox workspace-write --ask-for-approval never --model "$IAC_MAIN_MODEL" \
  "You are $IAC_MAIN_SEAT, the incoming supervisor. Read the local main instructions and latest conversation-context handoff. Complete agentmail/SUPERVISOR_BOOTSTRAP.md capability checks before accepting inbox ownership or claiming a visible fleet is running."
```

The supervisor never stops for approval prompts (owner decision, 2026-12-14): commands its sandbox blocks fail and are reported instead. This does not grant host control or override managed policy.
If effective policy remains restrictive, report that mismatch and keep takeover explicitly incomplete.
The tracked main-seat wrappers read local settings and preview the roster launcher by default.
Review the plan and effective supervisor permissions before using `--apply`.
`fleet-start.command` takes explicit roster seats and preserves existing sessions; use it only through the site's approved launch process.
Original site scripts and model pins remain in ignored `local/`.

## Required checks

Record raw results, identities and timestamps in the ignored local handoff.
A failed capability check is not evidence that no process/window exists.

1. Read the durable state and inspect effective runtime, sandbox, approval policy and host-control tools.
   Identify the incoming main separately from subprocesses, the outgoing main, watchers and children.
2. Verify enumeration and control of a disposable process created for the check.
   Stop only that process and verify exit; never test by killing an unidentified agent or shared app-server.
3. Inspect existing tmux sessions and their clients without resetting them.
   Verify creation, inspection and cleanup of a disposable test session if needed.
4. Verify an actual terminal client showing the intended fleet window and named seat panes.
   In the reference layout, the holder and all seats share the viewed `fleet:1` window named `seats`; the main stays in the human's own terminal.
   An attached session alone does not identify the window being displayed.
5. Reconcile watcher/inbox ownership with the outgoing main before arming one supported replacement watcher.
   Prove a unique probe notification and correlated reply; do not race another consumer.
   Without a persistent notification tool, declare that limitation and use startup/step mail reads plus overseer nudges for worker seats.
6. Before calling a child running, verify its runner, actual model, pane identity, visible location and ACK for the specific task.
   A launcher success line, spinner elsewhere or text in an idle composer is insufficient.
7. For an author, verify an edit is possible in its pre-leased worktree.
   For an integrator, verify Git-write capability within its approved profile; a sandboxed author's inability to commit is expected and not fixed by renaming its role.

## Child launch contract

Use mail-native registered seats and runtime-specific arguments, preserving existing sessions, leases and work.
For the reference macOS layout, project launch sessions may organize creation, but join seat panes into the one viewed fleet window per rule 30.
Do not substitute detached sessions or hidden tabs for the required view.
Execute reviewed attachment scripts when opening terminal clients; shell startup prompts can consume a typed command's first character.
Capture pane IDs at creation and verify the seat title before targeting them.

Inspect an `agentmail-launch --terminal tmux` dry-run before any authorized `--apply`.
Codex workers omit `--skip-permissions`; Claude-specific bypass arguments are not portable and require existing authorization and safeguards.
For Codex workers, "do not open a terminal or app" means do not open new terminal windows or GUI apps. Running shell commands in the approved working directory and worktrees is expected.
Keep the supervisor's interactive profile separate from unattended workers.
The launcher types or submits only on a complete recognized idle composer (or confirms an exact-cwd folder dialog).
Working above the current composer and footer receives zero keys; Compacting receives zero keys and bounded recaptures.
An unknown screen, including hook review or an unapproved folder, receives zero keys and one warning with the seat and last three lines, then stops.
The current block above the composer must be absent, recognized activity, or the observed complete `Worked for` turn-ending marker; any other preceding UI remains unknown even with a familiar footer.
The modern empty composer must show the exact observed placeholder; a bare modern glyph with metadata is unknown.
Failed or empty captures receive zero keys and bounded recaptures; earlier readiness is never reused.
Every key, including a literal boot-prompt resend, requires a successful nonempty capture and a fresh trust check.
An empty composer receives the boot text once, and only the exact pending text can receive Enter after a separate successful capture and classification.
Already pending boot text also requires a separate capture before Enter; mismatched, truncated or unexpectedly empty text stops submission.
Folder trust is accepted only for the exact launch directory; hook trust remains a human action through /hooks.
Changed-hook or new-folder trust is a human action; use a supported dismiss/continue-without-trusting path, or report the block.
Never disable safeguards to clear a prompt.
Submit boot/nudge text and Enter separately, then confirm Working and the task ACK.
A fresh capture means a new successful capture call; text alone cannot establish a generation identity or detect replayed capture output.
Capture and key delivery are separate operations, so a state change after the final capture and before delivery remains possible.
Only runtime support for atomic readiness and input could close that interval; these guards grant no operating-system permissions.
The launch result still reports window creation, and does not replace a unique task ACK plus actual Working as handoff proof.

## Handoff completion

Preserve outgoing state first, prove incoming capabilities, then transfer watcher/inbox ownership without duplicate consumers.
The incoming main ends only the identified outgoing main session and its dedicated window after state transfer is verified.
Do not close a shared fleet window, the terminal app or a shared runtime service.
Verify main-process exit independently from watcher exit.
If there is no identifiable dedicated window, record that uncertainty rather than inventing an identity.

Track queued, acknowledged, active, verified, merged and deployed as distinct states.
The overseer decides and dispatches; integration/build/documentation seats do repository legwork under their own delegation.
A later production decision does not prevent useful authorized preparation, and a general proceed instruction does not override human-only cloud execution.
