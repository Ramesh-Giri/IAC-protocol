<!-- Defines generic fleet operating rules; deployments add private site policy in local/. -->
# AgentMail operational rules

[SPEC.md](SPEC.md), [UPGRADE.md](UPGRADE.md) and [HANDOFFS.md](HANDOFFS.md) define protocol behavior and domain-specific authority.
Use the [onboarding guide](../ONBOARDING.md) for workspace setup.
Site-specific additions, original operating history, model restrictions and machine settings live in ignored `local/`, not in the public toolkit.
Read the site's local instructions and roster before acting.
The preserved original rules are in `local/site-originals/agentmail/OPERATIONAL_RULES.md` when that overlay is present.
These rules describe coordination policy; they do not provide operating-system enforcement.

## 1. Timestamp every message and preserve causal replies

Use the UTC `sent:` field and filename for send time.
Git commit time records synchronization, which can cover several messages.
Do not forge timestamps to imply delivery order.
UUIDs identify messages; `in_reply_to` identifies causal replies.

## 2. Transfer message bodies without shell expansion

Write Markdown with a quoted heredoc and send it using `--body-file`.
Do not interpolate backticks, shell substitutions or untrusted text into shell command strings.
Use argument arrays where available.

## 3. Messages are immutable and must be read before acknowledgement

Corrections are new appended messages.
The `new/` to `cur/` transition acknowledges reading; it does not establish approval or completion.
Never suppress `mail-read` output, bulk-move unread messages or acknowledge from an earlier listing.
Inspect every message printed by the current read, including arrivals after an earlier inspection.
Read verdicts, questions, blockers and DONE bodies in full.
Check `cur/` as well as `new/` before assuming an apparently finished seat has not replied.

## 4. One consumer per seat

Verify watcher or bridge ownership before starting a replacement.
Stop only the identified prior consumer and confirm it exited.
Duplicate consumers can race on acknowledgement and Git synchronization.

## 5. Keep embedded mail transport passive

A watcher in a repository that also holds product code detects and notifies only.
Do not run an auto-committing or auto-pushing daemon there.
Serialize Git effects in visible foreground work.

## 6. Use explicit pathspecs

Stage only the intended mail or task paths.
Never sweep unrelated work into a mail commit with a repository-wide add.

## 7. Reserve mail-sync for dedicated mail repositories

`mail-sync` stages its whole tree.
Embedded channels use explicit-pathspec commits and authorized foreground synchronization instead.

## 8. Read delivered mail before pushing

An authorized pull can deliver instructions as well as code.
Read current mail and reconcile holds, redirects and decisions before pushing.
Preserve local work and stop on unexpected divergence.

## 9. Launch roster seats through supported controls

Use `agentmail-run` through `agentmail-launch` with the actual mail root passed using `-d`.
Preserve existing sessions, panes and work.
Use the site's approved visible layout and runtime-specific permission profile.
Codex workers retain their sandbox; Claude-only bypass arguments are not portable.
For Codex workers, instructions not to open a terminal or app prohibit new terminal windows and GUI apps; running shell commands in approved working directories and worktrees is expected.
Verify current runner/watcher ownership before replacing either.
Arm a supported persistent notification tool first and renew it when required.
Without that tool, check mail at startup and after every step; the overseer provides arrival nudges.
A tmux route does not override an OS or runtime denial.
Verify seat identity, pane mapping and task acknowledgement before reporting a successful launch.

## 10. Grant only approved tool and workspace paths

A seat's project cwd can differ from its mail spool, helpers and leased checkout.
Prove required reads and writes within the approved launch profile.
A successful read does not prove writes are allowed.
Do not disable global safeguards to clear a stall.
An instruction file or directory flag cannot override enforced policy.
Preserve state and report denied capabilities through mail.

## 11. Delegated workers are mail-native seats

Before launch, create the maildir, register a scoped roster entry and establish an escalation route.
Dispatch the actual task through mail rather than typing a private brief into a pane.
A worker escalates decisions to its supervising owner and does not prompt an unattended human.
Internal forks do not automatically become registered or authorized seats.

## 12. Separate decision questions from permission controls

Disable a worker's interactive decision-question tool where supported and verify actual behavior.
That does not remove OS or runtime permission prompts.
Workers report remaining prompts through mail and never approve another session's trust grant.
Only the designated human-facing supervisor asks the human for decisions.

## 13. Verify the operator's actual view

A detached session or an attached client showing another window does not establish visibility.
Check the displayed window, pane identities and owning terminal client.
If the approved layout uses one grid, keep the holder and all seats in that viewed window.
Execute an attachment script rather than typing a command into a startup-sensitive interactive shell.
A shell startup prompt can consume keystrokes.
Submit a boot prompt only after inspecting startup state, then confirm activity and a task ACK.
Do not infer submission from text sitting in a composer.
For a bridge launch, the bridge owns startup failure reporting when the seat's roster `startup_owner`, the launcher's `AGENTMAIL_SEAT`, and the assigned task sender all identify that bridge.

## 14. Recycle one seat without disturbing its neighbours

Capture stable pane IDs and verify title, runner and work state before acting.
Preserve patches and handoffs, and read the complete DONE or verdict first.
Stop only the owned runner, child tools and watcher, then verify their exit.
Do not kill shared windows, sessions, holder panes or services used by other seats.
Verify the replaced seat and its neighbours afterwards.
Return a lease only after preservation and integration checks.

## 15. Check the thing actually at risk

Ask what a check would report if the claimed behavior failed.
If the result would be unchanged, the check is inadequate.
Read raw output before trusting a pass/fail summary.
Several different-looking failures can share one cause; compare their evidence before inventing separate explanations.
Do not ask the human to look up a fact an authorized local check can answer.

## 16. Know where the agent is running

Use `agentmail/bin/whereami` when runtime or terminal identity matters.
Distinguish the job host, allocated PTY and operator-facing client.
Do not report another process's terminal as the current agent's own surface.
Environment variables alone do not prove ancestry or a visible window.

