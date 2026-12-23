"""Report disk residue that piles up unseen: treehouse pools, attachments, test logs, Trash (stdlib only).

--apply only runs tree-sweep --apply (closed seats) and moves old testlane logs to ~/.Trash/agentmail-logs/.
Nothing is ever deleted: no rm, only mv to the Trash and git worktree remove through treesweep.
"""
import datetime
import os
from pathlib import Path
import shutil
import subprocess
import time

import treesweep

GB = 1024 ** 3
# All thresholds in one place (bytes, days).
POOLS_TOTAL, TREE_SINGLE, TREE_AGE_DAYS = 30 * GB, 15 * GB, 3
ATTACHMENTS, TRASH, BIG_ITEM, LOG_AGE_DAYS = 10 * GB, 50 * GB, 1 * GB, 14
BUILD_NAMES = ("webchk*", "build", "*.apk", "*.aab", "node_modules")
STAMP = ".residue-check-mail-stamp"


def du(path):
    """Bytes under path via du -sk (cheap; 0 when missing)."""
    try:
        out = subprocess.run(["du", "-sk", str(path)], capture_output=True, text=True, timeout=300).stdout
        return int(out.split()[0]) * 1024
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return 0


def human(n):
    return f"{n / GB:.1f} GB" if n >= GB else f"{n / 1024 ** 2:.0f} MB"


def pool_roots(repo_root, home):
    """In-repo .treehouse of the repo root and its direct children, plus the old ~/.treehouse."""
    root = Path(repo_root)
    found = [p / ".treehouse" for p in [root, *sorted(root.glob("*"))] if (p / ".treehouse").is_dir()]
    return found + ([Path(home) / ".treehouse"] if (Path(home) / ".treehouse").is_dir() else [])


def pools(repo_root, home):
    """[(pool_root, bytes)] plus the per-tree list [(path, bytes, age_days)]."""
    rows, trees, now = [], [], time.time()
    for r in pool_roots(repo_root, home):
        rows.append((str(r), du(r)))
    for e in treesweep.entries(pool_roots(repo_root, home)):
        p = e["path"]
        if os.path.isdir(p) and not os.path.islink(p):
            trees.append((p, du(p), (now - os.stat(p).st_mtime) / 86400))
    return rows, trees


def attachments(mail_root):
    """(total, [(name, bytes, flagged_build)]) for the biggest subfolders, biggest first."""
    base = Path(mail_root) / "attachments"
    if not base.is_dir():
        return 0, []
    items = []
    for sub in sorted(base.iterdir()):
        size = du(sub)
        names = [sub.name] + ([c.name for c in sub.iterdir()] if sub.is_dir() and not sub.is_symlink() else [])
        build = any(Path(n).match(g) for n in names for g in BUILD_NAMES)
        items.append((sub.name, size, build))
    return sum(i[1] for i in items), sorted(items, key=lambda i: -i[1])


def old_logs(mail_root, now=None):
    now = now or time.time()
    cutoff = now - LOG_AGE_DAYS * 86400
    return [p for p in sorted(Path(mail_root).glob("testlane-*/logs/*"))
            if p.is_file() and not p.is_symlink() and p.stat().st_mtime < cutoff]


def move_logs(files, home):
    """mv to ~/.Trash/agentmail-logs/<lane>-<name>; never overwrites; returns the count moved."""
    dest = Path(home) / ".Trash" / "agentmail-logs"
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in files:
        target = dest / f"{f.parent.parent.name}-{f.name}"
        if target.exists():
            target = dest / f"{target.name}.{int(time.time())}"
        shutil.move(str(f), str(target))
        n += 1
    return n


def collect(mail_root, repo_root, home, closed):
    pool_rows, trees = pools(repo_root, home)
    att_total, att_items = attachments(mail_root)
    swept = treesweep.sweep(pool_roots(repo_root, home), False, closed=closed)
    removable = [e["path"] for e, s, _ in swept if s == treesweep.REMOVABLE]
    return dict(pools=pool_rows, trees=trees, removable=removable, att_total=att_total, att_items=att_items,
                logs=old_logs(mail_root), trash=du(Path(home) / ".Trash"))


