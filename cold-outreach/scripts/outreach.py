#!/usr/bin/env python3
"""Rulebook for the cold-outreach skill: keeps the prospect list and decides what may be sent.

The agent writes; this releases. A message is released only if a person approved that exact text,
the prospect hasn't replied or opted out, nobody is on the never-contact list, and the daily cap has room.
Python standard library only.
"""
import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

CHANNELS = ("email", "linkedin", "instagram")
DEFAULTS = {"caps": {"email": 10, "linkedin": 10, "instagram": 10}, "followup_days": [3, 7],
            "send_days": [0, 1, 2, 3, 4], "reply_approval": True, "paused": False,
            "email_start": None}  # YYYY-MM-DD: no cold email before the inbox has finished warming up
LABELS = {"interested": "replied", "question": "replied", "not_now": "closed",
          "unsubscribe": "suppressed", "bounce": "suppressed"}
SCHEMA = """
create table if not exists prospects(id integer primary key, name text not null, email text, linkedin text,
  instagram text, reason text not null, source text, status text not null default 'active', created_at text not null);
create table if not exists messages(id integer primary key, prospect_id integer not null references prospects(id),
  channel text not null, step integer not null, subject text not null default '', body text not null,
  approved_hash text, approved_by text, sent_at text);
create table if not exists events(id integer primary key, prospect_id integer, kind text not null, detail text,
  at text not null);
create table if not exists blocked(value text primary key);
"""


class Refused(Exception):
    pass


def open_db(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder / "config.json").exists():
        (folder / "config.json").write_text(json.dumps(DEFAULTS, indent=2), encoding="utf-8")
    db = sqlite3.connect(folder / "outreach.db")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def load_config(folder):
    return {**DEFAULTS, **json.loads((Path(folder) / "config.json").read_text(encoding="utf-8-sig"))}


def _hash(subject, body):
    return hashlib.sha256(f"{subject}\n{body}".encode()).hexdigest()


def _log(db, pid, kind, detail="", now=None):
    db.execute("insert into events(prospect_id, kind, detail, at) values (?,?,?,?)",
               (pid, kind, detail, (now or datetime.now()).isoformat(timespec="seconds")))
    db.commit()


def _prospect(db, pid):
    p = db.execute("select * from prospects where id=?", (pid,)).fetchone()
    if not p:
        raise Refused(f"no prospect {pid}")
    return p


def _plain(text):
    return "".join(ch for ch in str(text or "").lower() if ch.isalnum())


def is_blocked(db, p):
    """Punctuation and spacing don't matter: "Acme, Inc." matches a block on "acme inc"."""
    hay = [_plain(p[k]) for k in ("name", *CHANNELS)]
    return any(_plain(r["value"]) in h for r in db.execute("select value from blocked") for h in hay)


def block(db, value):
    value = value.strip().lower()
    if len(_plain(value)) < 3:
        raise Refused("too short: it would match almost everyone")
    db.execute("insert or ignore into blocked values (?)", (value,))
    db.commit()


def add(db, name, reason, email=None, linkedin=None, instagram=None, source=""):
    p = {"name": name.strip(), "email": (email or "").strip().lower() or None,
         "linkedin": (linkedin or "").strip() or None, "instagram": (instagram or "").strip() or None}
    if not p["name"] or not reason.strip():
        raise Refused("a prospect needs a name and one verified reason to contact them")
    if not any(p[c] for c in CHANNELS):
        raise Refused("no email or profile to reach them on")
    if is_blocked(db, p):
        raise Refused(f"{p['name']} is on the never-contact list")
    for c in CHANNELS:  # column names come from the constant above, never from input
        if p[c] and db.execute(f"select 1 from prospects where lower({c})=?", (p[c].lower(),)).fetchone():
            raise Refused(f"{p['name']} is already on the list")
    cur = db.execute("insert into prospects(name,email,linkedin,instagram,reason,source,created_at) values (?,?,?,?,?,?,?)",
                     (p["name"], p["email"], p["linkedin"], p["instagram"], reason.strip(), source,
                      datetime.now().isoformat(timespec="seconds")))
    db.commit()
    return cur.lastrowid


