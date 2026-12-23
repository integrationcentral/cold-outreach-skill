"""Run: python3 test_outreach.py"""
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta

import outreach as o

MON = datetime(2026, 1, 5, 10)  # a Monday


def fresh(**cfg):
    return o.open_db(tempfile.mkdtemp()), {**o.DEFAULTS, **cfg}


def person(db, n=1):
    return o.add(db, f"Shop {n}", "phone link is broken", email=f"owner{n}@shop{n}.com", linkedin=f"linkedin.com/in/shop{n}")


def ids(db, cfg, now=MON):
    return [d["id"] for d in o.due(db, cfg, now)]


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except o.Refused:
        return True
    return False


def test_nothing_sends_without_approval():
    db, cfg = fresh()
    m = o.draft(db, cfg, person(db), "email", 1, "Hi there", "your site")
    assert ids(db, cfg) == []
    assert refused(o.mark_sent, db, cfg, m, MON)
    assert refused(o.approve, db, " ")  # a yes needs a name
    assert o.approve(db, "Sam") == 1
    assert ids(db, cfg) == [m]


def test_editing_after_approval_needs_a_new_yes():
    db, cfg = fresh()
    p = person(db)
    o.draft(db, cfg, p, "email", 1, "Hi there")
    o.approve(db, "Sam")
    o.draft(db, cfg, p, "email", 1, "Hi there, changed")
    assert ids(db, cfg) == []


def test_daily_cap_and_follow_up_timing():
    db, cfg = fresh(caps={"email": 2, "linkedin": 1, "instagram": 0})
    for n in (1, 2, 3):
        p = person(db, n)
        for step in (1, 2, 3):
            o.draft(db, cfg, p, "email", step, f"email {step}")
        o.draft(db, cfg, p, "linkedin", 1, "dm")
    o.approve(db, "Sam")
    first = o.due(db, cfg, MON)
    assert [(d["channel"], d["step"]) for d in first] == [("email", 1), ("linkedin", 1), ("email", 1)]
    for d in first:
        o.mark_sent(db, cfg, d["id"], MON)
    assert ids(db, cfg) == []  # caps used up, follow-ups not due yet
    later = o.due(db, cfg, MON + timedelta(days=3))  # Thursday
    assert sorted((d["step"], d["channel"]) for d in later) == [(1, "email"), (1, "linkedin"), (2, "email"), (2, "email")]
    for d in later:
        o.mark_sent(db, cfg, d["id"], MON + timedelta(days=3))
    week = o.due(db, cfg, MON + timedelta(days=7))
    assert sorted(d["step"] for d in week if d["channel"] == "email") == [2, 3, 3]  # day 7 counts from the first email; shop 3 started Thursday


def test_a_reply_stops_the_sequence_and_opt_out_is_permanent():
    db, cfg = fresh()
    a, b = person(db, 1), person(db, 2)
    for p in (a, b):
        o.draft(db, cfg, p, "email", 1, "one")
        o.draft(db, cfg, p, "email", 2, "two")
    o.approve(db, "Sam")
    for d in o.due(db, cfg, MON):
        o.mark_sent(db, cfg, d["id"], MON)
    o.reply(db, a, "interested", "tell me more")
    o.reply(db, b, "unsubscribe")
    assert ids(db, cfg, MON + timedelta(days=3)) == []
    answer = o.draft(db, cfg, a, "email", 0, "Happy to. Here's my calendar.")
    o.draft(db, cfg, b, "email", 0, "Sorry to bother you")
    o.approve(db, "Sam")
    assert ids(db, cfg, MON + timedelta(days=5)) == [answer]  # replies go any day; never to an opt-out
    assert refused(o.add, db, "Shop 2 again", "x", email="OWNER2@shop2.com")


def test_never_contact_list_is_checked_when_adding_and_when_sending():
    db, cfg = fresh()
    o.block(db, "Rival Agency")
    assert refused(o.add, db, "Rival Agency Inc", "x", email="a@b.com")
    assert refused(o.block, db, "a")  # too short: would block everyone
    p = person(db)
    o.draft(db, cfg, p, "email", 1, "one")
    o.approve(db, "Sam")
    o.block(db, "shop1.com")
    assert ids(db, cfg) == []


def test_weekends_and_pause():
    db, cfg = fresh()
    o.draft(db, cfg, person(db), "email", 1, "one")
    o.approve(db, "Sam")
    assert ids(db, cfg, MON + timedelta(days=5)) == []
    assert ids(db, {**cfg, "paused": True}) == []
    assert len(ids(db, cfg)) == 1