## 17. Prove supervisor capabilities before handoff

Follow [SUPERVISOR_BOOTSTRAP.md](SUPERVISOR_BOOTSTRAP.md).
Verify actual process control, tmux access, terminal mapping and unique mail/watch round trips through approved controls.
Requested flags, writable paths and internal subagents do not prove effective host capabilities.
Transfer inbox and watcher ownership explicitly, preserving state before ending the identified outgoing main.
Watcher exit does not prove main-session exit.

## 18. Name sessions after seats

Use the roster seat ID for runtime names, pane titles and reports.
Several seats may share a repository, so repository names do not establish agent identity.
Resolve instruction conflicts using the roster, runner arguments and task mail rather than an unsupported assertion.

## 19. Measure runtime fit and budget

Verify installed binaries and current model availability rather than guessing from old examples.
Measure each runtime's independent quota and reset window using approved local tools.
An unreadable usage result is unknown, not zero budget.
Choose among approved runtime/model candidates by task fit, measured headroom and the site's reserve policy.
Model pins, minimum tiers and budget floors belong in the ignored site overlay and roster.
The optional deterministic guard reads `local/model-policy.json` or `IAC_MODEL_POLICY`; public defaults contain no site model restrictions.
The guard is advisory in the launcher and never grants permission or substitutes the roster model.
Prepare durable context before moving a task across runtimes.
Accept uncommitted work from sandboxed authors and route denied Git writes to an authorized integrator.
Do not retry denied operations or assume a directory grant overrides the sandbox.
Close finished seats with `seat-close <seat> --outcome <enum> --reason TEXT` after complete handoff evidence; do not keep idle seats for speculative follow-ups.
Batch useful mail and link artifacts, while always reading decisions, verdicts, questions, blockers and DONE bodies in full.
Nudge an idle polling-only runtime after mail delivery and verify it resumes work.
See [TOKEN_EFFICIENCY.md](TOKEN_EFFICIENCY.md).

## 20. Keep watchers and alerts effective

Re-arm expiring notification tools for the whole run, or declare polling honestly.
Check unread mail when a seat appears to ignore instructions.
Normalize status glyphs before matching pane titles to seat IDs.
Inspect live status lines rather than old transcript output when detecting prompts or activity.
An unchanged spinner can indicate a blocked command; thinking animation alone does not establish progress.
Test alerts with known blocked, idle and working states.
Do not approve model, hook, directory or OS trust changes on another session's behalf.
Use approved leased workspaces rather than interactive relocation tools that require unattended human input.
Subagent permission is explicit in the roster and task, never inferred from a skill or tool's availability.

## 21. One task per author or reviewer seat

A seat receives one task ID for its lifetime.
Corrections, unblocks and continuations of that same task may use the existing seat.
A new task ID requires a fresh seat, except for the scoped standing integrator in rule 31.
Before returning a lease, verify all edits and unpushed commits are integrated or durably preserved.
Record closure with `agentmail/bin/seat-close <seat> --outcome <enum> --reason TEXT`; merged outcomes require `--repo PATH --commit FULL_SHA`, and superseded requires `--replaced-by TASK`.
Record integration separately with `agentmail/bin/fleet-event integrated --task-id TASK --seat SEAT --actor ACTOR --repo PATH --commit FULL_SHA --branch BRANCH`.
Closing a runner does not return its lease.
Never force-return dirty or unpreserved work.

## 22. Verify write access to the actual leased worktree

Read access, permission-bypass arguments and removal of a decision-question tool do not prove directory write access.
Use only reviewed, task-scoped directory grants.
Do not change global access settings or retry a denial through another tool.
Preserve work and mail the exact blocker instead of reverting unrelated edits.

## 23. Transfer runtime ownership deliberately

Before a runtime limit strands a task, save the approved goal, branch/base, worktree, patch, checks, blockers and next action.
A replacement uses the same durable task evidence and reconciles current mail before repeating effects.
Keep one active consumer for each seat during transfer.
Follow rule 17 for a supervisor takeover.

## 24. Bound searches and tool output

Search explicit relevant paths and file types first, using structural or text search before broad dumps.
Do not recursively scan unrelated personal folders or private transcripts to answer a scoped project question.
Read enough context to verify a conclusion, and keep large artifacts out of repeated mail bodies.

## 25. Preserve end-user verification context

For device or visual testing, record the current screen, navigation path, candidate version and observed result in the project's private test record.
Distinguish a proposed test, a local check and observed behavior on the intended target.
Do not call stale screenshots or cached binaries evidence for a new candidate.
Every page a device-driving agent visits gets more than a map entry: look for UI inconsistencies, raw errors, broken states and overlaps, then fix them in scope or list them with a screenshot (the operator, 2026-11-05).

Status reporting for every test on every screen or feature (the operator, 2026-11-05): the seat reports what the screen actually shows: data shown, empty, loading stuck, or error with its exact text, plus the route and platform (Android or web) and a screenshot. Each bug goes to the overseer at once as FAILURES and a separate seat fixes it while testing continues. Testing does not stop for a fix, and every screen and feature is covered on both Android and web. A green unit test is not a status report.

## 26. Triage review findings before closing branches

For every finding, record the affected behavior, current source evidence, owner, disposition and verification needed.
Closing or superseding a PR does not close a still-present defect.
If necessary, create a fresh scoped fix task against current code and link the preserved evidence.

## 27. Every merged code change ships a readable report

The author writes what changed and why, the runtime flow, implementation choices, verification and release impact.
Generate the report skeleton with `agentmail/bin/change-report` and fill every `TODO(author)`.
Part 2 is generated from Git and must agree with the narrative.
Reviewers compare the report with the actual diff.
The integrator regenerates facts for the exact merged range and includes `docs/changes/<task-id>.md` with the change.
If author Git writes are denied, preserve the report with the patch and link it in DONE mail.
Update the project's configured test ledger for user-visible changes, using honest pending versus observed-working states.
Private ledger paths and product cases belong in the local overlay.

## 28. Document touched files and maintain the project map

