"""Task lifecycle vocabulary and local append-only evidence (Python 3.9+ stdlib)."""
from datetime import datetime, timezone
from enum import Enum
import json
import os
from pathlib import Path
import re
import subprocess
import uuid

from iac import (deliver_locked, inbox, line, lock, roster, save_roster,
                 single_task_id, task_owner, task_worker, valid_id)


class EventType(str, Enum):
    LAUNCHED = "launched"
    TASK_SENT = "task_sent"
    ACK = "ack"
    CORRECTION = "correction"
    REVIEW_REQUESTED = "review_requested"
    REVIEW_COMPLETED = "review_completed"
    BLOCKER_OPENED = "blocker_opened"
    BLOCKER_RESOLVED = "blocker_resolved"
    DONE = "done"
    INTEGRATED = "integrated"
    REWORKED = "reworked"
    SUPERSEDED = "superseded"
    ABANDONED = "abandoned"
    CLOSED = "closed"
    STOPPED = "stopped"
    RESUMED = "resumed"
    REASSIGNED = "reassigned"


class Outcome(str, Enum):
    MERGED = "merged"
    MERGED_THEN_REWORKED = "merged_then_reworked"
    NOT_INTEGRATED = "not_integrated"
    ABANDONED = "abandoned"
    SUPERSEDED = "superseded"
    FAILED = "failed"


class SeatStatus(str, Enum):
    CLOSED = "closed"


def enum_value(enum, value):
    """Convert and validate vocabulary only at storage/CLI boundaries."""
    return enum(value).value


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def text_value(value):
    if not line(value).strip():
        raise ValueError("expected nonempty single-line text")
    return value


def commit_sha(value, repo=None):
    if not re.fullmatch(r"(?:[a-fA-F0-9]{40}|[a-fA-F0-9]{64})", value):
        raise ValueError("commit must be a full SHA (40 or 64 hex characters)")
    value = value.lower()
    if repo is not None:
        result = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--verify", "--end-of-options", value + "^{commit}"],
            capture_output=True, text=True, timeout=10)
        if result.returncode or result.stdout.strip().lower() != value:
            raise ValueError(f"commit {value} is not a commit in --repo {repo}")
    return value


def make_event(event_type, task_id, seat_id, actor, **fields):
    event = {"event_id": str(uuid.uuid4()), "time_utc": utc_now(),
             "event_type": enum_value(EventType, event_type),
             # Null is retained for legacy launches without an assigned task.
             "task_id": text_value(task_id) if task_id is not None else None,
             "seat_id": valid_id(seat_id), "actor": text_value(actor)}
    allowed = {"repo", "commit", "branch", "verdict", "review_round", "related_commit",
               "replaced_by", "reason", "outcome", "runtime", "model", "effort",
               "codex_home", "rules_revision", "commits", "previous_owner", "owner", "worktrees"}
    if set(fields) - allowed:
        raise ValueError("unknown event fields: " + ", ".join(sorted(set(fields) - allowed)))
    for key, value in fields.items():
        if value is None:
            event[key] = None
        elif key == "outcome":
            event[key] = enum_value(Outcome, value)
        elif key == "review_round":
            if type(value) is not int or value < 1:
                raise ValueError("review_round must be a positive integer")
            event[key] = value
        elif key == "commits":
            event[key] = [commit_sha(sha, fields.get("repo")) for sha in value]
        elif key in ("commit", "related_commit"):
            event[key] = commit_sha(value, fields.get("repo"))
        else:
            event[key] = text_value(str(value))
    return event