def test_bad_input_is_refused():
    db, cfg = fresh()
    p = o.add(db, "Email only", "reason", email="x@y.com")
    assert refused(o.add, db, "No reason", " ", email="q@y.com")
    assert refused(o.add, db, "Unreachable", "reason")
    assert refused(o.add, db, "Twin", "reason", email="X@Y.com")
    assert refused(o.draft, db, cfg, p, "linkedin", 1, "no handle on file")
    assert refused(o.draft, db, cfg, p, "email", 1, "  ")


def test_replies_can_skip_approval_only_when_the_profile_says_so():
    db, cfg = fresh(reply_approval=False)
    p = person(db)
    o.reply(db, p, "question", "how much?")
    answer = o.draft(db, cfg, p, "email", 0, "It's $500.")
    first = o.draft(db, cfg, person(db, 2), "email", 1, "cold")
    assert ids(db, cfg) == [answer] and first not in ids(db, cfg)


def test_email_waits_for_warm_up_to_finish():
    db, cfg = fresh(email_start="2026-01-19")
    p = person(db)
    o.draft(db, cfg, p, "email", 1, "cold email")
    dm = o.draft(db, cfg, p, "linkedin", 1, "cold dm")
    o.approve(db, "Sam")
    assert ids(db, cfg) == [dm]  # only email waits
    assert len(ids(db, cfg, MON + timedelta(days=14))) == 2


def test_an_empty_list_says_why():
    db, cfg = fresh(email_start="2026-01-19")
    o.draft(db, cfg, person(db), "email", 1, "cold")
    assert "1 waiting for approval" in " ".join(o.holds(db, cfg, MON))
    assert "2026-01-19" in " ".join(o.holds(db, cfg, MON))
    assert "paused" in " ".join(o.holds(db, {**cfg, "paused": True}, MON))
    assert "sending day" in " ".join(o.holds(db, cfg, MON + timedelta(days=5)))
    o.approve(db, "Sam")
    assert o.holds(db, {**cfg, "email_start": None}, MON) == []


def test_a_step_past_the_last_follow_up_is_refused():
    db, cfg = fresh(followup_days=[3, 7])
    p = person(db)
    o.draft(db, cfg, p, "email", 3, "last one")
    assert refused(o.draft, db, cfg, p, "email", 4, "could never send")


def test_review_shows_the_message_number_and_where_it_goes():
    db, cfg = fresh()
    m = o.draft(db, cfg, person(db), "email", 1, "hello")
    page = o.review(db)
    assert f"Message {m}:" in page and "owner1@shop1.com" in page


def test_never_contact_ignores_punctuation():
    db, cfg = fresh()
    o.block(db, "Rival Agency Inc")
    assert refused(o.add, db, "Rival Agency, Inc.", "x", email="a@b.com")
    assert refused(o.block, db, "a.-")


def test_rewriting_an_answer_replaces_the_one_waiting():
    db, cfg = fresh()
    p = person(db)
    o.reply(db, p, "question", "how much?")
    a = o.draft(db, cfg, p, "email", 0, "first try")
    assert o.draft(db, cfg, p, "email", 0, "second try") == a
    assert o.status(db)["waiting_for_approval"] == 1
    o.approve(db, "Sam")
    o.mark_sent(db, cfg, a, MON)
    assert o.draft(db, cfg, p, "email", 0, "a later answer") != a

def test_accents_and_symbols_survive_on_a_pc():
    # A Windows PC reads and writes files in an older character set unless told otherwise.
    d = tempfile.mkdtemp()
    env = {**os.environ, "LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
    text = "Caf\u00e9 Ren\u00e9e \u2013 \u201chello\u201d \u2713"

    def run(*args, stdin=None):
        r = subprocess.run([sys.executable, o.__file__, "--dir", d, *args], input=stdin, capture_output=True, env=env)
        assert r.returncode == 0, r.stderr.decode()
        return r.stdout

    run("init")
    run("add", "--name", "Shop", "--reason", "r", "--email", "a@shop.invalid")
    body = os.path.join(d, "body.txt")
    with open(body, "w", encoding="utf-8") as f:
        f.write(text)
    run("draft", "1", "--channel", "email", "--step", "1", "--subject", "s", "--body-file", body)
    run("review")
    with open(os.path.join(d, "review.md"), encoding="utf-8") as f:
        assert text in f.read()
    run("draft", "1", "--channel", "email", "--step", "1", "--subject", "s", "--body-file", "-", stdin=(text + " again").encode("utf-8"))
    run("review")
    with open(os.path.join(d, "review.md"), encoding="utf-8") as f:
        assert text + " again" in f.read()


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