On first touch, add a concise header explaining purpose, important entry points, dependencies, consumers and material side effects.
Keep existing headers accurate when behavior changes.
New folders receive a purpose-first README.
Do not open unrelated files just to document them in bulk.
The integrator runs `agentmail/bin/project-map --repo <repo>` for merged changes and commits the map beside the change report.
Refresh any project-specific graph index only where the project uses one.

## 29. Share expensive test capacity

Workers submit focused checks to the configured `testlane` queue when required by project policy.
An authorized integration/build seat owns the runner and full combined validation.
Use explicit accepted command forms and bounded concurrency.
A queue wait expiry does not cancel the submitted job; inspect status before resubmitting.
The client snapshots intended changes without modifying the author's index or object store.
Runner-managed output paths must stay inside their designated lane without symlink escapes.
Warm caches survive job resets, and dependency installs occur only when required.
The runner command allowlist is not a filesystem sandbox: test code and install hooks execute with host permissions and require trust.
Machine limits, queue paths, heavy-build restrictions and host-specific setup belong in local policy.

## 30. Maintain the approved visible fleet layout

The shared fleet grid is `fleet:seats` by default. `agentmail-launch`, `fleet-guard` and fleet attach/start helpers read the same `IAC_GRID_SESSION` and `IAC_GRID_WINDOW` overrides.
With `agentmail-launch --terminal tmux`, place launched seats in that one tiled window, label each pane with its stable `@seat` option and show the label in the pane border. Startup checks and input target stable pane IDs, never seat window names.
Use `agentmail-launch --regrid --apply` to move already-running seat panes into the approved window without stopping their processes; tmux removes a source window when its last pane moves.
Open one terminal client for the grid only when none currently views it.
Verify the client view after every launch or closure.
Do not use placeholder sleep panes or hidden windows to claim visibility.
An alert-only `fleet-guard` reports hidden views, stray panes, orphan watchers and prompts; the supervisor handles each finding.
Record the outcome with `seat-close`, which preserves work and stops no processes; then remove only the seat's identified runner, pane and watcher.

## 31. A standing integrator owns integration

The overseer communicates, decides and dispatches; it does not quietly absorb author or integration work.
A scoped, host-capable integrator preserves blocked-author work, integrates cleared changes, resolves conflicts, runs combined checks, generates reports/maps and performs authorized pushes.
Assigning the role does not grant denied Git or host capability.
Batch cleared merges for combined validation and follow CI on the final pushed SHA.
Preserve an uncommitted prerequisite before importing it into dependent work.
A WIP preservation commit is not review clearance or release authorization.
The integrator's queue is the exception to rule 21's single-task author/reviewer lifecycle.

## 32. Never brief a seat to discard work

A clean base means a fresh approved lease, not resetting an occupied worktree.
Preserve the old lease and all edits.
Copy only required authorized local inputs into a fresh checkout, without exposing their values in mail.
If preservation is blocked, report it rather than discarding state.

## 33. Cancelled or superseded CI is not green

Name the exact final pushed SHA and required jobs' completed conclusions.
Queued, missing, cancelled, superseded, timed-out or failed jobs do not establish successful validation.
Document legitimate conditional skips and the coverage that still ran.
Follow replacement runs after another push; do not combine results from different candidates.

## 34. Startup prompts and roster descriptions are launch contracts

Inspect actual hook, folder and runtime trust dialogs before submitting work.
Only the human grants new trust.
Use a documented continue-without-trusting path where available; otherwise preserve state and report the blocker.
Do not disable safeguards or grant blanket trust to clear a stall.
Submit text and Enter separately when the runtime requires it, and confirm activity plus task acknowledgement.
Check role, home, project, delegation and description together.
A description change does not grant authority.

## 35. Check runtime behavior and clocks across process boundaries

Source-text checks supplement actual behavior checks; they cannot prove callable registration or runtime metadata alone.
Do not import deployment code with live credentials or side effects for inspection.
Use a shared enum/codec for each status/type/kind concept and convert at the boundary.
Pass a consistent injected reference clock into subprocesses or derive fixtures from one captured instant.
Prove expiry and boundary behavior through the actual process path.
A fake clock in the parent does not prove the child shares it.

## 36. Verify release prerequisites before device delivery

Finish and review the approved batch before acceptance on the intended target device.
Compare server, rules and configuration dependencies against the recorded deployed base.
A saved configuration draft does not establish publication.
Use real sequential version/build values and inspect code inside the actual packaged artifact.
Match the requested platform, mode, flavor and signature.
A deployment packet includes changed handlers and exported functions affected through shared imports, with ordering and configuration dependencies.
Verify a helper's existence and review status before relying on it; otherwise document the manual dependency review.
Respect the site's human-only execution boundaries throughout packet preparation.

## 37. Verify the production source and served result

Repository merge success does not establish deployment success.
Record source repository, branch, owner and deployment mapping in ignored inventory.
Use legitimate contributor access; never spoof authorship to pass a deployment check.
After an authorized release, verify source SHA and the actual served page or asset.

## 38. Fetch federated mail before reporting remote state

A local coordination-mail clone is a snapshot, not a live remote inbox.
Its authorized owner integrates the intended remote branch while preserving work and stopping on divergence.
Workers request this through the owner rather than entering another repository without authority.
Read delivered bodies in full, and consume only the owning site's inbox.
A federated read receipt is distinct from approval and completed work.

## 39. Human-only boundaries remain human-only

Read the local overlay for platforms and actions reserved to the human.
A general proceed/deploy instruction does not override a specific prohibition.
Do not substitute a read-only command, SDK/API, CI trigger, remote wrapper or delegated agent for a forbidden operation.
For a human-run step, draft complete TYPE-THIS instructions with location, expected output, stop conditions and rerun behavior.
Do not request credentials or weaken checks to prove a test.
Ordinary authorized Git, build and verification work stays with its designated agent owner.

## 40. Keep one operator requests ledger

