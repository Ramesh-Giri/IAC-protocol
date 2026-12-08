# Change report: iacplug-1208

Repo `.`, branch `main`, range `88023a7..1383ae4`.
1 commits, 0 merges, 4 files, +274 / -0 lines.

Part 1 is written by the authoring agent. Part 2 is generated from git by `agentmail/bin/change-report` and is the ground truth: if they disagree, Part 2 wins and the disagreement is a review finding.

# Part 1: Narrative (authoring agent)

## What and why
Users wanted a few third-party web UI design add-ons available through IAC without copying their code into the toolkit. `agentmail-bootstrap --plugins list|plan|install NAME...` now installs them from their official upstream at a pinned commit: hallmark, unslop and hairline as agent skills, and the 21st.dev Magic hosted MCP server as a bare HTTP registration.

## Flow (step by step)
1. `agentmail-bootstrap --plugins list` shows the manifest from `agentmail/lib/optional_plugins.json`.
2. `--plugins plan NAME...` prints, per plugin, its licence, notes, the pinned fetch or MCP command and the undo commands, and writes nothing.
3. `--plugins install NAME...` shallow-fetches each skill repository at its pinned commit into a cache, verifies HEAD equals the pin, and copies the skill directories into the agent skills directories, skipping any name that already exists and keeping licence and credit files.
4. MCP registration (`claude mcp add --transport http --scope user ...`) runs only with `--yes`, never with a key; sign-in happens through the client's OAuth flow.

## How it is implemented
The manifest is data (name, repo, pinned commit, skill paths, licence, kind, account need, notes). `tool_bootstrap.py` gained the plugin catalogue loader, planner and installer; git runs with hooks disabled and argument lists (no shell). Per the security review, the 21st plugin bundle and CLI and hallmark's install-hook are excluded, and unpinned `npx` installs are not used. Vendoring the code was rejected for licence and generic-toolkit reasons.

## How it was verified
`agentmail/tests/test_optional_plugins.py` (6 tests): manifest schema, plan mode makes no writes, skip-on-existing, pin mismatch refused, MCP command never includes a key, and a real isolated fixture fetch. Full AgentMail suite: 253 passed. Public-scan clean, `git diff --check` clean. Not run: a live install from GitHub in this change (the same skills were installed manually from the reviewed commits).

## Deploy / release impact
None. Opt-in only; nothing is installed unless a user runs `--plugins install`.

# Part 2: Facts (generated from git)

## Sensitive areas touched

- None.

## Commits

- `1383ae4` 2026-12-08 20:20 IAC: Add optional pinned web UI plugins to bootstrap

## Source files (2)

### `agentmail/lib/optional_plugins.json` (added, +6/-0)

### `agentmail/lib/tool_bootstrap.py` (modified, +136/-0)
- Added: `git()`, `install_plugins()`, `load_plugins()`, `plugin_plan()`, `plugin_rows()`
- Changed: `report()`

## Test files (1)

### `agentmail/tests/test_optional_plugins.py` (added, +102/-0)
- Added: `class OptionalPlugins`, `fake_run()`, `setUp()`, `test_catalog_schema_and_invalid_entries()`, `test_existing_in_either_namespace_skips_fetch()`, `test_install_verified_local_fixture_preserves_license_and_credit()`, `test_mcp_requires_yes_and_never_includes_key()`, `test_mismatch_refused_before_copy()`, `test_plan_is_inert()`

## Docs and context files (1)

### `agentmail/README.md` (modified, +30/-0)
- Changed: `protocol concept`
