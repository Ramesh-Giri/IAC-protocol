<!-- Introduces IAC, onboarding, toolkit capabilities and safety boundaries. -->
# Inter-Agent Communication

**Give your AI coding agents a shared direction—and a way to talk to each
other. For solo developers and teams working across connected projects.**

Building a frontend and backend with separate agents should not make you
their full-time messenger. IAC combines optional project-context guidance
with AgentMail, a file-based inter-agent communication protocol, plus a
supervision model and dashboard. You set the goals and approve important
decisions; agents exchange implementation details, questions and evidence
without you copying prompts between sessions.

Joining a workspace that uses IAC?
Start with [developer onboarding](ONBOARDING.md), the [example manifest](projects.example.json) and `python3 bin/iac-bootstrap --dry-run` from your clone.
The bootstrap clones project code separately; it does not provision accounts, secrets or production access.

## Where IAC fits

IAC is the coordination layer around your projects, not an application
framework or a replacement for your coding agent, Git, tests or judgment.
Your main agent coordinates the work; each project agent works from that
project's own context and instructions.

**Want a real Simple / Complex switch?** The
[standalone diagram page](agentmail/diagram/README.md) swaps the two views in
place. Its source is included in this repo and works locally without installing
anything. A GitHub source-file link does not run the page.

**README fallback:** click either heading below to expand or collapse its
diagram; Simple starts open. These sections are not the interactive switch.

<details open>
<summary>✨ Simple — IAC at a glance</summary>

```mermaid
flowchart TD
    YOU("🧑‍💻 You<br/>The ideas. The final say.")
    IAC("📬 IAC · your coordination hub<br/>Main agent + AgentMail")
    WEB("🎨 Frontend agent<br/>Its code + its context")
    API("⚙️ Backend agent<br/>Its code + its context")
    TEAM("🔒 Team mail<br/>Private shared Git repo")
    SAM("👋 Teammate's IAC hub<br/>Their main agent + projects")

    YOU <-->|"Goals ↓ · Updates ↑"| IAC
    IAC <--> WEB
    IAC <--> API
    IAC <-.->|"When you add a teammate"| TEAM
    TEAM <-.-> SAM

    classDef human fill:#fef3c7,stroke:#b45309,color:#451a03,stroke-width:2px
    classDef hub fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:3px
    classDef project fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e,stroke-width:2px
    classDef team fill:#dcfce7,stroke:#15803d,color:#14532d,stroke-width:2px
    class YOU human
    class IAC hub
    class WEB,API project
    class TEAM,SAM team
```

**You steer. Context guides. Agents talk through IAC.**

Each project keeps its own code and context. Agents exchange questions and
answers through mail; your main agent brings progress and approval requests
back to you. Start with one project, add more when needed—or connect another
developer's main agent through optional private team-mail sync.
Solid lines are your local workflow; dotted lines are the optional team
connection. Local mail stays local—sharing a team channel does not upload it.

</details>

<details>
<summary>🔍 Complex — agents, context and the two mail channels</summary>

```mermaid
flowchart TD
    DEV("🧑‍💻 You<br/>Goals, scope and approvals")

    subgraph YOURS["Your workspace"]
        MAIN("🧠 Your main agent<br/>One session, two inboxes")
        LOCAL("📬 .agent-mail/<br/>Local project coordination")
        FRONT("🎨 Frontend agent<br/>Project context + code + tests")
        BACK("⚙️ Backend agent<br/>Project context + code + tests")
        TEAMLOCAL("🔒 .team-mail/<br/>Your private-channel clone")
        MAIN <-->|"Scoped tasks and evidence"| LOCAL
        LOCAL <-->|"API questions and feedback"| FRONT
        LOCAL <-->|"Contracts and results"| BACK
        MAIN <-->|"Reviewed team handoffs"| TEAMLOCAL
    end

    DEV <-->|"Decisions and progress"| MAIN
    REMOTE("☁️ Private mail repository<br/>Shared roster + approved correspondence")
    TEAMLOCAL <-.->|"Optional Git sync"| REMOTE

    subgraph THEIRS["Teammate's workspace"]
        TEAMPEER("🔒 .team-mail/<br/>Their private-channel clone")
        PEER("🧠 Their main agent")
        PEERLOCAL("📬 Their .agent-mail/<br/>Their local coordination")
        PROJECTS("🛠️ Their selected project agents<br/>Project context + code + tests")
        TEAMPEER <-->|"Reviewed team handoffs"| PEER
        PEER <-->|"Scoped tasks and evidence"| PEERLOCAL
        PEERLOCAL <--> PROJECTS
    end

    REMOTE <-.->|"Optional Git sync"| TEAMPEER

    classDef human fill:#fef3c7,stroke:#b45309,color:#451a03,stroke-width:2px
    classDef main fill:#ede9fe,stroke:#7c3aed,color:#2e1065,stroke-width:2px
    classDef local fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e,stroke-width:2px
    classDef shared fill:#dcfce7,stroke:#15803d,color:#14532d,stroke-width:2px
    class DEV human
    class MAIN,PEER main
    class LOCAL,FRONT,BACK,PEERLOCAL,PROJECTS local
    class TEAMLOCAL,REMOTE,TEAMPEER shared
```