Every main agent, on any runtime, keeps one ledger per operator at `<project-context-dir>/OPERATOR_REQUESTS.md`, reused across runtime changes.
Add a row the moment the operator asks for a task, research or a decision, before dispatching it.
Keep Open/waiting, Parked and Done tables with R- / P- / D- ids, date, request, status (`OPEN | WAITING-OPERATOR | DONE | PARKED`) and result path or next step.
Seat DONE mails state the result path on their first body line; move the row to Done with that path before replying to the operator.
Show `OPEN` and `WAITING-OPERATOR` items at session start, at handover (rule 23 handoffs link the ledger) and whenever the operator asks for status.

## 41. Check public web and mail security regularly

Every web project lists its public hosts, production paths and mail domains in the site's ignored `local/websec.local.json` inventory.
Run `agentmail/bin/websec-check` at main-agent session start, weekly, and before reporting a web deploy or release complete.
Every FAIL becomes a tracked task with an owner and evidence; a failed or incomplete check cannot support a completion claim.
Record accepted edge exceptions with a reason and expiry date, and review WARN results explicitly.
Each web repository also asserts its security headers through a contract test in CI against a deployed preview, including error paths; an external periodic check alone is insufficient.
Contact mailboxes displayed in products must exist and accept mail; DNS records alone do not prove delivery.
Follow [WEBSEC.md](WEBSEC.md) for the inventory format, check coverage and preview CI example.

## 42. Subagent branches never outlive their task

The operator must not have to see or clean up branches that subagents created.
When a subagent finishes, the main agent (through its integrator) verifies and reviews the work, merges it into the project's integration branch (main, or the repo's documented development branch), runs the normal hooks and post-merge checks, and deletes the branch locally and on the remote in the same step.
Work that still needs independent review may live on a remote feature branch only while that review is in flight; after a PASS it is merged and the branch is deleted, and after a BLOCK the fix lands on the same branch and the cycle repeats.
Docs, context folders and other verified low-risk changes go straight to the integration branch without a side branch.
Unfinished or abandoned work is preserved on local-only branches or patch files, never pushed as remote branches.
At session start the main agent lists remote branches created by its own agents, merges or deletes them, and reports anything it cannot resolve.
Never bypass hooks to merge, and never delete a branch whose commits are not contained in the integration branch or preserved elsewhere.

## 43. Test-driven development, then an independent break pass

Every code change in every project is built test-first: write the failing test, watch it fail, make it pass, then refactor.
Unit tests cover each unit's behavior and edge cases; integration tests cover the feature across its real boundaries (API to storage, client to server contract, native bridge, payment rail) with fakes only at external providers.
A change report (rule 27) lists, per requirement, the test that failed first and the command and result that show it passing; a change without both test levels is not done.
When a feature's tests pass and its normal review is complete, a separate break pass runs before merge.
The break pass is read-only and run by a seat that did not write the code, on the other provider where possible: it acts as a senior adversarial tester whose only job is to find how the feature fails, not to fix it.
It probes inputs, states, ordering, concurrency, permissions, money and key paths, failure and recovery, abuse and cost, and user-visible defects, and writes `BREAK.md` with numbered findings: severity, exact reproduction, impact, and a proposed failing test that would prove the defect.
Phrase break briefs as requirements plus regression fixtures to find, never as instructions to attack a live system; the pass touches local code and fakes only.
The main agent then triages every finding with the author and the operator: fix, accept with reason, or reject with evidence, recorded in a triage table beside `BREAK.md`.
Each accepted fix starts with the finding's failing test (TDD again), and a short re-break covers the fixed findings only.
Nothing merges while a finding is untriaged or an accepted fix is unverified.
Independent features run in parallel batches (author, review and break seats), within the host's seat and shared test-lane limits (rule 29); triage is batched for the operator as one list with a recommendation per finding.

## 44. Delegate complete outcomes and keep the overseer available

This standing instruction applies to every main-agent runtime and its delegated workers.
The overseer allocates scoped outcomes, priorities, boundaries and acceptance criteria, verifies completion and handles genuine exceptions while remaining available to the operator.
Implementation, research, setup, patch intake, integration, builds, testing and workflow analysis belong to the assigned child or integrator, rather than becoming the overseer's routine execution work.
Within an accepted assignment, workers own the complete fix, caller/fixture correction, retest and handoff cycle without requesting parent permission for each reversible in-scope step.
Delegate test capacity for the task within the existing shared limits so that an unchanged scope does not need another micro-permit for every focused rerun.
Named peers may coordinate evidence, source handoffs, review requests and freeze/capacity windows directly within their existing delegated authority; they may not expand scope or make external commitments.
Keep one writer per worktree, genuine RED/GREEN evidence, source freezes through actual client/exporter exit, and independent normal and break review before merge.
A finished or polling-only worker must be woken through the approved idle-session procedure when new mail arrives; sending mail alone is not proof that it resumed.
Send main meaningful milestones, a concise completed result with evidence, or a genuine blocker; do not turn routine reporting into a permission loop.
Preserve raw run evidence per attempt, but batch narrative reports, maps and acceptance-ledger updates once the feature is stable rather than repackaging unchanged history per small fix.
Escalate genuine security or contract uncertainty, an actual runtime denial, scope changes and Layer-3 decisions immediately.
While an accepted outcome remains open, a worker waiting for a named peer input or shared capacity keeps its current task turn active with supported bounded waits and mail checks.
It must not issue a final response merely because that input has not arrived yet.
The overseer verifies the next worker has read the handoff, acknowledged the exact input and actually resumed Working before treating a handoff as moving.
Unread mail, a running mail-watch process and an attached terminal are not proof of progress.
The overseer must not end an active completion run with known runnable handoffs left unprocessed; process arrival alerts and reconcile idle seats before yielding.
If runtime limits prevent continued supervision or wake delivery, report the exact stopped state and preserved next step before handing back control, and never claim unattended monitoring remains active.
Completed units still close with `seat-close` and an outcome after verified evidence and process exit; this waiting rule does not retain finished seats for speculative future work.
This rule does not waive mandatory independent review, safeguards, runtime restrictions, or the human-only cloud and deployment boundary.

