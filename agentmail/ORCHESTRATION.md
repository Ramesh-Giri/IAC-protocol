# Orchestration — the supervision tree

**1.1 implementation note:** this is a coordination policy, not a sandbox.
Use [SPEC.md](SPEC.md), [UPGRADE.md](UPGRADE.md) and [HANDOFFS.md](HANDOFFS.md)
for actual helper behavior and domain-specific decision ownership. The main
agent coordinates product and technical owners; it is not universally above
both. Research/attachments do not authorize implementation or agent spawning.
Routine actions within existing delegation need no extra approval ceremony.

How to run a fleet of AI coding agents so that **the user talks to exactly
one agent** and children work autonomously while remaining visible in the terminal layout the operator requested.

## Supervisor startup

Use [SUPERVISOR_BOOTSTRAP.md](SUPERVISOR_BOOTSTRAP.md) for the current main-agent launch and capability checks.
The supervisor needs a supported approval path for host management; unattended child settings must not be reused blindly for the parent.
Visible terminal identity, process control and an AgentMail round trip are acceptance evidence, not implied capabilities.
The reference macOS layout places all seats and the holder together in one viewed `fleet:1` window named `seats`, with the main in the human's own terminal.
Rule 30 in [OPERATIONAL_RULES.md](OPERATIONAL_RULES.md) supersedes older separate-window advice.

## 1. Roles

### The parent (supervisor)
- Uses an explicitly approved model from the verified local catalog for decomposition, allocation and judgment.
  Do not assume an old example model remains available or is the current default.
- Runs in **normal permission mode** — the user sees and approves its
  actions. It is the single human-facing surface.
- Owns the roster: which agents exist, which repo and model each gets.
- Decomposes user requests into tasks, dispatches them as `task` messages,
  tracks progress, verifies `done` claims, and reports upward in the user's
  language, not the children's.
- Rules on `escalation` requests (§5): approves routine ones itself,
  forwards the consequential ones to the user.

### Children (workers)
- One task per author/reviewer seat, with distinct leased worktrees for concurrent work on the same repository.
  A standing integrator per active repo handles integration (rules 21/31).
  A child NEVER edits outside its repo - repo ownership
  is the isolation boundary, like actor state.
- Run with normal runtime permissions by default. Unattended permission
  bypass requires explicit authorization and separately verified runtime/OS
  safeguards; Markdown instructions do not enforce isolation. The launcher
  supports explicit Claude-worker bypass, but never enables it by default.
- Model tier assigned by the parent (§3) via the roster or per-task.
- Report by mail: `ack` on pickup, `progress` at milestones, `blocked` with
  a precise need, `done` with verification evidence (test output, commit
  hash, deployed URL).

## 2. Topology

```
user ⇄ parent               (conversation; permission prompts)
parent ⇄ child              (task / ack / progress / blocked / done / escalation / approve)
child ⇄ child               (peer mail: spec questions, integration hand-offs)
child ⇄ user                (NEVER — everything user-facing goes through the parent)
```

### Peer mail policy: facts flow sideways, commitments flow up

Children talk to each other directly — routing every spec question through
the parent makes it a bottleneck and corrupts technical detail in relay
(telephone-game). But the two channels carry different things:

- **Peer (child ⇄ child), allowed and encouraged:** questions and facts —
  API details, bug reports, test vectors, integration mechanics. Anything
  whose answer is checkable against code.
- **Up the tree, required:** anything that *changes what ships* — interface
  or contract changes, scope, deadlines, spend. Children may discuss these
  sideways, but the outcome arrives at the parent as a **proposal**, never
  a done deal two workers agreed between themselves.

Why this is safe without the parent reading every thread: all peer mail is
durable files the parent can inspect at any time (visibility does not
require being in the loop), and children MUST surface material peer
outcomes in their next `progress` report. The parent audits; it does not
chaperone.

## 3. Model allocation

The parent assigns models per project — and may override per task. The
principle: **pay for judgment, not for typing.**

| Work | Selection |
| --- | --- |
| Supervisor / hard design judgment | Approved reasoning model with adequate runtime headroom |
| Author / independent reviewer | Approved workhorse appropriate to the task's blast radius and required tools |
| Mechanical work | Smaller approved model only where it can reliably complete the tools and checks |

The current roster and operating-rule routing update take precedence over historical model examples.

Rules of thumb:
- Allocation lives in `roster.json` (`model` field); a `task` message MAY
  carry `model: <id>` to override for that task alone.
- Upgrade a child's tier when its `done` reports keep failing the parent's
  verification; downgrade when a repo's work is consistently mechanical.
- The parent SHOULD note allocation changes to the user — it's the user's
  spend.

## 4. Task lifecycle

```
user request
  → parent decomposes into tasks
  → task message per child          (spec, acceptance criteria, model hint)
  → child: ack                      (accepted, optional ETA)
  → child: progress | blocked       (blocked states EXACTLY what is needed)
  → child: done                     (with evidence)
  → parent verifies                 (runs/reads the evidence — never trusts claims)
  → parent reports to user
```

A `task` message MUST contain: objective, acceptance criteria the child can
self-check, boundaries (what NOT to touch), and where to report. Underspec'd
tasks come back as `question` — that's the protocol working, not overhead.

The original dispatcher owns the tracked task. The worker checks the
current roster owner shown by `mail-read` and follows only that seat's
`task`, `stop`, `resume` and `reassign` instructions. Other seats send
their advice to the owner. If a worker receives that advice as an instruction,
it keeps working under the last authorized direction and forwards the
instruction with subject “routed to owner” and `--in-reply-to` set to the
incoming ID. For typed controls, `mail-read` handles the forward.