- **Context stays with the project.** It guides scope, architecture and
  verification; agents keep it current as the work changes.
- **Local mail stays local.** Each main agent reads both channels and relays
  reviewed handoffs. There is no automatic copying between the two spools.
- **Only the team channel syncs.** Both `.team-mail/` folders are separate
  clones of the same private repository. They do not synchronize project code.
- **Your fork carries the address.** Its optional `iac-team.json` lets an
  authorized setup agent discover the shared channel; it contains no mail.

This shows the new two-channel setup. Existing single-channel installations
keep their verified configuration; see [team setup](agentmail/TEAM_SETUP.md).

</details>

### Solo developer: more structured vibe coding

You do not need a team to benefit. One developer building a web frontend
and an API can use this workflow:

1. **Agree on what to build.** Optionally ask the setup agent to generate six
   tailored context files per project: scope, architecture, standards,
   interactions, working rules and progress. This gives coding agents an
   explicit development path instead of leaving gaps for them to invent
   features, dependencies or architectural choices.
2. **Let the agents coordinate integration.** The frontend agent asks the
   backend agent for the actual endpoint, payload, authentication and error
   contract through AgentMail. The backend agent replies with implementation
   details and evidence; the frontend reports integration gaps in the same
   thread. You no longer have to relay each prompt and response manually.
3. **Review small, verified increments.** Agents check their changes, keep
   project context current and report results or blockers. A proposed API or
   scope change still needs the appropriate approval; receiving a message
   does not authorize arbitrary work.
4. **Reuse the knowledge when needed.** Ask the main agent for a launch brief,
   product FAQ, landing-page copy or a marketing handoff based on approved
   product context and verified features. This is an optional agent-authored
   resource—not a built-in marketing generator or permission to publish.
   Separate planned features from shipped ones and exclude private details.

Context helps reduce drift; it does not guarantee correct code or force an
agent to obey. Agents must actually read it, keep it current, and verify
their work. IAC delivers messages; a running, configured agent must read and
act on them. You can start with one project and optional context, then add
mail-connected agents when coordination becomes useful.

### Teams: the same workflow across developers

When another developer joins, their main agent can exchange research,
Markdown proposals, decisions and project handoffs with yours through a
separately configured private mail repository. Neither developer needs to
copy the other agent's response into a prompt. Each person clones only the
projects they need; mail access does not grant source-repository access.

Product owners retain requirements authority; technical owners retain
architecture and implementation authority, according to the team's agreed
roles. Incoming research is input to review, not an instruction to execute
automatically. See [research and decision handoffs](agentmail/HANDOFFS.md).

Start small: local Markdown context and file-based mail. Private Git mail
sync is optional when you need cross-machine coordination; a separate
project or agent for marketing is not required.

### Start solo → share your fork → onboard a teammate

1. **Start local.** Your main agent and two project agents communicate through
   `.agent-mail/`. No private remote or team setup is needed yet.
2. **Say “enable team mail.”** Your agent follows
   [the team setup guide](agentmail/TEAM_SETUP.md). With your approval, it
   creates a private mail-only repository and clones it as `.team-mail/`.
   Your existing local conversations stay untouched and unshared.
3. **Share the connection through your IAC fork.** The agent saves the private
   repository URL in `iac-team.json` and, with your permission, commits and
   pushes that file to your fork. No messages, credentials or project code
   go into it. A public fork exposes the repository name/URL, so use a private
   fork or share the URL separately if that metadata is sensitive.
4. **Sam clones your fork and asks his agent to set it up.** The agent finds
   `iac-team.json`, confirms joining, and clones the same private repository
   into Sam's `.team-mail/`. You grant repository access and approve his
   registration; his agent handles local configuration and asks which
   projects he wants. It does not clone every project.
