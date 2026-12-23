<!-- Introduces the AgentMail toolkit, operational documents and repository-local workflow skills. -->
# AgentMail

**File-based IPC and orchestration for multi-agent AI coding sessions.**

**Current protocol: 1.1.** Read [UPGRADE.md](UPGRADE.md) for existing networks
and [HANDOFFS.md](HANDOFFS.md) for cross-developer research and decision ownership.
The helpers require Python 3.9+ (stdlib only), Git, macOS/Linux; install this
whole directory, including `lib/`. The [SPEC](SPEC.md) defines actual guarantees.

> **Agent-led setup:** ask your coding agent to clone and set up IAC, or give
> it [SETUP_PROMPT.md](SETUP_PROMPT.md) inside your manual clone. It asks for
> the workspace name when needed, selected project URLs and team-mail access,
> then handles the authorized cloning, configuration and checks. No projects
> are bundled or cloned by default; one or two are enough. It keeps a manual
> clone's name and reports pending access/registration instead of claiming ready.

New projects need no repository URL. Setup also offers an optional
[project-context interview](PROJECT_CONTEXT.md): six tailored Markdown files
in the selected project's `context/`, covering scope, architecture, code/UI
standards, agent workflow and evidence-backed progress. Web/mobile/other
follow-ups adapt to the developer; declining creates no context files.
See the [worked web example](examples/web/README.md) for six filled-in
documents; its stack and design are illustrative, not IAC defaults.

Start solo with local `.agent-mail/`. When adding teammates, follow
[TEAM_SETUP.md](TEAM_SETUP.md): create a separate private `.team-mail/`
channel with approval and share its connection through `iac-team.json` in
your IAC fork. A teammate's setup agent reads that descriptor and configures
the shared clone after confirming membership/access. Existing local mail
is not uploaded, and an ordinary Git clone does not execute onboarding.

AgentMail lets multiple AI coding agents (Claude Code sessions or similar),
each owning a different repository, coordinate like processes on an operating
system: durable message passing, live wake-ups, and a supervisor hierarchy —
with a shared directory. No broker or database; watchers/bridges/sync are optional processes.

```
                        ┌──────────┐
              user ───▶ │  PARENT   │  top-tier model, runs WITH permission
                        │  agent    │  prompts — the only agent the user talks to
                        └─────┬────┘
              task / approve / report   (AgentMail messages)
        ┌─────────────┬───────┴──────┬─────────────┐
        ▼             ▼              ▼             ▼
   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐
   │ child A │   │ child B │   │ child C │   │ child D │
   │ repo A  │   │ repo B  │   │ repo C  │   │ repo D  │
   └─────────┘   └─────────┘   └─────────┘   └─────────┘
     runtime-specific permissions and explicitly delegated work;
     model tier assigned per project/task by the parent
```

## The mental model: actors with a supervision tree

Several classic coordination architectures were evaluated for this problem
(the full comparison is in [DESIGN.md](DESIGN.md)). The one that fits is the
**actor model with supervision trees** — the architecture Erlang/OTP has run
telecom switches on for 30+ years:

| Actor model (Erlang/OTP) | AgentMail |
|---|---|
| Actor: isolated state, no shared memory | An agent session, owning one repository |
| Per-actor mailbox, async message passing | The agent's maildir (`new/` + `cur/`) |
| Supervisor process | The **parent agent** — top-tier model, user-facing, permission-prompted |
| Worker processes | **Child agents** — autonomous, unprivileged, one per repo |
| "Let it crash" + supervisor restarts | Sessions die freely; mailboxes and in-flight tasks survive; the parent re-dispatches |
| Selective receive | Reading `new/` oldest-first, acting per message `type` |

Why it fits: actors encourage **separate owned state** (repo boundaries must
be enforced by runtime/OS permissions), **asynchrony**, and
**failure as a first-class event** (sessions end constantly; supervision
handles it). Secondary influences: the *microkernel* idea that the trusted
core should be minimal (here: files and small standard-library helpers), and the *blackboard* idea that shared,
inspectable artifacts beat opaque channels.

## Why files?

Every classic IPC mechanism was considered. Pipes and sockets need both ends
alive at once — agent sessions start and die constantly. Brokers (Redis,
NATS) add an infrastructure dependency and hide messages inside a service.
A shared directory, used with **Maildir semantics**, gives you:

- **Durability** — delivered files outlive sessions; back up important mail.
- **Atomicity** — complete files are linked into the inbox without overwrite;
  cooperating helpers use locks. Task execution is not exactly-once.
- **Auditability** — every message is a human-readable Markdown file; the
  whole conversation history is `grep`-able and can live in git.