Use `seat-task reassign TASK --to SEAT` to hand over control. The receiving
seat then owns task directions and closeout. The operator uses
`--operator` from an unbound shell to intervene. See [SPEC.md](SPEC.md#task-control).

Reviewers independently check frozen patches; the parent decides clearance and a host-capable integrator performs the cleared Git/test/map/ledger work.
Sandboxed authors may deliver uncommitted patches; a role or directory grant is not proof of Git-write capability.
Batch reviewed merges into one combined local validation and one push, then check completed required CI jobs on that exact SHA.
Cancelled/superseded jobs are not green, and a merge is not evidence of deployment.

The parent tracks open tasks (its own todo list or `parent/state.md`) and
nags: a child silent past its ETA gets a `question`; a dead session's task
gets re-dispatched — mailboxes survive, so nothing is lost ("let it crash").

## 5. The permission model — autonomy with a spine

Children skip interactive prompts, so safety moves into three layers:

### Layer 1 — hard deny-rules (mechanical, no judgment)
Configured in each child's settings (e.g. Claude Code `settings.json`
permission `deny` rules + hooks). Non-negotiable floor, including at least:

- cloud/infra CLIs: `gcloud`, `aws`, `az`, `kubectl`, `terraform`
- `git push --force`, tag deletion, history rewrites on shared branches
- deletion outside the repo working tree; `rm -rf` on absolute paths
- package publishing (`npm publish`, `pip upload`), app-store submissions
- anything touching wallets, private keys, payment execution, or `.env`
  secret values

A denied action is not a dead end — it's an **escalation trigger**.

### Layer 2 — escalation to the parent (routine judgment)
When a child needs a guarded action, it sends `escalation` with: the exact
command/change, why, blast radius, and rollback plan. The parent MAY
approve on its own authority things that are **reversible and scoped**:
installing a dependency, a schema migration on a dev database, restarting a
dev service, opening a PR.

### Layer 3 — escalation to the user (consequential judgment)
The parent MUST forward to the human, never self-approve:

- anything moving money or touching key custody
- production deploys / prod data changes
- publishing anything public (repos, packages, posts, releases)
- deleting data that cannot be regenerated
- scope changes to what the user actually asked for

The parent's value is exactly here: the user stops being interrupted for
Layer-2 noise and is *only* interrupted for Layer-3 decisions, with the
parent's recommendation attached.

### Audit trail
Every escalation and ruling is mail — durable files. "Who approved the
migration and why" is answerable with `grep`, forever.

## 6. Spawning children

Use mail-native roster seats through agentmail-run and runtime-specific launch arguments.
For the reference macOS layout, join seat panes into the single viewed fleet window (rule 30).
The supervisor must establish its host-control capabilities first and validate each child's runtime arguments.
Internal managed subagents and headless processes are not substitutes for the requested visible fleet.
The generic protocol can carry mail for other execution patterns, but using another pattern here requires the operator's instruction.

Bootstrap every child with its seat ID, checkout, mail root, watcher-first instruction, task lookup and escalation boundaries.
Require a task acknowledgement before reporting active implementation.
Keep a single persistent watcher where the runtime supports notifications; otherwise check mail at startup and after each step and have the overseer nudge idle seats.
Changed-hook or new-folder trust needs the human; never automate a trust keystroke.
See OPERATIONAL_RULES.md rules 9-17 for launch, visibility and ownership verification.

## 7. The council pattern — cross-model deliberation

For consequential decisions, the overseer MAY convene a **council**:
advisory seats on *deliberately different models/vendors* (e.g. a Claude
overseer consulting Codex and Gemini seats). Different models have
uncorrelated blind spots; a reviewer that shares the proposer's failure
modes is a weak reviewer. A cross-vendor council is monoculture insurance.

Pure convention on existing primitives — no new protocol:

```
convener → each seat:  type: proposal   thread: council-<topic>
                       (question, context links, deadline, quorum rule)
each seat → convener:  type: verdict    same thread
                       (position, reasoning, confidence, best attack)
convener:              synthesizes → decides or escalates to the human
                       with verdicts attached → posts ruling to thread
```

Rules that keep a council healthy:

- **Advises, never decides.** Authority stays on the supervision path
  (overseer → human); a council must not diffuse responsibility.
- **Convene sparingly** — high-blast-radius designs, genuine uncertainty,
  and reviews *of the overseer's own plans* (the one case where an
  independent-vendor reviewer is the only unbiased one available).
- **Quorum is per-question**, declared in the proposal: unanimity for
  security-critical, majority-with-recorded-dissent for the rest.
- **Dissent is preserved** — the thread is the audit trail; a verdict that
  lost the vote is still on file when reality later votes differently.

Council seats are ordinary roster seats (`role: council` as documentation);
any seat can also be mailed ad hoc without convening the full ritual.

## 8. Anti-patterns

- **The parent doing the children's work.** If the parent is editing a
  child's repo, the tree has collapsed; fix the child (better model, better
  task spec) instead.
- **Self-approval loops.** A child asking *itself* whether something is
  safe, or a parent rubber-stamping Layer-3 items "to keep velocity".
- **Chatty status pings.** `progress` at milestones, not heartbeats — every
  message costs attention (and tokens) at the far end.
- **Secrets in mail.** Once in the directory, assume synced and archived.
- **Trusting `done`.** The parent verifies evidence. A child claiming green
  tests is a claim; the parent reading the test output is a fact.