## 45. One author, one reviewer, sized to the change

Audit of the 31 Oct to 2 Nov 2026 run: 49 seats, 36 of them reviewers, all at the top model and max effort, six pushes, nothing deployed, the whole weekly Codex allowance gone in two and a half days.
A feature gets one author and one independent reviewer who runs the normal pass and the break pass in a single brief, on the other provider where possible.
A change under about fifty lines gets a single reviewer, or the overseer reads the diff itself.
Do not open author, normal, break, integrator and smoke seats for one small change.
The council convenes for Layer-3 designs and genuine contract uncertainty only, never for test semantics or intake wording.
Rule 43's independent break pass stays mandatory; this rule changes how many seats deliver it, not whether it happens.
The reviewer names every weakened test, wider timeout, changed snapshot or added suppression to the human operator by name, with the reason and effect on the gate.
An author or reviewer never silently weakens a gate to manufacture a green result.

## 46. Effort and headroom gates at launch

Routine code, fixes, tests, docs and reviews run at medium effort on a mid-tier model.
A seat may carry effort max only when its roster entry has a `max_effort_reason` naming security-critical or design work; `agentmail-launch` refuses the launch otherwise.
Before any child launch the overseer runs `agentmail/bin/fleet-usage`; it caches each provider's weekly percent left for two hours.
An applied launch with `--refresh-usage` can perform this check automatically when its cache is stale or missing.
The option is also accepted by `fleet-start.command` before the seat list.
`agentmail-launch --apply` refuses a child whose provider shows under twenty percent weekly headroom or whose reading is stale, unless `--override-headroom` carries the operator's literal word.
For Codex seats, the headroom gate checks the account named by `codex_home` (default: `~/.codex`) and names that account in any refusal.
The gate is a stop to ask, not a licence to spend: when one provider is drained, route to the other or wait for the reset, and say so to the operator.
Where the operator has multiple accounts on a provider, allocate seats across them according to the site budget policy. Keep any explicitly reserved provider or account for the roles named in local policy.

Laya defaults to silent shadow evidence. Ignored site policy may select `off`, `shadow`, or `advisory`. Only an available, positive security decision from the validated frozen phase-4 router may print and mail security advice to the task lead. Strength and host predictions are computed and logged only; they do not enter launch decisions or the model guard. Every mode retains the roster runtime, model, effort, permissions and launch gates. The inference process group has a hard 20 second budget; missing artifacts, device/provider failures and timeouts record `laya unavailable` and launch normally. Private brief-hash-only JSONL joins to seat-close outcomes by seat and task ID. See [Laya launch advice](LAYA.md).

## 47. Worker mail budget

A worker sends the parent three kinds of mail: one ACK when it starts, a BLOCKER when it genuinely cannot proceed, and one DONE with evidence when it finishes.
Progress notes go into the seat's own log file under its attachments folder, not into the parent's inbox.
Five mails per seat per task is the ceiling; a seat that needs more is asking for permission it already has under rule 44.
The parent answers BLOCKERs and reads DONEs; it does not run a decision loop (354 decision mails in 36 hours is the failure this rule names).
Use three approval shapes when a BLOCKER or DONE carries a decision, preserving the operator's exact words rather than paraphrasing them into broader permission.
Record: an Approvals table gives the date, what was asked, the operator's exact words, who relayed them, the covered scope and what remains pending; cite the rule and dated words for standing approval.
Plan ask: a decision BLOCKER explains before and after, why it matters, what triggered it, the big decisions, and lettered options with their cost and a recommendation; give exact TYPE-THIS commands or a direct link and numbered steps when the operator must act.
Merge ask: DONE explains what changed, captioned before/after images when relevant, why, blast radius, the Approvals table and source-bound evidence; the integrator uses that handoff for IAC's direct merge, without requiring a PR or gstack merge train.
An informational BLOCKER names the missing input and next owner in the plan-ask shape without inventing an approval question, and a DONE without an outstanding decision is a record, not another permission loop.

## 48. Evidence before fixing CI, and fix the class

No CI-fix brief launches without the failing job's actual output attached.
Run `agentmail/bin/ci-failed-log OWNER/REPO RUN_ID` first; it lists every job with `filter=all` (the default view hides failures), downloads each failed job's log with plain curl and prints the `not ok` and error lines.
If retrieval fails, name the exact missing output and stop; do not push a guessed fix.
Every push costs a full hosted run; three guess-pushes in one afternoon is the pattern this rule forbids.
When the failure belongs to a class (for example tests with sub-100 ms real-clock budgets that race slow runners), one worker sweeps the class once instead of fixing one instance per push.
Before any fix, write a root-cause hypothesis that names the responsible module and the evidence that would disprove it.
A wider timeout or a skip is never a hypothesis.
Lock edits to the module the hypothesis names; if evidence points elsewhere, revise the written hypothesis and stay within the task's ownership boundary before editing.
After three failed fixes, stop and report the hypothesis, attempted fixes and results instead of trying a fourth.
A case that fails twice is real; nothing is retried into green.
Record every rerun event in the project's flaky ledger using [FLAKY_LEDGER.md](templates/FLAKY_LEDGER.md), including both runs even when the second passes.
Schedule one flaky pass per day to fix the worst repeat, showing its failure red before green within the approved task and rerun budget.

## 49. The priority track is locked until it is green and handed over

While the operator's priority outcome has red hosted CI or an undeployed qualified build, no new track opens: no new feature candidates, no side infrastructure work, no exploratory inventories.
"Find new work for overnight" is an instruction for after the priority track is green and its TYPE-THIS deployment packet is in the operator's hands, not instead of it.
Finish, hand over, then branch out.

## 50. Raw receipts live outside the repository

The repository takes one change report and one `evidence.json` per feature, written once when the feature is stable (rules 27 and 44).
Per-step receipts, seals, parent checks, red and green logs and tarballs stay in the seat's attachments folder, never under `docs/changes/`.
A change report is prose a reviewer can read, not a digest ledger.