def breaches(d):
    out = []
    total = sum(b for _, b in d["pools"])
    if total > POOLS_TOTAL:
        out.append(f"treehouse pools hold {human(total)} (limit {human(POOLS_TOTAL)})")
    out += [f"tree {p} is {human(b)} and {a:.0f} days old" for p, b, a in d["trees"]
            if b > TREE_SINGLE and a > TREE_AGE_DAYS]
    if d["att_total"] > ATTACHMENTS:
        out.append(f"attachments hold {human(d['att_total'])} (limit {human(ATTACHMENTS)})")
    if d["trash"] > TRASH:
        out.append(f"Trash holds {human(d['trash'])}, empty it (residue-check never does)")
    return out


def report(d):
    lines = ["Treehouse pools:"] + [f"  {human(b):>9}  {p}" for p, b in d["pools"]]
    lines.append(f"Trees of closed seats (tree-sweep --apply removes): {len(d['removable'])}")
    lines += [f"  {p}" for p in d["removable"]]
    lines.append(f"Attachments: {human(d['att_total'])}")
    for name, b, build in d["att_items"][:8]:
        flags = (" BUILD-OUTPUT" if build else "") + (" OVER-1GB" if b > BIG_ITEM else "")
        lines.append(f"  {human(b):>9}  {name}{flags}")
    lines.append(f"Testlane logs older than {LOG_AGE_DAYS} days: {len(d['logs'])}")
    lines.append(f"Trash: {human(d['trash'])}" + (", empty it" if d["trash"] > TRASH else ""))
    return "\n".join(lines)


def mail_once_a_day(mail_root, seat, found, send, now=None):
    """Send one info mail per day when something crossed a threshold. Returns True if sent."""
    now = now or time.time()
    stamp = Path(mail_root) / STAMP
    if not found:
        return False
    try:
        if now - float(stamp.read_text()) < 86400:
            return False
    except (OSError, ValueError):
        pass
    send(seat, "residue-check: disk residue over a limit", "\n".join(found))
    stamp.write_text(str(now))
    return True


def default_send(mail_root):
    def send(to, subject, body):
        import iac
        iac.deliver(mail_root, os.environ.get("AGENTMAIL_SEAT") or "residue-check", to, subject, body, kind="info")
    return send


def cli_main():
    import argparse
    p = argparse.ArgumentParser(prog="residue-check", description="Report disk residue; --apply sweeps closed-seat trees and old test logs.")
    p.add_argument("--apply", action="store_true", help="tree-sweep --apply, and move testlane logs older than 14 days to ~/.Trash/agentmail-logs/")
    p.add_argument("--mail", metavar="SEAT", help="info mail to this seat when a threshold is crossed (once a day)")
    p.add_argument("--repo-root", default=None, help="folder whose repos hold in-repo .treehouse pools (default: parent of the mail root)")
    p.add_argument("-d", "--mail-root", default=os.environ.get("AGENTMAIL_DIR", ".agent-mail"))
    a = p.parse_args()
    root = Path(a.mail_root).resolve()
    repo_root, home = a.repo_root or root.parent, Path.home()
    try:
        import iac
        closed = treesweep.closed_workers(iac.roster(root).get("agents", {}))
    except Exception:
        closed = set()
    if a.apply:
        for e, status, note in treesweep.sweep(pool_roots(repo_root, home), True, closed=closed):
            if status == "removed" or note:
                print(f"{status:9} {e['path']}" + (f"  ({note})" if note else ""))
        print(f"moved {move_logs(old_logs(root), home)} old testlane logs to ~/.Trash/agentmail-logs/")
    data = collect(root, repo_root, home, closed)
    print(report(data))
    found = breaches(data)
    print("\n".join(["OVER LIMIT:"] + found) if found else "All under limits.")
    if a.mail and mail_once_a_day(root, a.mail, found, default_send(root)):
        print(f"mailed {a.mail}")
    return 0