- **Zero infrastructure** — works on a laptop, a shared VM, or a synced
  folder. If you can `mv` a file, you can run AgentMail.

## Layout

```
.agent-mail/
├── roster.json              # who exists, their repo, model tier, capabilities
├── events.jsonl             # append-only task lifecycle evidence
├── <agent>/                 # one maildir per agent
│   ├── tmp/                 # senders compose here (invisible to readers)
│   ├── new/                 # unread mail — the ONLY thing watchers watch
│   └── cur/                 # read mail (moving new/ → cur/ IS the ack)
├── archive/                 # resolved threads, one file per topic
└── bin/                     # mail-send, mail-check, mail-read, mail-watch, fleet-event, seat-close, tree-sweep, seat-task
```

Helpers accept `-d MAIL_ROOT` (or `AGENTMAIL_DIR`).
`fleet-event <event-type> --task-id TASK --seat SEAT --actor ACTOR` appends one locked UTF-8 JSON event; add `--repo PATH --commit FULL_SHA --branch BRANCH` for integration evidence.
`seat-close SEAT --outcome OUTCOME --reason TEXT` atomically records a terminal roster outcome and appends a closed event, without stopping processes. It also removes the seat's clean, pushed worktree (rule 75); `tree-sweep [--apply]` lists or removes finished worktrees.
Merged outcomes require verified `--repo PATH --commit FULL_SHA` (repeat `--commit`); superseded requires `--replaced-by TASK`.
Actor defaults to `AGENTMAIL_SEAT`, with a `roster_owner` fallback for unowned legacy entries. Closure uses the roster task ID, with `--task-id` available for legacy entries.