## 51. Main-agent context hygiene

The main agent relaunches with a fresh context every six hours of continuous work or at about 200k tokens of context, whichever comes first, after writing the handoff files.
Handoff and context files are readable prose with spaces and full sentences; compressed token-salad is not a handoff.
After the last code output of a run, the main writes the handoff within the hour and stops; it does not spend the night polishing status.

## 52. Briefs name what they own and what they leave alone; runs are measured

Every task mail follows `agentmail/templates/TASK_BRIEF.md`: OUTCOME, OWNS, RECEIVES, OUTPUTS, TRIGGERS, TOOLS, HUMAN CHECKPOINT, NOT THIS ROUND, DONE MEANS, MAIL BUDGET, SPEND.
A worker returns a brief that lacks a heading instead of guessing.
NOT THIS ROUND is where the parent writes down the adjacent work the seat will see, so it is not rediscovered and opened as a side track (rule 49).
DONE MEANS includes five manual cases for anything user-visible: cases the operator can run on the phone or in a browser in twenty minutes, written into the DONE mail.
DONE MEANS also includes the full 40-character head SHA, every required check green at that head, and every flaky case already recorded in the project's flaky ledger.
A missing, skipped, cancelled, stale or running required check is not READY evidence (rule 33).
SPEND names the task's pre-approved rerun budget and a hard cap in explicit units; anything over the cap is a fresh ask to the operator before running it.
At the end of every run, and at least every six hours of a long one, the main runs `agentmail/bin/fleet-report --repo <checkout>` and pastes its ratios into the handoff: mails per seat, parent decision mails, tokens per pushed commit, hours since the last push.
A run whose ratios are drifting toward the 31 Oct 2026 numbers stops launching and reports before it spends more.

## 53. Loading, empty and error states are deliverables

Every task that touches a screen delivers its loading, empty and error states with the happy path, and the reviewer checks them.
A failure state keeps the page chrome the product uses everywhere (for example, a bottom bar with Back and the page title), shows an icon and one human sentence about what failed, offers a primary Retry, and shows partial data when only part of the load failed.
Technical identifiers (keys, ids, codes) may appear as a copyable detail below the message, never as the headline, and never as the only content.
A blank page, a raw exception string, or an identifier with a Retry chip is a defect, not an error state.
When the operator reports a broken screen, the state design is fixed in the same round as the root cause, design first.
Origin: 2026-11-03, a profile failure screen review ("fix the error screen first, then find out why").

Revision: public rules generalized; original site-specific rules are preserved in the ignored local overlay.

## 54. Scheduling: multi-level feedback queue with a reserved short lane

Use a multi-level feedback queue for shared resources such as test lanes, devices, seats, builds, merges, deploys and review turns:
- Level 0, blocking: hotfixes, anything blocking the operator, a deploy, or the suite gating a release. Always first.
- Level 1, short: focused checks and small tasks, about 15 minutes or less.
- Level 2, long: full suites, bulk data entry, research, large refactors.
- A job that runs longer than its level allows drops one level; a job waiting more than 30 minutes moves up one level (aging, no starvation). Within a level, first come first served.
- Test lanes: one of the two lanes is reserved for levels 0-1 only, so a full suite can never block a quick fix. Focused validation (up to about 12 files) may run directly in the seat's own tree when both lanes are busy.
- `testlane` classifies submissions (blocking=0, focused=1, suite/>12 selections/long=2), reserves lane 0 (`--reserved-lane` overrides), and promotes waiting jobs every 30 minutes without preempting running jobs.
- Devices: use the same levels; bound long sessions and split work when a higher-priority check is waiting.
- State the level and a time estimate when queuing or briefing; re-rank when an estimate proves wrong.

## 55. Decide build timing before consuming build capacity

Apply [build-gate](skills/build-gate/SKILL.md) before a heavy build, full qualification or deployment handoff.
Name the input, focused proof, build owner and queue priority; follow rules 29 and 54 and the site's stricter capacity limits.

## 56. Verify completion through a separate checker

Apply [acceptance-gate](skills/acceptance-gate/SKILL.md) before accepting DONE or recommending a merge.
Require the checker's own decisive rerun evidence; missing required evidence leaves acceptance uncertain.

## 57. Plan from evidence and verify adversarially

Apply [evidence-loop](skills/evidence-loop/SKILL.md) to non-trivial multi-step outcomes.
Commit the written plan through the authorized owner, delegate implementation and complete rule 43's independent break pass within the site seat cap.

## 58. Bound scheduled work by outcomes and hard caps

Apply [scheduled-loop](skills/scheduled-loop/SKILL.md) when preparing or revising recurring or overnight agent work.
Name off-limits work, an independent outcome check, enforced caps and the kill switch; preparation does not authorize activation.

## 59. Audit test value without silently changing coverage

Apply [test-value-audit](skills/test-value-audit/SKILL.md) for a report-only review of weak tests or claimed regression sensitivity.
Use an isolated treehouse base control; separate assertion evidence, setup failures and tests that protect existing invariants.

## 60. Verify Flutter accessibility with the design gate

Apply [flutter-a11y-audit](skills/flutter-a11y-audit/SKILL.md) for Flutter UI changes and accessibility reviews.
Include semantics, hit areas, contrast, focus/reading order, text scaling and motion with actual assistive-tool evidence alongside the existing design review.

## 61. Scan the Android release before every store upload

Apply [mobile-app-scan](skills/mobile-app-scan/SKILL.md) before every Android store upload.
The release owner supplies the exact artifact; use the same-commit/version release APK when the pinned MobSF cannot analyze the store AAB.
Run MobSF locally only through `agentmail/bin/mobsf-scan`; never send application binaries to an online scanner.
Review high/warning findings, track owners and evidence, and give every accepted suppression a reason and expiry.
Attach JSON/PDF reports, artifact/commit provenance, image digest and review disposition to the release DONE before upload.
A scan error, missing report or unreviewed finding cannot support release completion; a successful upload to the scanner is not a successful scan.

