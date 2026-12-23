"""Find and remove finished treehouse worktrees (stdlib only; no rm -rf, no --force)."""
import json
import os
from pathlib import Path
import subprocess

REMOVABLE, IN_USE, DIRTY, KEPT = "removable", "in use", "dirty", "kept"
BASES = ("development", "main", "master")
# The only ignored paths that may be lost on removal: they rebuild. Any other ignored path makes a tree dirty.
REBUILDABLE = {"node_modules", "build", ".dart_tool", ".gradle", "Pods", "dist", ".next",
               "__pycache__", "target", ".venv", "coverage", ".turbo", ".cache"}
# Only a closed seat with one of these roster roles may lose its tree. Parents, leads, overseer, council,
# humans, unknown roles and ids that are not in the roster are all kept.
WORKER_ROLES = {"worker", "child", "reviewer", "developer", "researcher", "integrator"}


def closed_workers(agents):
    return {s for s, v in agents.items() if v.get("status") == "closed" and v.get("role") in WORKER_ROLES}


def git(path, *args):
    r = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout.strip()


def pool_files(extra_roots=()):
    """treehouse-state.json files: <root>/<pool>/ under each pool root (in-repo .treehouse and ~/.treehouse)."""
    roots = [Path(r) for r in extra_roots] + [Path.home() / ".treehouse"]
    return sorted({f for r in roots if r.is_dir() for f in r.glob("*/treehouse-state.json")})


def entries(extra_roots=()):
    for state in pool_files(extra_roots):
        try:
            items = json.loads(state.read_text()).get("worktrees") or []
        except (OSError, ValueError):
            continue
        for item in items:
            if item.get("path"):
                yield dict(item, pool=str(state.parent))


def busy_paths():
    """Working directories of tmux panes and running processes (one lsof call)."""
    found = set()
    for cmd in (["tmux", "list-panes", "-a", "-F", "#{pane_current_path}"],
                ["lsof", "-a", "-d", "cwd", "-Fn"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        lines = [l[1:] for l in out.splitlines() if l.startswith("n")] if cmd[0] == "lsof" else out.splitlines()
        found.update(l for l in lines if l.startswith("/"))
    return found


def inside(path, cwds):
    p = os.path.realpath(path)
    return any(os.path.realpath(c) == p or os.path.realpath(c).startswith(p + os.sep) for c in cwds)


def on_remote_or_merged(path, merged):
    code, out = git(path, "branch", "-r", "--contains", "HEAD")
    if code == 0 and out:
        return True
    return merged and any(git(path, "merge-base", "--is-ancestor", "HEAD", ref)[0] == 0
                          for b in BASES for ref in (b, "origin/" + b))


def real_pool(entry):
    """Resolved pool root, or None when it is $HOME, / or missing (never sweep those)."""
    pool = os.path.realpath(entry.get("pool", ""))
    if not entry.get("pool") or pool in (os.sep, os.path.realpath(Path.home())) or not os.path.isdir(pool):
        return None
    return pool


def losable(status_z):
    """Changed paths from `git status --porcelain -z --ignored`: everything except rebuildable ignored paths."""
    parts, out, i = status_z.split("\0"), [], 0
    while i < len(parts):
        item = parts[i]
        i += 1
        if len(item) < 4:
            continue
        if item[0] in "RC":
            i += 1  # the rename source follows as its own field
        path = item[3:]
        if item.startswith("!!") and REBUILDABLE & set(path.strip("/").split("/")):
            continue
        out.append(path)
    return out


def classify(entry, busy=(), closed=(), merged=False):
    """Return (status, note). Only a clean, pushed or merged, idle tree of a closed worker seat is removable."""
    path = entry["path"]
    pool = real_pool(entry)
    if pool is None:
        return KEPT, "pool root missing, or is $HOME or /"
    if os.path.islink(path) or not Path(path).is_dir():
        return KEPT, "symlink or missing path"
    if not os.path.realpath(path).startswith(pool + os.sep):
        return KEPT, "tree is outside its pool"
    if inside(path, busy):
        return IN_USE, "a tmux pane or process is inside it"
    if not entry.get("lease_holder"):
        return KEPT, "no lease"
    if entry["lease_holder"] not in closed:
        return KEPT, "holder " + entry["lease_holder"] + " is not a closed worker seat"
    if git(path, "rev-parse", "--git-dir")[0] != 0:
        return DIRTY, "not a git worktree"
    code, out = git(path, "status", "--porcelain=v1", "-z", "--ignored", "--untracked-files=all")
    if code != 0:
        return DIRTY, "git status failed"
    changed = losable(out)
    if changed:
        return DIRTY, "uncommitted or unrebuildable files: " + ", ".join(changed[:3])
    if not on_remote_or_merged(path, merged):
        return DIRTY, "unpushed commits"
    return REMOVABLE, ""


def remove(entry, busy=(), closed=(), merged=False):
    """Re-check, git worktree remove (no --force), then treehouse return only if that worked. Returns an error or ''."""
    status, note = classify(entry, busy, closed, merged)
    if status != REMOVABLE:
        return "changed before removal: " + (note or status)
    path = entry["path"]
    code, common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if code != 0:
        return "not a git worktree"
    r = subprocess.run(["git", "--git-dir", common, "worktree", "remove", path],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return "git worktree remove failed, lease kept: " + (r.stderr or r.stdout).strip()[:200]
    if entry.get("leased"):
        args = ["treehouse", "return", path, "--if-lease-holder", entry["lease_holder"]]
        r = subprocess.run(args, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            return "removed, but treehouse return failed: " + (r.stderr or r.stdout).strip()[:200]
    return ""


def sweep(extra_roots=(), apply=False, busy=None, closed=(), holders=None, merged=False):
    """List every worktree with a status; with apply, remove the removable ones.

    closed = ids of closed worker seats (only their trees can go). holders limits the sweep to those
    lease holders (seat close). Returns [(entry, status, note)]."""
    busy = busy_paths() if busy is None else busy
    rows = []
    for e in entries(extra_roots):
        if holders is not None and e.get("lease_holder") not in holders:
            continue
        status, note = classify(e, busy, closed, merged)
        if status == REMOVABLE and apply:
            note = remove(e, busy, closed, merged)
            status, note = (DIRTY, note) if note else ("removed", "")
        rows.append((e, status, note))
    return rows


def cli_main():
    import argparse
    p = argparse.ArgumentParser(prog="tree-sweep", description=(
        "List treehouse worktrees as removable, in use or dirty. Dry run unless --apply."))
    p.add_argument("--apply", action="store_true", help="remove the removable ones (git worktree remove, then treehouse return)")
    p.add_argument("--repo", action="append", default=[], type=Path, help="repo with an in-repo .treehouse pool (default: cwd)")
    p.add_argument("-d", "--mail-root", default=os.environ.get("AGENTMAIL_DIR", ".agent-mail"))
    a = p.parse_args()
    roots = [r / ".treehouse" for r in (a.repo or [Path.cwd()])]
    try:
        from iac import roster
        closed = closed_workers(roster(a.mail_root).get("agents", {}))
    except Exception:
        closed = set()  # no roster, nothing is removable
    rows = sweep(roots, a.apply, closed=closed)
    for e, status, note in rows:
        print(f"{status:9} {e['path']}  holder={e.get('lease_holder', '-')}" + (f"  ({note})" if note else ""))
    print(f"{len(rows)} worktrees; " + ", ".join(
        f"{n} {s}" for s in (REMOVABLE, "removed", IN_USE, DIRTY, KEPT) if (n := sum(r[1] == s for r in rows))))
    return 0