5. **Verify a reply.** Both main agents use the shared channel to communicate
   and their local channels to coordinate their own projects. Setup reports
   any pending invitation, registration or remote reply honestly.

Owner prompt:

> Enable team mail for this workspace using agentmail/TEAM_SETUP.md. Keep my
> local mail private. Ask for the private repository owner/name and approval
> before creating it, then save its connection in my IAC fork and ask before
> publishing that connection.

Teammate prompt:

> Clone and set up IAC from MY_FORK_URL. Follow the README and
> agentmail/SETUP_PROMPT.md. Check iac-team.json for the team connection,
> confirm joining with me, and ask which projects I want locally.

The upstream IAC toolkit ships a
[connection-file example](agentmail/templates/iac-team.example.json), not a
real team's URL or mail. **Your fork carries the connection; the private
repository carries the conversations.** `.team-mail/` appears during
authorized agent-led setup, not from Git cloning your fork alone. No Git
submodule, automatic installer or extra mail server is required.

**IAC 1.1:** safer delivery, bounded bridge retries, seat locks, explicit reply
IDs, local-site configuration, and Claude/Codex launch support. Existing users:
read [the upgrade checklist](agentmail/UPGRADE.md) before replacing live helpers.

## Quick start on a new machine

Download `agentmail/bin/iac-join` from your fork's raw file URL and read it before running it.
For example, replace the placeholders in the following commands with your fork's raw URL and Git URL:

```sh
curl -fsSL 'YOUR_RAW_IAC_JOIN_URL' -o iac-join
less iac-join
bash iac-join --fork 'https://example.com/YOUR_ORG/YOUR_IAC_FORK.git'
```

The default is a read-only plan; add `--yes` to act after reviewing it.
Use `--workspace DIR` to choose the destination, `--team-mail URL` for an optional team channel, and repeat `--overlay URL` for your organisation's private IAC layer, if it has one.
Optional `--with-claude` and `--with-codex` install the corresponding agent CLIs.
See [team setup](agentmail/TEAM_SETUP.md) for access and registration.

## Get started: let your agent do the setup

You choose the workspace name and projects. Your agent handles cloning,
local configuration, agent identities, mail setup and verification.
**No project repository is included or cloned by default.** One or two
projects are enough; add more later.

Starting something new? The agent can also prepare a new project folder and
offer **six personalized context files** before implementation—for web,
Android, iOS, cross-platform mobile, backend, desktop or other projects.
Context is optional, not a mandatory framework or an application scaffold.

### Ask your agent to clone and set up IAC

Give your existing coding agent this prompt:

> Clone and set up IAC from <IAC_REPOSITORY_URL>.
> Read its README and follow agentmail/SETUP_PROMPT.md. Ask me where to put
> the workspace and what to name it before cloning. Then ask whether I'm
> creating new projects or bringing existing ones, whether I want project
> context, and whether I'm joining a team. Prepare only the projects I select
> and handle the setup and checks for me.

For a new project instead of an existing repository, add:

> I want to create a new project. Ask what I'm building and whether I want
> a context folder. If I do, interview me and write the six tailored context
> files inside my project folder, not in the IAC toolkit.

The agent asks for a parent directory and workspace name, then clones into
that exact destination. `team-workspace`, `my-hub`, and `my-projects` are
only examples, not mandatory names. It must not choose one silently.

### Already cloned IAC yourself?

Keep the directory name you chose. Open your coding agent there and say:

> Set up IAC in this folder. Read agentmail/SETUP_PROMPT.md, ask whether I'm
> creating a new project or bringing existing ones, and offer optional project
> context. Handle the setup and keep this workspace name.

You may clone projects manually before setup, or give their URLs to the
agent and let it clone them. Existing folders are inspected and reused
with your agreement—not overwritten, moved or recloned automatically.

### What the agent does next

1. **Confirms your workspace.** Preserves a manual clone's name; asks for
   name/location before an agent-managed clone. Never overwrites a destination.
2. **Asks what you want locally.** Collects selected project URLs, existing
   paths, or the name/location of a new project. It does not clone every
   project in a team roster. It offers optional tailored project context.
3. **Asks local-only, create-team or join-team.** Checks `iac-team.json` in a
   configured fork before asking for a mail URL. Team creation requires your
   approval; joining requires private-repository access and registration.
   Missing access is reported, never bypassed.
4. **Clones and inspects the selected projects.** Maps them to the team's
   project IDs, follows their development instructions, and requests only
   missing credentials or choices. Does not deploy, push or implement features.