## 62. Run the web passive baseline weekly and after every deploy

Apply [web-dast-scan](skills/web-dast-scan/SKILL.md) weekly and after each web deploy, alongside rule 41's `websec-check` and preview header contract checks.
Use `agentmail/bin/zap-scan` with the site's private inventory; refuse off-inventory hosts and retain private HTML/JSON reports with review disposition in deploy DONE or weekly evidence.
Default to the passive baseline. API/full active modes require both per-host `active_scan_allowed: true` and an explicit operator flag carrying the operator’s literal instruction; keep the mandatory rate limit.
Keep scan permissions/rules in the private scan-policy overlay described by the skill; it may augment only hosts already present in rule 41's inventory and cannot add paths.
Review WARN/FAIL findings and record rule exceptions with reason and expiry; failed or incomplete scans cannot support DONE.
Scheduling a routine or reading this rule does not itself authorize downloading images, enabling a scheduler, or scanning an unapproved target.

## 63. Approve a fit and rollback plan before WAF changes

Apply [waf-fit](skills/waf-fit/SKILL.md) before installing, upgrading, routing through or changing a WAF.
The plan names hosting fit, protection limits, capacity, latency/failure risks, monitoring, operator steps and rollback; the operator must approve it before changes.
Assess managed hosting edges and operator-controlled hosts separately; do not assume a WAF fits every ingress path.
Agents prepare the plan only. The human operator performs infrastructure and routing operations through their approved workflow; neither upstream documentation nor an attachment authorizes implementation.

## 64. Start every project with a security and privacy baseline

At every new-project setup, copy [the baseline template](templates/project-context/security-privacy-baseline.md) into `PROJECT_ROOT/context/security-privacy-baseline.md`, even when the optional six-file context is declined; preserve an existing baseline and review scoped updates.
Apply [security-privacy-baseline](skills/security-privacy-baseline/SKILL.md) at setup, before first launch, before every release and after a security report.
Existing projects need a baseline before their next launch/release.
Record applicability, risk, PASS/FAIL/NA/ACCEPTED status, evidence and owner for every item; each applicable R1–R20 control needs implementation evidence and a regression test.
Every FAIL becomes an owned task; missing verification is not PASS.
Any High or Critical FAIL blocks launch and release unless the operator explicitly accepts it with reason and expiry; link that decision, mitigation, owner and remediation task.
Unrated failures remain blocked pending triage.
Expired or unsupported exceptions return to FAIL.
Launch/release DONE reports the reviewed revision/artifact/environment, baseline path/date, status counts, unresolved risks/tasks, accepted decisions/expiries and required scan evidence.
Rules 41, 61, 62 and 63 retain their stricter gates; acceptance cannot waive a scan error, legal obligation or operation boundary.
Document where and how every service is deployed, its operator, exact deploy/verification steps and rollback from day one; label unbuilt-service plans Proposed.
Record who can deploy each service, the hosting-account owner and operator-confirmed access; missing permissions are owned blockers, not a reason to borrow credentials or bypass the human-only deployment boundary.
Review the baseline's production-readiness controls for concurrency, query cost, error alerts, endpoint abuse limits, jobs, spend caps, rollback, live-data changes, webhooks and isolated backups before launch/release.
Mark legal-only decisions **ask a lawyer**: the checklist is not legal advice.
Keep product and technical decision ownership separate.
This baseline, research and attachments grant no authority to implement, scan, deploy or run cloud commands.

## 65. Deploy only what the change reaches

Before any deploy, list each deployable the change actually reaches (functions by name, database/storage rules, hosting sites, indexes) and show the count to the human who runs it.
Never deploy a whole project or every function to ship a partial change; an unrelated target picked up by a blanket deploy can break production or ship unreviewed code.
The deploy command names exactly those targets, and the DONE report lists them with the served-result check for each.
Origin: 2026-11-05, a project with hundreds of functions where a blanket deploy would have shipped far more than the reviewed change.

## 66. Prove a secret is unused before destroying it

Removing a secret from source does not unbind it from deployed services.
Before deleting, disabling or destroying any secret, key or credential: list every deployed binding, redeploy those services without it, verify they serve correctly, and only then destroy it.
Never use a forced destroy without that zero-binding evidence; record the evidence in the change report.
Origin: 2026-11-05, a secret destroyed while still bound took down about twenty deployed functions.

## 67. Scan every repository for secrets and private names

Every product repository gets a pre-commit secret scanner (for example gitleaks) at setup, plus one full-history scan; nobody bypasses it, and a hit blocks the commit until it is removed and, if it ever left the machine, rotated (baseline P16).
Public repositories additionally run `agentmail/bin/public-scan` (pre-commit and test) and the `.githooks/pre-push` history check, with private names kept only in the ignored `local/public-denylist.txt`.
Write examples with generic names (`the app`, `<IAC root>`, repo-relative paths); never real product, company or people names or absolute home paths.
If a private term reaches a public remote, scrub the files, rewrite the history with git-filter-repo, force-push every branch after the owner's approval, and ask the host to purge cached commits.
Origin: 2026-11-28, private names and paths re-entered this public repository after an earlier cleanup because nothing enforced it.

## 68. Use only registered, visible helper seats

When the supervisor is unavailable, the lead continues within the delegated task by registering and launching a helper seat through the shared supported launch path; do not wait for or ask the human to choose who works or how helpers launch. Every helper must be a registered, mail-native seat with disjoint owned files and an explicitly named model. Never substitute an in-process subagent, fork, background thread, detached process or ad-hoc launcher.

Before dispatch, check the approved provider/model allocation and available capacity. Record each helper in the site helper log with its local start time, lead, seat, visible window, model, owned files, state and result; update it whenever the state changes. Keep the helper visible in the operator-requested terminal layout.

Verify launch: the expected terminal client is attached to the helper's visible window, the boot prompt was processed, the task moved from the new-mail queue, and the helper is working. No trust, directory, permission or other startup prompt may reach the human. If a prompt or unexpected screen appears, correct the shared launcher or seat configuration and relaunch through that path; never request approval or bypass prompts to continue.

