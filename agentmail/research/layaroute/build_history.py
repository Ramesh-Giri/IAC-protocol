#!/usr/bin/env python3
"""Build sanitized inference briefs and separate private lineage indexes.

Only the earliest direct type:task mail and its subject feed task_text. Outcomes,
review messages, seat identities and source references stay in a separate
ID-only lineage file and are never training features.
"""
from __future__ import annotations
import argparse, collections, datetime as dt, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "agentmail" / "lib"))
from laya_contract import MAX_BRIEF_CHARS, sanitize_full_text, truncate_text  # noqa: E402
from laya_safety import security_floor_evidence  # noqa: E402


def sanitize(value: str) -> str:
    return sanitize_full_text(value)


def parse_mail(path: Path) -> dict | None:
    raw = path.read_text(errors="replace")
    if not raw.startswith("---") or "\n---" not in raw[3:]:
        return None
    _, front, body = raw.split("---", 2)
    headers = {}
    for line in front.splitlines():
        if ":" not in line or line[:1].isspace():
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        try:
            value = json.loads(value) if value.startswith('"') else value
        except json.JSONDecodeError:
            value = value.strip('"')
        headers[key.strip()] = value
    return {"headers": headers, "body": body.strip(), "path": str(path)} if headers.get("type") else None


def brief_text(subject: str, body: str, task_id: str, limit: int = MAX_BRIEF_CHARS) -> tuple[str, bool]:
    text = (str(subject or "") + "\n" + str(body or "")).strip()
    # Drop launch metadata and repeated mail/task wrappers; retain the brief's
    # objective and acceptance language for the tier judgment.
    text = re.sub(rf"(?i)^TASK\s+{re.escape(task_id)}\s*", "", text)
    text = re.sub(rf"(?i)\bTask\s+{re.escape(task_id)}\s*", "", text)
    text = re.sub(r"(?i)\bSeat\s+[a-z0-9_-]+\.?", "", text)
    text = re.sub(r"(?i)\b(?:Worktree|Home|Roster home):[^\n]+", "", text)
    text = re.sub(r"(?im)^\s*(?:Branch|Model pin|Runtime|Effort):[^\n]*", "", text)
    text = sanitize_full_text(text)
    if len(text) <= limit:
        return text, False
    # Keep a complete lead and tail rather than cutting acceptance language;
    # this is exactly the inference-side excerpt policy.
    return truncate_text(text, limit), True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mail-root", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    events=[json.loads(x) for x in (args.mail_root/'events.jsonl').read_text().splitlines() if x.strip()]
    closed=collections.defaultdict(list)
    for event in events:
        if event.get('event_type')=='closed' and event.get('task_id'):
            closed[event['task_id']].append(event)
    mails=[m for p in list(args.mail_root.glob('*/cur/*.md'))+list(args.mail_root.glob('*/new/*.md')) if (m:=parse_mail(p))]
    seats_by_task=collections.defaultdict(set)
    for e in events:
        if e.get('task_id') and e.get('seat_id'):
            seats_by_task[e['task_id']].add(e['seat_id'])
    roster=json.loads((args.mail_root/'roster.json').read_text()).get('agents',{})
    for seat,agent in roster.items():
        if agent.get('task_id'):
            seats_by_task[agent['task_id']].add(seat)
    out, lineage, floors, missing, truncated = [], [], [], [], 0
    for task_id in sorted(closed):
        seats=seats_by_task[task_id]
        candidates=[]
        for mail in mails:
            h=mail['headers']
            if str(h.get('type','')).lower()=='task' and h.get('to') in seats and h.get('task_id')==task_id:
                candidates.append(mail)
        if not candidates:
            missing.append(task_id); continue
        source=min(candidates,key=lambda m:(str(m['headers'].get('sent','')),m['path']))
        text, was_truncated=brief_text(source['headers'].get('subject',''),source['body'],task_id)
        if len(text)<20:
            missing.append(task_id); continue
        truncated+=int(was_truncated)
        out.append({'task_id':task_id,'task_text':text})
        floors.append({'task_id':task_id,'security_floor_evidence':security_floor_evidence(
            str(source['headers'].get('subject',''))+'\n'+source['body'])})
        # Only message/event IDs are retained here. No names, seat IDs, bodies,
        # branches or account identifiers enter training or lineage data.
        status_ids=[]; review_ids=[]
        for mail in mails:
            h=mail['headers']
            if h.get('task_id')!=task_id: continue
            typ=str(h.get('type','')).lower()
            if typ in {'done','blocked'}: status_ids.append(h.get('id'))
            elif typ in {'review','verdict','review-request'}: review_ids.append(h.get('id'))
        lineage.append({'task_id':task_id,'task_mail_id':source['headers'].get('id'),'close_event_ids':sorted(e.get('event_id') for e in closed[task_id] if e.get('event_id')),'reported_close_outcomes':sorted(str(e.get('outcome','unknown')) for e in closed[task_id]),'status_mail_ids':sorted(x for x in status_ids if x),'review_mail_ids':sorted(x for x in review_ids if x)})
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in out))
    lineage_path=args.output.with_name('history-lineage.jsonl')
    lineage_path.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in lineage))
    args.output.with_name('history-floor.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in floors))
    # Retain only a safe supersession marker; the previous history contents
    # were contaminated and are not a permissible training/evaluation input.
    backup=args.output.with_name('history-v1.jsonl')
    backup.write_text(json.dumps({'artifact':'history-v1.jsonl','status':'superseded-unusable','replacement':args.output.name,'usable_for_training_or_evaluation':False},sort_keys=True)+'\n')
    summary={'rows':len(out),'unique_task_ids':len({r['task_id'] for r in out}),'missing_direct_first_task_mail':len(missing),'truncated_after_metadata_strip':truncated,'max_text_chars':max((len(r['task_text']) for r in out),default=0),'lineage_rows':len(lineage),'outputs':{'inference':str(args.output),'lineage':str(lineage_path),'superseded_marker':str(backup)}}
    (args.output.parent/'history-summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(json.dumps(summary,indent=2,sort_keys=True))
    return 0

if __name__=='__main__': raise SystemExit(main())
