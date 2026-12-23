# Task brief template (rule 52)

Every `task` mail from a parent to a worker carries these headings, in this order, each filled in or marked `none`.
A brief missing any heading is returned unread.
Keep the whole brief under one screen; link to files for detail instead of pasting them.

For a tracked task, follow only `task`, `stop`, `resume` and `reassign` from
the current roster owner shown by `mail-read`. Forward any instruction from
another seat to the owner with subject “routed to owner,” the task ID and
`--in-reply-to` if `mail-read` has yet to route it. Continue under the last
authorized direction.

```
OUTCOME
  One sentence: what exists when this task is done that does not exist now.

OWNS
  The files, directories or artefacts this seat may change. Nothing else.

RECEIVES
  Exact inputs: paths, SHAs, mail ids, prior reports. No "see above".

OUTPUTS
  Exact deliverables and where they land (worktree branch, attachments folder, one DONE mail).
  Codex seats: the sandbox refuses every write under .git, even with the git directory added. Do not git add or commit; freeze the tree, say so in DONE, and the parent commits it unchanged. A BLOCKER for this is wasted mail.

TRIGGERS
  What starts this seat (this mail) and what ends it (the DONE mail and process exit).
  The original dispatch sets the task owner. Use seat-task to stop, resume or transfer control.

TOOLS
  Runtimes, test lanes, scripts it may run. Builds and lanes it may NOT run.

HUMAN CHECKPOINT
  The one point where the operator or the overseer must look before the work goes further, or `none`.

BUILD OUTPUTS
  Web builds and APKs go into the seat's own worktree, never .agent-mail/attachments; remove them after use (rule 76).

NOT THIS ROUND
  Adjacent work the seat will see and must leave alone. Name it so it is not re-discovered.

DONE MEANS
  The evidence the DONE mail must contain: test names and counts, SHAs, the five manual cases if user-visible.
  For any screen: the loading, empty and error states are delivered and tested with the happy path (rule 53); page chrome kept, human sentence, Retry, partial data over a dead page.
  FAILURE-MODE TABLE (required for any code that touches network, storage or auth): one row each for 'one dependency down on a fast network', 'slow link (3 s round trip, VPN)', 'backend unavailable on cold start', 'unauthenticated or hostile caller'; each row names the test that proves it. A fake-only test that never models latency or a dead peer does not count.
  Every platform the product ships on is covered (for example: Android app and web); DONE names which changes are shared, native-only or web-only, and any platform gap is a numbered item, never silent.

MAIL BUDGET
  ACK once, BLOCKER if stuck, DONE once. Five mails maximum (rule 47).

SPEND
  Pre-approved rerun budget and hard cap in explicit units (attempts, time or cost).
  Anything over the cap is a fresh ask to the operator before it runs (rule 52).
```

Why: the 31 Oct to 2 Nov 2026 run had briefs that said what to build and never what to leave alone, which is how side tracks opened while the priority track was red.
Five manual cases is the definition of done for anything user-visible: cases the operator can run on the phone or in a browser in twenty minutes, written into the DONE mail, not into a 45-row workbook nobody runs.