def _append_locked(root, event, *, commit=None):
    """Append under the events lock, rolling back this write if commit fails."""
    payload = (json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    fd = os.open(Path(root) / "events.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    try:
        offset = os.lseek(fd, 0, os.SEEK_END)
        try:
            view = memoryview(payload)
            while view:
                written = os.write(fd, view)
                if written == 0:
                    raise OSError("could not append event")
                view = view[written:]
            os.fsync(fd)
            if commit is not None:
                commit()
        except (OSError, ValueError):
            os.ftruncate(fd, offset)
            os.fsync(fd)
            raise
    finally:
        os.close(fd)


def append_event(root, event_type, task_id, seat_id, actor, **fields):
    event = make_event(event_type, task_id, seat_id, actor, **fields)
    with lock(root, "events", wait=10):
        _append_locked(root, event)
    return event


def release_worktrees(seat_id, task_id, outcome, data):
    """Remove the closing seat's clean, pushed worktrees; report anything left behind."""
    import treesweep
    home = data["agents"][seat_id].get("home")
    roots = [Path(home) / ".treehouse"] if home else []
    # This seat is closing, so it counts as closed; only its own tree goes (not the task id, not siblings).
    closed = treesweep.closed_workers({seat_id: dict(data["agents"][seat_id], status=SeatStatus.CLOSED.value)})
    try:
        rows = treesweep.sweep(roots, apply=True, closed=closed, holders={seat_id},
                               merged=outcome in (Outcome.MERGED, Outcome.MERGED_THEN_REWORKED))
    except (OSError, subprocess.SubprocessError) as exc:
        return [f"tree sweep failed: {exc}"]
    return [f"{e['path']} {status}" + (f" ({note})" if note else "") for e, status, note in rows]


def close_seat(root, seat_id, outcome, reason, *, actor, task_id=None, operator=False,
               repo=None, commits=(), replaced_by=None, **fields):
    valid_id(seat_id)
    outcome = Outcome(outcome)
    reason = text_value(reason)
    if commits and repo is None:
        raise ValueError("seat-close commits require --repo for verification")
    verified = list(dict.fromkeys(commit_sha(sha, repo) for sha in commits))
    if outcome in (Outcome.MERGED, Outcome.MERGED_THEN_REWORKED) and not verified:
        raise ValueError("merged outcomes require at least one verified --commit and --repo")
    if outcome == Outcome.SUPERSEDED and not replaced_by:
        raise ValueError("superseded requires --replaced-by TASK")
    if replaced_by is not None:
        text_value(replaced_by)
    # The transport lock also coordinates roster snapshots with mail-sync.
    with lock(root, "transport", wait=10), lock(root, "roster", wait=10):
        data = roster(root)
        if seat_id not in data.get("agents", {}):
            raise ValueError(f"unknown seat {seat_id!r}")
        entry = data["agents"][seat_id]
        assigned = single_task_id(entry)
        task_id = task_id if task_id is not None else assigned
        if not task_id:
            raise ValueError("seat-close requires one roster task_id or --task-id")
        text_value(task_id)
        if assigned and task_id != assigned:
            raise ValueError("--task-id differs from the seat's assigned task")
        owner = task_owner(root, data, seat_id, entry, task_id)
        if owner and not operator and actor != owner:
            raise ValueError(f"only task owner {owner} may close {task_id!r}")
        actor = "operator" if operator else actor or data.get("roster_owner")
        if not actor:
            raise ValueError("provide --actor (or set AGENTMAIL_SEAT or roster_owner)")
        if replaced_by == task_id:
            raise ValueError("a task cannot supersede itself")
        evidence = dict(fields, outcome=outcome, reason=reason, commits=verified)
        if repo is not None:
            evidence["repo"] = str(Path(repo).resolve())
        if verified:
            evidence["commit"] = verified[-1]
        if replaced_by is not None:
            evidence["replaced_by"] = replaced_by
        event = make_event(EventType.CLOSED, task_id, seat_id, actor, **evidence)
        if entry.get("status") == SeatStatus.CLOSED:
            if (entry.get("outcome") == outcome and entry.get("commits") == verified
                    and entry.get("close_reason") == reason and entry.get("replaced_by") == replaced_by):
                return None  # An identical close is a successful no-op.
            raise ValueError("seat is already closed; refusing to replace its outcome")
        if outcome in (Outcome.MERGED, Outcome.MERGED_THEN_REWORKED, Outcome.NOT_INTEGRATED, Outcome.ABANDONED):
            report = release_worktrees(seat_id, task_id, outcome, data)
            if report:
                event["worktrees"] = "; ".join(report)
                print("worktrees: " + event["worktrees"])
        entry.update(status=enum_value(SeatStatus, SeatStatus.CLOSED), closed_at=event["time_utc"],
                     outcome=enum_value(Outcome, outcome), commits=verified, close_reason=reason,
                     close_event_id=event["event_id"])
        if replaced_by:
            entry["replaced_by"] = replaced_by
        # Evidence is durable before the atomic roster replacement. These are two
        # files, not a crash-atomic transaction; never report success on failure.
        with lock(root, "events", wait=10):
            _append_locked(root, event)
            save_roster(root, data)
    return event


def control_task(root, action, task_id, *, to=None, operator=False):
    action_event = {"stop": EventType.STOPPED, "resume": EventType.RESUMED,
                    "reassign": EventType.REASSIGNED}[action]
    text_value(task_id)
    if (action == "reassign") != (to is not None):
        raise ValueError("--to is required for reassign and only applies to reassign")
    actor = os.environ.get("AGENTMAIL_SEAT")
    if operator and actor:
        raise ValueError("--operator requires an unbound human shell")
    with lock(root, "transport", wait=10), lock(root, "roster", wait=10):
        data = roster(root)
        worker, entry = task_worker(data, task_id)
        if not worker:
            raise ValueError(f"no active worker for task {task_id!r}")
        owner = task_owner(root, data, worker, entry, task_id)
        if not owner:
            raise ValueError(f"task {task_id!r} has no owner")
        if not operator and actor != owner:
            raise ValueError(f"only task owner {owner} may {action} {task_id!r}")
        next_owner = to if to is not None else owner
        if to is not None:
            inbox(root, to)
            if to == owner:
                raise ValueError(f"{to} already owns {task_id!r}")
            if data["agents"][to].get("status") == SeatStatus.CLOSED:
                raise ValueError(f"{to} is closed")
        state = entry.get("task_state")
        if action == "stop":
            state = "stopped"
            instruction = f"Stop work on task {task_id}."
        elif action == "resume":
            state = "running"
            instruction = f"Resume work on task {task_id}."
        else:
            instruction = f"Take task instructions for {task_id} from {next_owner}."
            if state == "stopped":
                instruction += " Keep work stopped."
            elif state == "running":
                instruction += " Resume work if paused."
        event = make_event(action_event, task_id, worker, "operator" if operator else actor,
                           previous_owner=owner, owner=next_owner)
        entry.update(owner=next_owner, task_control_id=event["event_id"])
        if state is not None:
            entry["task_state"] = state
        # Holding transport keeps the instruction hidden from mail-read until
        # the roster and audit are recorded. Its ID also identifies stale mail.
        with lock(root, "events", wait=10):
            notice = deliver_locked(root, next_owner, worker, f"{action} {task_id}", instruction,
                                    kind=action, message_id=event["event_id"],
                                    metadata={"task_id": task_id, "owner": next_owner,
                                              "task_control": "true", "expects_reply": "false",
                                              "ack": "none"})
            try:
                _append_locked(root, event, commit=lambda: save_roster(root, data))
            except (OSError, ValueError):
                notice.unlink()
                raise
    return event


def task_main():
    import argparse

    p = argparse.ArgumentParser(prog="seat-task", allow_abbrev=False,
                                description="Control a task from its current owner's bound seat.")
    p.add_argument("-d", "--mail-root", default=os.environ.get("AGENTMAIL_DIR", ".agent-mail"))
    p.add_argument("--operator", action="store_true", help="act as the human operator from an unbound shell")
    p.add_argument("--to", help="registered seat receiving control on reassign")
    p.add_argument("action", choices=("stop", "resume", "reassign"))
    p.add_argument("task_id")
    args = p.parse_args()
    event = control_task(args.mail_root, args.action, args.task_id, to=args.to, operator=args.operator)
    print("event_id: " + json.dumps(event["event_id"]))


def cli_main(command):
    import argparse
    import sys

    class Parser(argparse.ArgumentParser):
        def error(self, message):
            print("error: " + json.dumps(message))
            self.print_help(file=sys.stdout)
            raise SystemExit(2)

    p = Parser(prog=command, allow_abbrev=False,
               description="Record durable task evidence without stopping any processes.",
               epilog=("Example: fleet-event integrated --task-id fix-1 --seat worker --actor overseer -d MAIL\n"
                       "Example: seat-close worker --outcome not_integrated --reason 'report delivered' -d MAIL\n"
                       "seat-close also removes the seat's worktree (lease holder = seat or task id) when its outcome is\n"
                       "merged, not_integrated or abandoned and the tree is clean, pushed and idle; otherwise it keeps\n"
                       "the tree and lists it in the closed event. Run tree-sweep for the rest."),
               formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-v", "-V", "--version", action="version", version="1.0.0")
    p.add_argument("-d", "--mail-root", default=os.environ.get("AGENTMAIL_DIR", ".agent-mail"))
    p.add_argument("--task-id", required=command == "fleet-event")
    p.add_argument("--actor", default=os.environ.get("AGENTMAIL_SEAT"))
    p.add_argument("--repo", type=Path)
    p.add_argument("--branch")
    p.add_argument("--verdict")
    p.add_argument("--review-round", type=int)
    p.add_argument("--related-commit")
    p.add_argument("--replaced-by")
    p.add_argument("--reason", required=command == "seat-close")
    if command == "fleet-event":
        p.add_argument("event_type", choices=[enum_value(EventType, e) for e in EventType])
        p.add_argument("--seat", "--seat-id", dest="seat_id", required=True)
        p.add_argument("--commit")
    else:
        p.add_argument("seat_id")
        p.add_argument("--operator", action="store_true")
        p.add_argument("--outcome", required=True, choices=[enum_value(Outcome, o) for o in Outcome])
        p.add_argument("--commit", action="append", default=[])
    args = p.parse_args()
    try:
        actor = args.actor
        fields = {k: getattr(args, k) for k in ("branch", "verdict", "review_round", "related_commit", "replaced_by", "reason")
                  if getattr(args, k) is not None}
        if command == "fleet-event":
            actor = actor or roster(args.mail_root).get("roster_owner")
            if not actor:
                raise ValueError("provide --actor (or set AGENTMAIL_SEAT or roster_owner)")
            if args.repo is not None:
                fields["repo"] = str(args.repo.resolve())
            if args.commit is not None:
                fields["commit"] = args.commit
            event = append_event(args.mail_root, args.event_type, args.task_id, args.seat_id, actor, **fields)
        else:
            bound = os.environ.get("AGENTMAIL_SEAT")
            if bound and (args.operator or actor != bound):
                raise ValueError(f"close must use the bound seat {bound}; --operator requires an unbound human shell")
            event = close_seat(args.mail_root, args.seat_id, args.outcome, actor=actor,
                               task_id=args.task_id, repo=args.repo, commits=args.commit,
                               operator=args.operator, **fields)
        print("event_id: " + json.dumps(event["event_id"]) if event else "status: already closed")
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print("error: " + json.dumps(str(exc)))
        print("help: " + json.dumps(f"Run {command} --help for required evidence and flags"))
        return 1