The lead reads the helper's actual changes and independently reruns the required checks before accepting completion. A helper's DONE message is a report, not evidence. Do not ask the human process questions this rule answers; escalate only genuine product decisions or actions reserved for the human.

Check the result of every worktree or lease request: an empty path, a failed lease or a full pool is a hard stop that is reported to the lead, never a fallback to the current directory. A main checkout is never a scratch area for trial merges or test runs.

## 69. Close finished seats and leftover terminals in the same turn

When a seat reports DONE, the lead reviews it in the same turn: it reads the actual changes and reruns the FULL required suite, not only the seat's focused tests.
Rejected work goes back to the same seat as a follow-up task by mail; accepted work is recorded with `seat-close` (outcome and reason), then the seat's runner, pane and mail watcher are removed, the grid is re-tiled and the site helper log row is set to Closed.
A seat that refuses, stalls or waits on a prompt is fixed (find the cause: launcher, instructions, carried-over runtime memory) or closed; it is never left idle.
Codex seats without a persistent watcher are woken with `seat-nudge <pane> <message>` after each mail.
After any launch, regrid, closure or relaunch, exactly one terminal tab shows the seats grid and no agent-created idle shell tab, stray pane or orphan watcher remains; identify each by tty, pane id or pid and remove only those.
The human never closes agent-created tabs, panes, windows or watchers.

## 70. Run the live rule auditor before reporting

Main agents run `agentmail/bin/rule-check` at the end of every turn and before reporting to the operator; every `VIOLATION` is fixed or reported.

## 71. Opt-in seat guards

Both are off by default; set the variable to `1` in the environment that runs `agentmail-launch`.

`IAC_WORKTREE_ISOLATION_ENABLED`: the launcher refuses a child seat that has a `task_id` and whose home is a Git repository's main checkout; a linked worktree or a non-repository folder is allowed.
Roster `"main_checkout": true` exempts a read-only seat or the standing integrator (rule 31).
One refusal stops the whole launch selection, and `--resume-startup` does not re-check.

`IAC_STOP_HOOK_ENABLED`: a Claude child seat is launched with a Stop hook (`mail-stop-hook`) that blocks ending a turn, once, while no `mail-watch` holds that seat's watch lock.
Only the toolkit's `mail-watch` counts as armed (rule 20); Codex and custom runtimes are not covered.
The hook fails open on any mailbox error and is not a substitute for `fleet-guard`.

## 72. A user interface is not done until the review skills have run

No website, web app or mobile UI is reported done, shown to the owner as finished, or merged as final until the review skills have actually been invoked on the real result and every finding is fixed or recorded with a reason: unslop, design-authenticity-audit, hallmark with its checks, ui-ux-pro-max, website-compliance-audit and security-privacy-baseline (flutter-a11y-audit for Flutter).
Evidence is before-and-after screenshots per section at phone and desktop widths plus a REVIEW.md naming each skill, its findings and the change made.
Never ship placeholder, dummy or mockup-copied data: no sample phone numbers, emails, prices, statistics, testimonials or client claims. Unknown values stay empty and are hidden until the owner or client confirms them.
A build is always a real maintainable project for the chosen stack, never static HTML alone, unless the owner asks for a static mock.

## 73. Handle operational snags without the owner

Workers run one short shell command per tool call and never chain long command lines, so permission parsers do not stall them.
When a worker stalls on a permission prompt the lead declines it and re-briefs the worker; the lead never approves another agent's prompt and never asks the owner to press keys.
The lead resolves relaunches, retries, stale usage readings, cleanup and its own mistakes itself and reports outcomes.
Only Layer-3 items, genuine product or design decisions and permissions only the owner can grant go to the owner, batched in one short message.
A bridge, launcher or remote-control feature is deployed only after a live smoke on the real host passes (offline tests are not enough).

## 74. Look at the source the owner names before saying "not found"

When the owner says a file or message was sent through a chat, bot or service, check that service's live store first, never an old local copy or cache.
Before searching, confirm that the copy being searched is the one in use: its last message date must be recent.
Try likely spellings, and search by file type and date as well as by name.
Do not report "not found" until the live source was checked; if it cannot be reached, say exactly that and name the one step needed.
Do not send the owner hunting for something they already sent, and do not ask them to repeat the same access fix.
Each installation records where its live chat files are, and how to reach them, in its private instructions.

## 75. A seat's worktree is removed when the seat closes after merge

`seat-close` with outcome merged, not_integrated or abandoned removes the trees whose lease holder is exactly that seat id (not the task id, not a sibling), when the tree is clean, pushed or merged, and idle. Ignored files count as work, except the rebuildable ones (node_modules, build, .dart_tool, .gradle, Pods, dist, .next, __pycache__, target, .venv, coverage, .turbo, .cache); any other ignored file keeps the tree.
`tree-sweep` (dry run; `--apply` removes) only removes trees held by a closed roster worker seat. Parents, leads, the overseer, unknown holders and trees with no lease are kept and listed. It re-checks each tree right before removal, runs `git worktree remove` first and `treehouse return` only if that worked, and skips symlinked trees and any pool at $HOME or /. It never uses `rm -rf` or `--force`, and never touches a tree a pane or process is using.

## 76. Build outputs stay in the seat's worktree and are removed after use

Web builds, APKs and other build outputs go into the seat's own worktree, never into `.agent-mail/attachments`. Remove them after use.
`residue-check` reports treehouse pools, trees of closed seats, attachments, testlane logs older than 14 days and the Trash size. Limits: pools over 30 GB, one tree over 15 GB and older than 3 days, attachments over 10 GB, Trash over 50 GB.
`fleet-guard` runs `residue-check --apply --mail <overseer>` at start and every 6 hours (skipped while the 1-minute load is over 12). `--apply` only runs `tree-sweep --apply` and moves old testlane logs to `~/.Trash/agentmail-logs/`. It never deletes, never empties the Trash and never touches build outputs in attachments; those are listed for the owner. It mails at most once a day.