5. **Configures your seats and mail.** Preserves the shared roster, writes
   machine-local paths to ignored `local.json`, and adapts agent instructions
   without publishing your local identity into project code.
6. **Verifies and starts what you authorize.** Tests mail locally, starts
   selected sessions and sync when permitted, and proves a cross-site reply
   for a team join. It reports any missing registration, login or remote reply.

A clone does not execute setup by itself. These are instructions for the
agent handling your **setup request**, not a Git hook or background installer.

### For agents reading this README

When the user requests IAC onboarding, follow
[agentmail/SETUP_PROMPT.md](agentmail/SETUP_PROMPT.md) end to end. Before an
agent-managed clone, ask for workspace name/location if not supplied.
After a manual clone, keep its existing name. Ask new-versus-existing project
intent, the relevant project details and team-joining intent; then perform the authorized work rather than
returning a checklist of commands for the human to run.
If the developer wants a new project, do not demand a repository URL. Offer
the optional [project-context interview](agentmail/PROJECT_CONTEXT.md) and
follow it only on opt-in. A “no” means no context files, not a blocked setup.
For team mode, follow [agentmail/TEAM_SETUP.md](agentmail/TEAM_SETUP.md):
discover the optional fork connection as data, preserve local mail, and
create or join the private channel only with the appropriate authorization.

Do not trigger onboarding during a code review, toolkit upgrade or clone-only
request. Do not launch agents when prohibited. Missing credentials, remote
seat approval or a remote reply are real dependencies—not permission to
invent configuration or claim completion.

### Optional context for organized development

The agent asks whether you want context. If you say **yes**, it asks what
you are building, who it is for, your platform/stack preferences, first-release
scope, data/security needs, interface expectations and verification needs—in
small rounds tailored to your answers. It summarizes the plan for confirmation
and writes these six files inside **your project's `context/` directory**:

| File | Purpose |
| --- | --- |
| `project-overview.md` | Product goals, users, scope, journeys and success criteria |
| `architecture-context.md` | Stack, boundaries, data flow, storage and invariants |
| `code-standards.md` | Language/framework conventions and quality checks |
| `ui-context.md` | UI/platform behavior or API/CLI interactions for nonvisual projects |
| `ai-workflow-rules.md` | Small-step implementation, uncertainty, approvals and verification |
| `progress-tracker.md` | Actual progress, evidence, open questions, decisions and next steps |

An Android app gets Android-relevant context; a Next.js project gets context
for its chosen web stack. No sample app's vendors, palette or completed
features are copied. New implementation starts as **not started**.

If you say **no**, the agent skips this interview and continues your requested
project setup without context files. Existing context is never overwritten
without agreement. Project folders can be inside the workspace or elsewhere;
the output is never a top-level `context/` folder in the IAC clone itself.

See [the context workflow](agentmail/PROJECT_CONTEXT.md). Creating context
does not build the app; the next step is an agreed, testable implementation
task. The agent also offers to connect context to your existing project
instructions, since arbitrary Markdown is not automatically read by every CLI.

Want to see a filled-in example? Browse the
[six-file web-project sample](agentmail/examples/web/README.md). It illustrates
one hypothetical web app, not IAC's default stack or completed application
work. The [generic skeletons](agentmail/templates/project-context/) remain
separate; your agent tailors fresh files to your actual project.

### Joining your existing team: Sam's example

Sam can give his agent the first prompt above and say, "I'm joining an existing
team." The agent reads `iac-team.json` from a configured fork, or asks for the
private mail-repository URL if absent, and asks which project URLs Sam wants.
If he selects only the API project, it clones only that project and configures
his local main/API seats plus his approved main identity in `.team-mail/`.
Web, tooling and other team projects
may remain visible in the roster without being cloned or launched locally.

The team provides access and either pre-registers Sam's site/seats or arranges
roster-owner approval. Sam's agent handles the local work; it does not grant
itself team membership or change product/technical decision ownership.

There are three separate repositories:

| Repository | What cloning it provides |
| --- | --- |
| Public IAC toolkit | Tools, templates and this setup procedure |
| Private team mail | Shared roster and correspondence; no project source by default |
| Each selected project | That project's source, history and development instructions |

A configured IAC fork also carries `iac-team.json`, the connection descriptor.
Its `.team-mail/` is a separate private clone, never tracked inside that fork.

The public IAC clone deliberately contains **neither project repositories
nor private team mail**. Mail sync does not clone projects or push their code.
Everyone with access to a shared mail repository can read its correspondence.
Never put credentials in it.

