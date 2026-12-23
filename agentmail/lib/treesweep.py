"""Find and remove finished treehouse worktrees (stdlib only; no rm -rf, no --force)."""
import json
import os
from pathlib import Path
import re
import subprocess

REMOVABLE, IN_USE, DIRTY = "removable", "in use", "dirty"
BASES = ("development", "main", "master")
# Ignored files that are lost on removal and cannot be re-created from git.
SECRETS = re.compile(r"(^|/)(\.env[^/]*|serviceAccount[^/]*\.json|google-services\.json|"
                     r"key\.properties|[^/]*\.(pem|p12|jks|keystore))$")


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


def classify(entry, busy=(), active=(), merged=False):
    """Return (status, note). Only a clean, pushed or merged, idle tree is removable."""
    path = entry["path"]
    if not Path(path).is_dir():
        return DIRTY, "path missing"
    if inside(path, busy):
        return IN_USE, "a tmux pane or process is inside it"
    if entry.get("lease_holder") in active:
        return IN_USE, "leased by open seat " + entry["lease_holder"]
    if git(path, "rev-parse", "--git-dir")[0] != 0:
        return DIRTY, "not a git worktree"
    code, out = git(path, "status", "--porcelain", "--ignored")
    if code != 0:
        return DIRTY, "git status failed"
    changed = [l[3:] for l in out.splitlines() if not l.startswith("!!") or SECRETS.search(l[3:])]
    if changed:
        return DIRTY, "uncommitted or secret files: " + ", ".join(changed[:3])
    if not on_remote_or_merged(path, merged):
        return DIRTY, "unpushed commits"
    return REMOVABLE, ""


def remove(entry):
    """treehouse return, then git worktree remove (no --force), then prune. Returns an error text or ''."""
    path = entry["path"]
    code, common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if code != 0:
        return "not a git worktree"
    if entry.get("leased"):
        args = ["treehouse", "return", path]
        if entry.get("lease_holder"):
            args += ["--if-lease-holder", entry["lease_holder"]]
        r = subprocess.run(args, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            return "treehouse return failed: " + (r.stderr or r.stdout).strip()[:200]
    for args in (["worktree", "remove", path], ["worktree", "prune"]):
        r = subprocess.run(["git", "--git-dir", common, *args], capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            return "git " + " ".join(args[:2]) + " failed: " + (r.stderr or r.stdout).strip()[:200]
    return ""


def sweep(extra_roots=(), apply=False, busy=None, active=(), holders=None, merged=False):
    """List every worktree with a status; with apply, remove the removable ones.

    holders limits the sweep to leases held by those ids (seat close). Returns [(entry, status, note)]."""
    busy = busy_paths() if busy is None else busy
    rows = []
    for e in entries(extra_roots):
        if holders is not None and e.get("lease_holder") not in holders:
            continue
        status, note = classify(e, busy, active, merged)
        if status == REMOVABLE and apply:
            note = remove(e)
            status, note = (DIRTY, note) if note else ("removed", "")
        rows.append((e, status, note))
    return rows


def cli_main():
    import argparse
    p = argparse.ArgumentParser(prog="tree-sweep", description=(
        "List treehouse worktrees as removable, in use or dirty. Dry run unless --apply."))
    p.add_argument("--apply", action="store_true", help="remove the removable ones (treehouse return + git worktree remove)")
    p.add_argument("--repo", action="append", default=[], type=Path, help="repo with an in-repo .treehouse pool (default: cwd)")
    p.add_argument("-d", "--mail-root", default=os.environ.get("AGENTMAIL_DIR", ".agent-mail"))
    a = p.parse_args()
    roots = [r / ".treehouse" for r in (a.repo or [Path.cwd()])]
    try:
        from iac import roster
        active = {s for s, v in roster(a.mail_root).get("agents", {}).items()
                  if v.get("role") != "parent" and v.get("status") != "closed"}
    except Exception:
        active = set()
    rows = sweep(roots, a.apply, active=active)
    for e, status, note in rows:
        print(f"{status:9} {e['path']}  holder={e.get('lease_holder', '-')}" + (f"  ({note})" if note else ""))
    print(f"{len(rows)} worktrees; " + ", ".join(
        f"{n} {s}" for s in (REMOVABLE, "removed", IN_USE, DIRTY) if (n := sum(r[1] == s for r in rows))))
    return 0
