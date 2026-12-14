"""IAC 1.1 primitives. Standard library only; trusted collaborators, not a sandbox."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid

REQUEST_TYPES = {"task", "question", "proposal", "escalation", "handoff", "review"}
TASK_INSTRUCTIONS = {"task", "stop", "resume", "reassign", "hold"}
LOCAL_IGNORES = ["*/tmp/*", "/.locks/", "/local.json", "*/bridge.log"]


def valid_id(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", value):
        raise ValueError(f"invalid seat id: {value!r}")
    return value


def line(value):
    if not isinstance(value, str) or any(ord(c) < 32 for c in value):
        raise ValueError("header values must be single-line text")
    return value


def roster(root):
    return json.loads((Path(root) / "roster.json").read_text())


def single_task_id(entry):
    value = entry.get("task_id")
    if isinstance(value, list):
        value = value[0] if len(value) == 1 else None
    return value if isinstance(value, str) and value.strip() else None


def task_worker(data, task_id, *, include_closed=False):
    workers = [(seat, entry) for seat, entry in data.get("agents", {}).items()
               if single_task_id(entry) == task_id]
    active = [(seat, entry) for seat, entry in workers if entry.get("status") != "closed"]
    if active or not include_closed:
        workers = active
    if len(workers) > 1:
        raise ValueError(f"task {task_id!r} has multiple matching seats")
    return workers[0] if workers else (None, {})


def task_dispatch(root, seat, task_id):
    """Find the original dispatch in unread or acknowledged mail."""
    if not task_id:
        return {}
    candidates = []
    for box in ("new", "cur"):
        for path in (Path(root) / valid_id(seat) / box).glob("*.md"):
            if path.is_symlink():
                continue
            try:
                h = headers(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if h.get("type") == "task" and h.get("task_id") == task_id and h.get("to") == seat:
                candidates.append(h)
    return min(candidates, key=lambda h: (h.get("sent", "").removesuffix("Z"), h.get("id", "")), default={})


def task_owner(root, data, seat, entry, task_id):
    owner = entry.get("owner") or task_dispatch(root, seat, task_id).get("from")
    return owner if owner in data.get("agents", {}) else None


def save_roster(root, data):
    atomic_write(Path(root) / "roster.json", json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def record_task_owner(root, seat):
    with lock(root, "transport", wait=10), lock(root, "roster", wait=10):
        data = roster(root)
        entry = data.get("agents", {}).get(seat, {})
        task_id = single_task_id(entry)
        if task_id and "owner" not in entry:
            owner = task_owner(root, data, seat, entry, task_id)
            if owner:
                entry["owner"] = owner
                save_roster(root, data)


def inbox(root, seat):
    valid_id(seat)
    root = Path(root).resolve()
    if seat not in roster(root).get("agents", {}):
        raise ValueError(f"seat {seat!r} is not registered in {root}/roster.json")
    path = root / seat
    for p in (path, path / "new", path / "cur", path / "tmp"):
        if p.is_symlink() or not p.resolve().is_relative_to(root):
            raise ValueError(f"mailbox path escapes the spool: {p}")
    if not (path / "new").is_dir() or not (path / "cur").is_dir():
        raise ValueError(f"missing maildir for {seat}")
    return path


def mail_files(box, suffix=".md"):
    """List messages. Path.glob hides access errors, so an unreadable box would look empty."""
    return sorted(p for p in box.iterdir() if p.name.endswith(suffix))


@contextmanager
def lock(root, name, wait=0):
    """Kernel-released locks: no stale PID lock to delete after a crash."""
    directory = Path(root) / ".locks"
    if directory.is_symlink():
        raise ValueError(".locks must not be a symlink")
    directory.mkdir(exist_ok=True)
    fd = os.open(directory / (name + ".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        deadline = time.monotonic() + wait
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise RuntimeError(f"busy: {name}; another IAC process owns it") from None
                time.sleep(0.02)
        yield fd
    finally:
        os.close(fd)


def atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def headers(text):
    """Flat YAML frontmatter; JSON-quoted new strings and legacy plain strings.

    Never evaluates YAML tags. Duplicate fields fail closed.
    """
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("message has no frontmatter")
    result = {}
    for row in lines[1:]:
        if row == "---":
            return result
        if not row.strip() or row.lstrip().startswith("#"):
            continue
        key, sep, value = row.partition(":")
        if not sep or key in result:
            raise ValueError(f"invalid or duplicate header: {key}")
        value = value.strip()
        if value.startswith('"'):
            value = json.loads(value)
        result[key] = value
    raise ValueError("unterminated frontmatter")


def expects_reply(h):
    if h.get("expects_reply") is not None:
        return str(h["expects_reply"]).lower() == "true"
    return h.get("ack") in ("requested", "yes") or h.get("type") in REQUEST_TYPES


def message_key(path, h):
    return h.get("id") or path.name


def deliver(root, frm, to, subject, body, *, kind="info", metadata=None, message_id=None):
    bound = os.environ.get("AGENTMAIL_SEAT")
    if bound and bound != frm:
        raise ValueError(f"session is bound to {bound}, not {frm}")
    with lock(root, "transport", wait=10):
        if kind == "task" and (task_id := (metadata or {}).get("task_id")):
            data = roster(root)
            entry = data.get("agents", {}).get(to, {})
            assignment = entry if single_task_id(entry) == task_id else {}
            owner = task_owner(root, data, to, assignment, task_id)
            metadata = {**metadata, "owner": owner or frm}
        return deliver_locked(root, frm, to, subject, body, kind=kind, metadata=metadata, message_id=message_id)


def deliver_locked(root, frm, to, subject, body, *, kind="info", metadata=None, message_id=None):
    """Write mail under the transport lock after the caller authorizes its sender."""
    root = Path(root).resolve()
    inbox(root, frm)
    target = inbox(root, to)
    line(subject)
    line(kind)
    mid = str(uuid.UUID(message_id)) if message_id else str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    precision = "microseconds" if kind == "task" else "seconds"
    h = {"id": mid, "from": frm, "to": to, "subject": subject, "type": kind,
         "sent": now.isoformat(timespec=precision).replace("+00:00", "Z")}
    if set(metadata or {}) & set(h):
        raise ValueError("metadata cannot replace core message headers")
    for key in metadata or {}:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", key):
            raise ValueError("invalid metadata key")
    h.update(metadata or {})
    text = "---\n" + "".join(f"{k}: {json.dumps(line(v), ensure_ascii=False)}\n" for k, v in h.items()) + "---\n\n" + body.rstrip() + "\n"
    slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-")[:40]
    name = f"{now.strftime('%Y-%m-%dT%H-%M-%SZ')}-{frm}-{slug}--{mid}.md"
    for box in ("new", "cur"):
        matches = mail_files(target / box, f"--{mid}.md")
        if matches:
            if matches[0].is_symlink():
                raise ValueError("message must not be a symlink")
            old = matches[0].read_text()
            prior = headers(old)
            if any(prior.get(k) != v for k, v in h.items() if k != "sent") or old.split("\n---\n", 1)[1] != text.split("\n---\n", 1)[1]:
                raise ValueError(f"message id {mid} already has different contents")
            return matches[0]
    (target / "tmp").mkdir(exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target / "tmp")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, target / "new" / name)  # atomic, refuses overwrite
        directory_fd = os.open(target / "new", os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        os.unlink(tmp)
    return target / "new" / name


def acknowledge(root, path):
    with lock(root, "transport", wait=10):
        target = path.parent.parent / "cur" / path.name
        if path.is_symlink() or target.is_symlink():
            raise ValueError("message must not be a symlink")
        if target.exists():
            if target.read_bytes() != path.read_bytes():
                raise ValueError(f"refusing to overwrite read message: {target.name}")
        else:
            os.link(path, target)
        path.unlink()


def local_config(root):
    path = Path(root) / "local.json"
    return json.loads(path.read_text()) if path.exists() else {}


def local_site(root, data, explicit=None):
    sites = data.get("sites", {})
    chosen = explicit or os.environ.get("AGENTMAIL_SITE") or local_config(root).get("site")
    if chosen:
        if chosen not in sites:
            raise ValueError(f"unknown local site {chosen!r}")
        return chosen
    if len(sites) == 1:
        return next(iter(sites))
    host = socket.gethostname().lower().removesuffix(".local")
    matches = [s for s, cfg in sites.items() if cfg.get("machine", "").lower().removesuffix(".local") == host]
    return matches[0] if len(matches) == 1 else None


def run_bounded(command, *, timeout, input=None, **kwargs):
    """Terminate the entire command group on timeout or runner interruption."""
    proc = subprocess.Popen(command, start_new_session=True, **kwargs)
    try:
        out, err = proc.communicate(input=input, timeout=timeout)
        return subprocess.CompletedProcess(command, proc.returncode, out, err)
    except BaseException:
        # macOS raises PermissionError, not ProcessLookupError, when only unreaped processes remain.
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=2)
        except (ProcessLookupError, PermissionError, subprocess.TimeoutExpired):
            pass
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.wait()
        raise
    finally:
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            if pipe is not None:
                try:
                    pipe.close()
                except OSError:
                    pass


def require_home_site(root, seat, explicit=None):
    data = roster(root)
    if not data.get("sites"):
        return  # legacy local-only spool
    site = local_site(root, data, explicit)
    owner = data["agents"][seat].get("site")
    if not site or (len(data["sites"]) > 1 and not owner):
        raise ValueError("local site or seat site is ambiguous; configure local.json.site and roster.agents[seat].site")
    if owner and site != owner:
        raise ValueError(f"{seat} belongs to site {owner}; only its home site may consume or run it")


def parser(name):
    p = argparse.ArgumentParser(prog=name)
    p.add_argument("-d", "--mail-root", default=os.environ.get("AGENTMAIL_DIR", ".agent-mail"))
    p.add_argument("--site", help="local site override for federated mailboxes")
    return p


def send_main():
    p = parser("mail-send")
    for name in ("from", "to", "subject"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--type", default="info")
    for name in ("thread", "in-reply-to", "supersedes", "project", "task-id"):
        p.add_argument("--" + name)
    p.add_argument("--intent", choices=["research", "requirements", "proposal", "implementation", "review", "decision"])
    p.add_argument("--authority", choices=["product", "technical", "joint"])
    p.add_argument("--ref", action="append", default=[], help="shared-repository@full-commit:path (repeatable)")
    reply = p.add_mutually_exclusive_group()
    reply.add_argument("--ack", "--request-reply", action="store_true")
    reply.add_argument("--no-reply", action="store_true")
    body = p.add_mutually_exclusive_group()
    body.add_argument("-m", dest="body")
    body.add_argument("--body-file", type=Path)
    args = p.parse_args()
    if args.project and args.project not in roster(args.mail_root).get("projects", {}):
        p.error("project must appear in roster.projects")
    if (args.intent or args.authority) and not args.project:
        p.error("intent/authority requires --project")
    meta = {k: getattr(args, k) for k in ("thread", "in_reply_to", "supersedes", "project", "intent", "authority") if getattr(args, k)}
    task_id = args.task_id
    if task_id is None and args.type in {"task", "done", "review"}:
        agents = roster(args.mail_root).get("agents", {})
        seats = (args.to, getattr(args, "from")) if args.type == "task" else (getattr(args, "from"), args.to)
        for seat in seats:
            entry = agents.get(seat, {})
            if entry.get("role") in {"child", "worker"}:
                task_id = single_task_id(entry)
                break  # Do not attribute an ambiguous author task to its reviewer.
    if task_id is not None:
        if not line(task_id).strip():
            p.error("--task-id must be nonempty single-line text")
        meta["task_id"] = task_id
    requested = not args.no_reply and (args.ack or args.type in REQUEST_TYPES)
    meta.update(expects_reply=str(requested).lower(), ack="requested" if requested else "none")
    for ref in args.ref:
        line(ref)
        if not re.fullmatch(r".+@(?:[a-fA-F0-9]{40}|[a-fA-F0-9]{64}):[^\r\n]+", ref):
            p.error("--ref must be shared-repository@full-commit:path")
    if args.ref:
        meta["references"] = json.dumps(args.ref)
    text = args.body_file.read_text() if args.body_file else args.body if args.body is not None else sys.stdin.read()
    result = deliver(args.mail_root, getattr(args, "from"), args.to, args.subject, text, kind=args.type, metadata=meta)
    print(f"delivered: {result}")


def task_status(root, reader, data, path, h, text, *, check):
    entry = data["agents"][reader]
    task_id = h.get("task_id")
    if not task_id and h.get("type") in TASK_INSTRUCTIONS:
        task_id = single_task_id(entry)
    if not isinstance(task_id, str) or not task_id:
        return "", True
    try:
        worker, task_entry = task_worker(data, task_id, include_closed=True)
    except ValueError:
        return " — task owner ambiguous", True
    if not worker:
        return " — task owner unknown", True
    owner = task_owner(root, data, worker, task_entry, task_id)
    if not owner:
        return " — task owner unknown", True
    label = f" — task owner {owner}"
    if worker == reader and h.get("task_control") and h.get("id") != task_entry.get("task_control_id"):
        return label + " — superseded task control", False
    if h.get("from") == owner:
        return label, True
    label += " — advice for the owner"
    if check or worker != reader or h.get("type") not in TASK_INSTRUCTIONS:
        return label, True
    bound = os.environ.get("AGENTMAIL_SEAT")
    if bound and bound != reader:
        raise ValueError(f"session is bound to {bound}, not {reader}")
    original_id = message_key(path, h)
    route_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"iac:route:{reader}:{owner}:{original_id}"))
    deliver_locked(root, reader, owner, "routed to owner",
                   f"Instruction received by {reader} for {task_id}:\n\n{text}",
                   metadata={"task_id": task_id, "in_reply_to": original_id,
                             "expects_reply": "false", "ack": "none"}, message_id=route_id)
    return label + " — routed to owner", False


def read_main(check=False):
    p = parser("mail-check" if check else "mail-read")
    p.add_argument("seat")
    p.add_argument("--headers", action="store_true")
    args = p.parse_args()
    target = inbox(args.mail_root, args.seat)
    if not check:
        require_home_site(args.mail_root, args.seat, args.site)
    with lock(args.mail_root, "consume-" + args.seat):
        count = 0
        for path in mail_files(target / "new"):
            if path.is_symlink():
                raise ValueError("message must not be a symlink")
            with lock(args.mail_root, "transport", wait=10):
                text = path.read_text()
                h = headers(text)
                label, show_body = task_status(args.mail_root, args.seat, roster(args.mail_root),
                                               path, h, text, check=check)
            if args.headers:
                print(f"{path.name} — {h.get('from')}: {h.get('subject')}{label}")
            elif show_body:
                print(f"═══ {path.name} ═══{label}\n{text}")
            else:
                print(f"═══ {path.name} ═══{label}")
            sys.stdout.flush()
            if not check:
                acknowledge(args.mail_root, path)
            count += 1
        if not count:
            print(f"(no unread mail for {args.seat})")


def routine_ack(h):
    """A bare pickup acknowledgement. Done/verdict/blocked/info mail can need action without a reply."""
    return (h.get("type") == "ack" and "supersedes" not in h
            and h.get("expects_reply", "false") == "false" and h.get("ack", "none") == "none")


def watch_main():
    p = parser("mail-watch")
    p.add_argument("seat")
    p.add_argument("-i", "--interval", type=float, default=5)
    args = p.parse_args()
    if args.interval <= 0:
        p.error("interval must be positive")
    target = inbox(args.mail_root, args.seat)
    require_home_site(args.mail_root, args.seat, args.site)
    quiet = os.environ.get("IAC_QUIET_ACKS_ENABLED") == "1"  # skipped acks stay unread
    with lock(args.mail_root, "watch-" + args.seat):
        seen = set()
        while True:
            try:
                with lock(args.mail_root, "transport"):
                    for path in mail_files(target / "new"):
                        if path.name in seen or path.is_symlink():
                            continue
                        try:
                            h = headers(path.read_text())
                        except ValueError as exc:
                            print(f"MAIL {args.seat} {path.name} — malformed: {exc}", flush=True)
                            seen.add(path.name)
                            continue
                        if not (quiet and routine_ack(h)):
                            print(f"MAIL {args.seat} {path.name} — {h.get('from')}: {h.get('subject')}", flush=True)
                        seen.add(path.name)
            except (RuntimeError, FileNotFoundError):
                pass
            time.sleep(args.interval)


def main(name):
    try:
        {"mail-send": send_main, "mail-read": read_main,
         "mail-check": lambda: read_main(check=True), "mail-watch": watch_main}[name]()
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