### Already working inside a project?

Tell the agent that project's path. It can configure an external local home
without moving it. If you want to move or link an existing project into a
workspace, `agentmail-adopt` can show a dry-run plan; relocation requires your
explicit agreement. It is not a prerequisite for URL-based onboarding.

If you rename a configured workspace later, update your ignored
`local.json.homes` and local instruction paths, then restart affected
sessions/watchers. Do not replace another developer's paths in the shared
roster or move an active project without checking its working state.

**Requirements:** Python 3.9+, Git, macOS or Linux, and an installed,
authenticated coding-agent CLI. The setup agent checks prerequisites and
helps with missing ones under your machine's permission rules. A human must
complete account sign-in or grant missing repository access.

---

## What you get

**Model tiers per project, and one command to start them.** The roster assigns
a model to each repo — the strongest for anything touching money, keys or
production; a faster one for app and tooling work — and `agentmail-launch`
opens one named terminal per seat with that model, the right working directory,
and the watcher-first boot prompt. Dry run by default, so you can see exactly
which project gets which model, and which sessions can act unattended, on one
screen. The overseer always prompts; the launcher refuses to do otherwise.

**A supervision tree.** One overseer — the only agent you talk to — and one
child per repository. Facts flow sideways between children; commitments flow
up through the overseer; anything irreversible flows to you.

**Durable message passing.** A maildir per seat: `new/` is unread, moving a
file to `cur/` is the acknowledgement, and that is the whole delivery
guarantee. Sessions are disposable — kill one mid-task and its mail is still
there when it comes back.

**An escalation ladder that is written down.** Layer 1 the agent does; Layer 2
(reversible, scoped) the overseer approves; Layer 3 — money, keys, production,
publishing, irreversible deletion — only you, and the overseer is forbidden
from self-approving.

**A dashboard that refuses to reassure you.** It reports what the filesystem
can prove and prints a labelled hole everywhere else. It will tell you which
seat has gone deaf, whose queue is growing faster than it drains, who owes
whom a reply, whether outstanding replies form a possible wait cycle, and
which humans are committing to your repos with no seat in the network at all.
Values decay as you watch: a page left open overnight shows hollow glyphs by
morning, not last night's confident lamps. See
[`agentmail/dashboard/README.md`](agentmail/dashboard/README.md).

---

## Documentation

| File | What it covers |
|---|---|
| [`agentmail/SETUP_PROMPT.md`](agentmail/SETUP_PROMPT.md) | agent-led onboarding: chosen name, selected project URLs, team join and verification |
| [`agentmail/TEAM_SETUP.md`](agentmail/TEAM_SETUP.md) | start solo, create private team mail, share its connection in a fork, onboard teammates |
| [`agentmail/diagram/README.md`](agentmail/diagram/README.md) | standalone Simple / Complex diagram switch, local use and static hosting |
| [`agentmail/PROJECT_CONTEXT.md`](agentmail/PROJECT_CONTEXT.md) | optional project interview and six tailored context files |
| [`agentmail/examples/web/README.md`](agentmail/examples/web/README.md) | filled-in six-file web example; illustrative choices, no application code |
| [`agentmail/README.md`](agentmail/README.md) | the mental model: actors, supervision, why files |
| [`agentmail/SPEC.md`](agentmail/SPEC.md) | the wire protocol — maildir layout, headers, delivery rules |
| [`agentmail/HANDOFFS.md`](agentmail/HANDOFFS.md) | research/Markdown handoffs and product versus technical authority |
| [`agentmail/UPGRADE.md`](agentmail/UPGRADE.md) | 1.1 rollout, compatibility and recovery |
| [`agentmail/ORCHESTRATION.md`](agentmail/ORCHESTRATION.md) | roles, escalation ladder, model tiers |
| [`agentmail/COUNCIL.md`](agentmail/COUNCIL.md) | advisory seats from other model families |
| [`agentmail/FEDERATION.md`](agentmail/FEDERATION.md) | more than one machine |
| [`agentmail/dashboard/README.md`](agentmail/dashboard/README.md) | what the dashboard promises, and what it cannot show |
| [`agentmail/DESIGN.md`](agentmail/DESIGN.md) | why it is files and not a broker |

Licensed under the [MIT License](LICENSE). Tests run on Linux and macOS,
Python 3.9 and 3.12 — see [`.github/workflows/tests.yml`](.github/workflows/tests.yml).

## Tools