def draft(db, cfg, pid, channel, step, body, subject=""):
    """Save a message. step 1+ is the sequence; step 0 answers a reply. Changing text clears its approval."""
    p = _prospect(db, pid)
    if channel not in CHANNELS or not p[channel]:
        raise Refused(f"no {channel} on file for {p['name']}")
    if not body.strip() or step < 0:
        raise Refused("a message needs text and a step of 0 or more")
    last = len(cfg["followup_days"]) + 1
    if step > last:
        raise Refused(f"the sequence ends at step {last}; add a day to followup_days in config.json for more")
    auto = step == 0 and not cfg["reply_approval"]
    stamp = (_hash(subject, body), "auto") if auto else (None, None)
    # one unsent message per step; an answer (step 0) that already went out doesn't block the next answer
    old = db.execute("select id, sent_at from messages where prospect_id=? and channel=? and step=? "
                     "order by sent_at is not null", (pid, channel, step)).fetchone()
    if old and old["sent_at"] and step > 0:
        raise Refused("that step was already sent")
    if old and not old["sent_at"]:
        db.execute("update messages set subject=?, body=?, approved_hash=?, approved_by=? where id=?",
                   (subject, body, *stamp, old["id"]))
        db.commit()
        return old["id"]
    cur = db.execute("insert into messages(prospect_id,channel,step,subject,body,approved_hash,approved_by) "
                     "values (?,?,?,?,?,?,?)", (pid, channel, step, subject, body, *stamp))
    db.commit()
    return cur.lastrowid


def _waiting(db):
    return [m for m in db.execute("select m.*, p.name, p.reason, p.email, p.linkedin, p.instagram "
                                  "from messages m join prospects p on p.id=m.prospect_id where m.sent_at is null order by m.prospect_id, m.channel, m.step")
            if m["approved_hash"] != _hash(m["subject"], m["body"])]


def review(db):
    out, last = ["# Waiting for a yes\n"], None
    for m in _waiting(db):
        if m["prospect_id"] != last:
            last = m["prospect_id"]
            out.append(f"\n## {m['name']} (prospect {last})\nWhy them: {m['reason']}\n")
        kind = "reply" if m["step"] == 0 else f"step {m['step']}"
        out.append(f"\n**Message {m['id']}: {m['channel']}, {kind}, to {m[m['channel']]}**" + (f" · subject: {m['subject']}" if m["subject"] else "")
                   + f"\n\n{m['body']}\n")
    return "".join(out) if last else "Nothing is waiting for approval.\n"


def approve(db, by, pids=None):
    """Record a person's yes for the exact text of every waiting message (or only the given prospects)."""
    if not by.strip():
        raise Refused("say who approved it")
    n = 0
    for m in _waiting(db):
        if pids is None or m["prospect_id"] in pids:
            db.execute("update messages set approved_hash=?, approved_by=? where id=?",
                       (_hash(m["subject"], m["body"]), by.strip(), m["id"]))
            n += 1
    _log(db, None, "approved", f"{n} messages by {by.strip()}")
    return n


def due(db, cfg, now=None):
    """Everything that may be sent right now, and nothing else."""
    now = now or datetime.now()
    if cfg["paused"]:
        return []
    today = now.date().isoformat()
    used = {c: db.execute("select count(*) from messages where channel=? and step=1 and substr(sent_at,1,10)=?",
                          (c, today)).fetchone()[0] for c in CHANNELS}
    out = []
    rows = db.execute("select m.*, p.name, p.status, p.email, p.linkedin, p.instagram from messages m "
                      "join prospects p on p.id=m.prospect_id where m.sent_at is null "
                      "order by (m.step=0) desc, (m.step>1) desc, m.prospect_id, m.step, m.channel").fetchall()
    for m in rows:
        ch, step = m["channel"], m["step"]
        if m["approved_hash"] != _hash(m["subject"], m["body"]) or m["status"] == "suppressed" or is_blocked(db, m):
            continue
        if step > 0:
            if m["status"] != "active" or now.weekday() not in cfg["send_days"]:
                continue  # any reply ends the sequence
            if ch == "email" and cfg.get("email_start") and today < cfg["email_start"]:
                continue  # still warming up; answers to replies are not held
            if step == 1:
                if used[ch] >= cfg["caps"].get(ch, 0):
                    continue
                used[ch] += 1
            else:  # follow-ups: previous step sent, and enough days since the first message
                sent = {r["step"]: r["sent_at"] for r in db.execute(
                    "select step, sent_at from messages where prospect_id=? and channel=? and sent_at is not null",
                    (m["prospect_id"], ch))}
                gaps = cfg["followup_days"]
                if step - 1 not in sent or step - 2 >= len(gaps) or \
                        (now.date() - date.fromisoformat(sent[1][:10])).days < gaps[step - 2]:
                    continue
        out.append({"id": m["id"], "prospect": m["name"], "prospect_id": m["prospect_id"], "channel": ch,
                    "step": step, "to": m[ch], "subject": m["subject"], "body": m["body"]})
    return out


def holds(db, cfg, now=None):
    """Plain reasons something is being held back. Shown with `due` so an empty list explains itself."""
    now = now or datetime.now()
    out = []
    if cfg["paused"]:
        out.append("everything is paused (\"paused\": true in config.json)")
    if now.weekday() not in cfg["send_days"]:
        out.append("today is not a sending day (answers to replies still go)")
    if cfg.get("email_start") and now.date().isoformat() < cfg["email_start"]:
        out.append(f"cold email is held until {cfg['email_start']} while the inbox warms up")
    if n := len(_waiting(db)):
        out.append(f"{n} waiting for approval (run review)")
    return out