The current task owner runs `seat-task stop TASK`, `seat-task resume TASK`, or
`seat-task reassign TASK --to SEAT` from its bound session. Each command records
one event and mails the worker. The human override is `--operator` from an
unbound shell. See [task control](SPEC.md#task-control).
Identical closure retries are no-ops; conflicting outcomes are refused.
Event append and roster replacement are separate durable writes, so a crash between them may leave an event before the roster update; errors never report success.
`mail-send --task-id TASK` adds an optional header; task/done/review messages infer it from the worker's single roster task ID when available.
Use each helper's `--help` for accepted enums and flags.

For a first-run workspace, use `bin/iac-join --fork URL` to review a plan, then add `--yes` to act.

## Quickstart

```bash
# one-time setup
./bin/agentmail-init api web bot

# send (composes in tmp/, atomically renames into new/ — never edit in place)
echo "The payments API contract changed, see PR #30." | \
  ./bin/mail-send --from api --to web \
    --subject "Contract change: /api/payments/submit" --ack

# check your inbox (lists new/, full messages, does not ack)
./bin/mail-check web

# read + ack (prints messages, moves them new/ → cur/)
./bin/mail-read web

# live wake-ups (one line per arriving message; safe to restart any time —
# it can never replay history, because read mail isn't in new/)
./bin/mail-watch web

# optional, off by default: no wake-up for bare pickup acks (they stay unread)
IAC_QUIET_ACKS_ENABLED=1 ./bin/mail-watch web
```

Two launch guards are also opt-in ([rule 71](OPERATIONAL_RULES.md#71-opt-in-seat-guards)): `IAC_WORKTREE_ISOLATION_ENABLED=1` refuses a task seat homed in a main checkout, and `IAC_STOP_HOOK_ENABLED=1` adds a Claude Stop hook that keeps a seat from ending its turn without a mail watcher.

## The documents

- **[SPEC.md](SPEC.md)** — the wire protocol: message format, filename
  scheme, atomicity rules, ack semantics, threading, archival. Implement
  this in any language in ~50 lines.
- **[ORCHESTRATION.md](ORCHESTRATION.md)** — the supervisor pattern: parent
  and child roles, per-project model allocation, the permission/escalation
  model that lets children run autonomously *safely*, the peer-mail policy,
  and the task lifecycle message types.
- **[OVERSEER.md](OVERSEER.md)** — running the parent in practice: setup,
  the one-line launch, the handoff-by-mail pattern, the task board, what
  only the human decides, and human etiquette for the tree.
- **[COUNCIL.md](COUNCIL.md)** — cross-model deliberation: setting up
  bridged council seats (Codex, Gemini, …), the convening commands, and the
  standing policy for when a council is (and isn't) convened.
- **[FEDERATION.md](FEDERATION.md)** — one mail network across machines and
  developers, using git as the transport.
- **[DESIGN.md](DESIGN.md)** — why the actor model won over client–server,
  microkernel, brokers, blackboards, and tuple spaces.

## IAC workflow skills

Read the [skills index](skills/README.md) for six original repository-local workflows usable by Codex and Claude seats:

- [build-gate](skills/build-gate/SKILL.md): build timing, focused proof and shared capacity.
- [acceptance-gate](skills/acceptance-gate/SKILL.md): independent checker reruns before acceptance.
- [evidence-loop](skills/evidence-loop/SKILL.md): bounded research, committed plan and break pass.
- [scheduled-loop](skills/scheduled-loop/SKILL.md): charter, independent outcome check and bounded overnight runs.
- [test-value-audit](skills/test-value-audit/SKILL.md): report-only test analysis and isolated base controls.
- [flutter-a11y-audit](skills/flutter-a11y-audit/SKILL.md): Flutter accessibility within the Material 3 gate.

## Live fleet compliance check

Run `agentmail/bin/rule-check [-d MAIL_ROOT] [--lead SEAT] [--grace MINUTES] [--json]` to audit visible tmux seats, live runners and watchers, helper-log state, seat closure, change evidence, and today's local model catalogues. It is offline and read-only; it exits 1 for violations and prints `rule-check: clean` when clear. A missing local helper-log setting is reported as a notice and skips those checks.

Configure the site helper log in the ignored `local/fleet.json` overlay with a `helper_log` path. For example: `{"helper_log":"../fleet/HELPERS.md"}`. Relative paths are resolved from the overlay directory; keep this machine-specific setting out of tracked files.

Task briefs can link directly to these files; no third-party install or global registration is needed.
The index records source credit, inspected revisions/licenses, risks and shared seat boundaries.
Skills do not expand roster delegation or authorize scheduling, cloud operations, publishing or deployment.

## Vendor-neutral by construction

The protocol's only requirements are *reading and writing files*. Any
CLI-based agent can hold a seat in the network — Claude Code, Codex,
Gemini CLI, aider, a cron job, or a human with a text editor. There is no
SDK and nothing to integrate: if it can run `mv`, it can speak AgentMail.
The roster's `model` field is descriptive ("what runs this seat"), not a
protocol concept. The one caveat: the *orchestration* layer's guardrails
(permission hooks, deny-rules, model overrides) are configured per-runtime —
the mail is universal, the leash is vendor-specific.

## Federation across machines

Multiple developers, each with their own supervision tree, form **one mail
network** by making `.agent-mail/` a shared private git repository — see
[FEDERATION.md](FEDERATION.md). Maildir's unique immutable filenames make
ordinary Git collisions unlikely, but conflicts remain possible; a `mail-sync` loop
(pull–rebase–push on an interval) is the entire transport, and arriving
mail triggers the same local watchers as same-machine mail. Cross-site
etiquette: technical facts flow agent-to-agent; commitments flow
overseer-to-overseer.

## Design lineage

The mailbox layout is [qmail's Maildir](https://cr.yp.to/proto/maildir.html)
(1995), which solved exactly this problem — concurrent lock-free delivery to
a spool — for Unix mail. AgentMail adds a message schema, ack semantics
suited to LLM agents, and the orchestration layer on top.

## License

MIT.

### Optional web UI plugins

The optional catalog is independent of the general bootstrap opt-in and is never
installed automatically. These add-ons focus on web UI: `hallmark` designs web
pages, `unslop` refines web interfaces, `hairline` adds interactive line
illustration skills, and `21st` provides a hosted React/Tailwind component MCP.
The 21st service requires an account and OAuth sign-in; requests leave the
machine and the hosted server and its tool descriptions can change.

```sh
agentmail-bootstrap --plugins list
agentmail-bootstrap --plugins plan hallmark unslop hairline 21st
agentmail-bootstrap --plugins install unslop hairline
agentmail-bootstrap --plugins install 21st --yes
```

Plans are read-only. Skill installation fetches the pinned upstream commit and
copies only named skills to `~/.agents/skills`, preserving license and attribution.
Existing names in either `~/.agents/skills` or `~/.claude/skills` are skipped;
configure your runtime to discover the installed directory if needed. Review the
catalog notes first: optional upstream scripts may launch Chrome, install
packages, or use paid services. Do not run hallmark's install hook. The MCP
registration uses the bare hosted endpoint; sign in through `/mcp` after adding it.
No API key is passed or stored by this installer.

The plan prints undo commands for newly installed skills and the MCP registration.
Remove only directories you installed with this command; for 21st also revoke
access through the service. Hairline's optional look script can create
`~/Library/Caches/hairline-look`, which can be removed separately.