| Command | Does |
|---|---|
| `agentmail/bin/agentmail-adopt` | move a project you're inside into an org root — dry run by default |
| `agentmail/bin/agentmail-scan` | find projects here and propose a roster — read-only |
| `agentmail/bin/agentmail-launch` | start every seat in a named terminal with its assigned model — dry run by default |
| `agentmail/bin/agentmail-run` | bind one interactive CLI to a seat and hold its local session lock |
| `agentmail/bin/agentmail-init` | create a seat's maildir |
| `agentmail/bin/mail-send` | send a message |
| `agentmail/bin/mail-read` | read a seat's mail and mark it acknowledged |
| `agentmail/bin/mail-check` | count what is waiting |
| `agentmail/bin/mail-watch` | wake a session when mail arrives |
| `agentmail/bin/mail-bridge` | run a non-Claude runtime as a seat |
| `agentmail/bin/mail-sync` | replicate the spool between machines |
| `agentmail/bin/network-snapshot` | one JSON document describing the live network |
| `agentmail/bin/network-dashboard` | render that as one self-contained HTML page |

---

## What this repo does and does not carry

The root `.gitignore` is a **whitelist**: everything is ignored, and only the
toolkit is re-admitted. That is deliberate — a blocklist leaks the first
project folder someone forgets to add.

Tracked: `agentmail/`, this README, the `.gitignore`, license and CI files.
A configured team fork may also track the optional `iac-team.json` connection.

Never tracked: your project folders (each is its own repo with its own
remote), `.agent-mail/` (the live spool — it holds the actual bodies of every
message your agents have exchanged), `.team-mail/` (a separate private Git
clone, not part of this fork), your root `CLAUDE.md` (your name, your
machine, your paths, your rules), `runbooks/` (generated dashboards render
your network's contents), and `overseer-tasks.md` (your task board).

A cloner does not need your mail. They need the shape, and
`agentmail/bin/agentmail-init` builds it in one command.

---

## Safety, honestly

Child agents can be run with `--dangerously-skip-permissions`, and the setup
asks you to choose. With it they act without prompting, and **the only thing
standing between an agent and your production systems is the escalation ladder
written in its `CLAUDE.md`** — a text file, enforced by the model's compliance
with it, not by the operating system. That is a real trust boundary and it is
softer than a sandbox.

If that is not a trade you want to make, answer "no" at setup: every action
then prompts in that project's terminal. The overseer always prompts.

**Reads outside a child's own project.** Each child's working directory is its
own project repo, but it must read the shared mail spool (`.agent-mail/`) and the
`agentmail/bin` helpers, which live in the org root *above* that repo. If your
coding-agent host enforces a "no reads outside the working directory" policy
(for example Claude Code's `permissions.blockReadsOutsideWorkingDirectories`), a
child stops to ask on every mail read — and with `--dangerously-skip-permissions`
it **stalls unattended**, because that block is a separate gate `--skip-permissions`
does not override, it fires even on shell paths built at runtime that are
actually inside the org, and a per-project settings file cannot relax a global
one. To run the fleet unattended, that block must be **off** in the host's global
settings. There is no single setting that both blocks the parent directory and
never prompts on in-org dynamic paths — an unattended fleet needs it off, and the
parent-directory boundary then rests on the seats' instructions, not the sandbox.
Launch note: start children in a per-project `tmux` session
(`agentmail-launch … --terminal tmux`); a headless tmux child is viewable by
attaching a terminal (`tmux attach -t <project>`). See
[`agentmail/OPERATIONAL_RULES.md`](agentmail/OPERATIONAL_RULES.md) rules 9–10.

Local mail and the dashboard work from files on your disk without a mail
server. Optional `mail-sync` does contact the configured Git remote and
publishes the shared channel's messages; setup cloning also uses the network.
Agent runtimes have their own provider/network behavior. The toolkit has no
telemetry. The root `.gitignore` excludes both mail folders from the IAC fork,
but the private team's own repository intentionally tracks shared mail.
Everyone with access to that repository can read it. Never share secrets or
private local conversations without explicit review and authorization.

## Status and provenance

This came out of running a real five-project network daily, and most of its
rules are scar tissue: the watcher-first boot rule exists because sessions
went silently deaf; absolute paths are mandatory because a relative one fails
without an error; the dashboard alarms on a *growing* queue rather than a deep
one because absolute depth said nothing useful. Where a design choice has a
reason, the file that implements it states the reason.

Expect rough edges in anything federated — the multi-machine path is specified
and only lightly exercised.
