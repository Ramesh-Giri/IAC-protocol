#!/bin/zsh
# Launch explicitly named roster seats into the shared tiled tmux grid.
# Depends on tmux, Python and agentmail-launch; preserves existing seat processes.
# Site-specific settings live in ignored .iac-local.env and local/.
set -eu
IAC_ROOT="${IAC_ROOT:-${0:A:h:h:h}}"
[[ ! -f "$IAC_ROOT/.iac-local.env" ]] || source "$IAC_ROOT/.iac-local.env"
if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
  print 'Usage: fleet-start.command [--refresh-usage] <seat> [seat ...]'
  print 'Settings: IAC_ROOT, AGENTMAIL_DIR, IAC_GRID_SESSION (default fleet), IAC_GRID_WINDOW (default seats).'
  print 'Launches with normal runtime permissions; preserves existing sessions and panes.'
  exit 0
fi
LAUNCH_ARGS=()
if [[ "${1:-}" == --refresh-usage ]]; then
  LAUNCH_ARGS+=(--refresh-usage)
  shift
fi
if (( $# == 0 )); then
  print -u2 'Pass the approved roster seat IDs explicitly; see fleet-start.command --help.'
  exit 2
fi
MAIL_ROOT="${AGENTMAIL_DIR:-$IAC_ROOT/.agent-mail}"
export IAC_GRID_SESSION="${IAC_GRID_SESSION:-fleet}"
# Resolve the complete launch plan before creating any session or pane.
python3 - "$MAIL_ROOT" "$@" <<'PYPLAN' >/dev/null
import json, re, sys
from pathlib import Path
root, *seats = sys.argv[1:]
valid = lambda value: isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", value)
try:
    roster = json.loads((Path(root) / "roster.json").read_text())["agents"]
    if len(set(seats)) != len(seats):
        raise ValueError("duplicate seat")
    for seat in seats:
        if not valid(seat) or seat not in roster:
            raise ValueError("unknown or invalid requested seat")
        project = roster[seat].get("project")
        if not valid(project):
            raise ValueError("invalid roster project")
        print(seat)
except (OSError, KeyError, ValueError) as exc:
    sys.exit(f"fleet-start: {exc}")
PYPLAN
for SEAT in "$@"; do LAUNCH_ARGS+=(--seat "$SEAT"); done
# Launcher preflight verifies local ownership, homes, runtime safeguards and grid placement.
exec "$IAC_ROOT/agentmail/bin/agentmail-launch" -d "$MAIL_ROOT" "${LAUNCH_ARGS[@]}" --terminal tmux --apply