def mark_sent(db, cfg, mid, now=None):
    now = now or datetime.now()
    hit = [d for d in due(db, cfg, now) if d["id"] == mid]
    if not hit:
        why = "; ".join(holds(db, cfg, now))
        raise Refused(f"message {mid} is not cleared to send, so it must not have been sent" + (f" ({why})" if why else ""))
    db.execute("update messages set sent_at=? where id=?", (now.isoformat(timespec="seconds"), mid))
    _log(db, hit[0]["prospect_id"], "sent", f"{hit[0]['channel']} step {hit[0]['step']}", now)


def reply(db, pid, label, text=""):
    p = _prospect(db, pid)
    if label not in LABELS:
        raise Refused(f"label must be one of: {', '.join(LABELS)}")
    db.execute("update prospects set status=? where id=?", (LABELS[label], pid))
    if LABELS[label] == "suppressed":  # never again, even if someone adds them a second time
        for c in CHANNELS:
            if p[c]:
                db.execute("insert or ignore into blocked values (?)", (p[c].lower(),))
    _log(db, pid, f"reply:{label}", text)


def booked(db, pid, when):
    _prospect(db, pid)
    _log(db, pid, "booked", when)


def status(db):
    one = lambda q: db.execute(q).fetchone()[0]  # noqa: E731
    return {"prospects": dict(db.execute("select status, count(*) from prospects group by 1").fetchall()),
            "waiting_for_approval": len(_waiting(db)),
            "sent": one("select count(*) from messages where sent_at is not null"),
            "replies": dict(db.execute("select substr(kind,7), count(*) from events where kind like 'reply:%' group by 1").fetchall()),
            "calls_booked": one("select count(*) from events where kind='booked'"),
            "never_contact": one("select count(*) from blocked")}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", default="outreach", help="folder holding the list and config (default: ./outreach)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    a = sub.add_parser("add")
    a.add_argument("--name", required=True), a.add_argument("--reason", required=True)
    for f in (*CHANNELS, "source"):
        a.add_argument(f"--{f}")
    d = sub.add_parser("draft")
    d.add_argument("prospect", type=int), d.add_argument("--channel", required=True, choices=CHANNELS)
    d.add_argument("--step", type=int, required=True), d.add_argument("--subject", default="")
    d.add_argument("--body-file", required=True, help="file with the message text, or - for stdin")
    sub.add_parser("review")
    v = sub.add_parser("approve")
    v.add_argument("--by", required=True), v.add_argument("prospects", type=int, nargs="*")
    sub.add_parser("due")
    s = sub.add_parser("sent")
    s.add_argument("message", type=int)
    r = sub.add_parser("reply")
    r.add_argument("prospect", type=int), r.add_argument("--label", required=True, choices=list(LABELS))
    r.add_argument("--text", default="")
    b = sub.add_parser("block")
    b.add_argument("value")
    k = sub.add_parser("booked")
    k.add_argument("prospect", type=int), k.add_argument("--when", required=True)
    sub.add_parser("status")
    x = ap.parse_args(argv)
    for s in (sys.stdin, sys.stdout, sys.stderr):  # a Windows PC defaults to an older character set
        s.reconfigure(encoding="utf-8")
    db, cfg = open_db(x.dir), load_config(x.dir)
    try:
        if x.cmd == "init":
            print(f"ready: {Path(x.dir).resolve()}")
        elif x.cmd == "add":
            print(add(db, x.name, x.reason, x.email, x.linkedin, x.instagram, x.source or ""))
        elif x.cmd == "draft":
            body = sys.stdin.read() if x.body_file == "-" else Path(x.body_file).read_text(encoding="utf-8-sig")
            print(draft(db, cfg, x.prospect, x.channel, x.step, body.strip(), x.subject))
        elif x.cmd == "review":
            out = Path(x.dir) / "review.md"
            out.write_text(review(db), encoding="utf-8")
            print(out.resolve())
        elif x.cmd == "approve":
            print(f"approved {approve(db, x.by, set(x.prospects) or None)} messages")
        elif x.cmd == "due":
            print(json.dumps(due(db, cfg), indent=2))
            for h in holds(db, cfg):
                print(f"held: {h}", file=sys.stderr)
        elif x.cmd == "sent":
            mark_sent(db, cfg, x.message)
            print("recorded")
        elif x.cmd == "reply":
            reply(db, x.prospect, x.label, x.text)
            print("recorded")
        elif x.cmd == "block":
            block(db, x.value)
            print("blocked")
        elif x.cmd == "booked":
            booked(db, x.prospect, x.when)
            print("recorded")
        elif x.cmd == "status":
            print(json.dumps(status(db), indent=2))
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
