"""
Numbers for the admin page counters and Admin › Analytics (data comes from tracking.py).

Who counts as what:
  • A "visitor" is one person. Members are counted by account (one member on a phone and a laptop = 1).
    Guests are counted by browser (we can't tell two guest browsers belong to the same person).
  • A "visit" is a stretch of activity; 30 minutes of nothing → the next page is a new visit.
  • "Time on site" only counts time with the page open AND in use (see static/js/track.js).
  • You (the admin) and robots are never counted.
All dates are shown in India time (IST).
"""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from models import Photo, Visit, Visitor, db, utcnow

IST = timedelta(hours=5, minutes=30)
RANGES = (7, 30, 90)           # ✏️ the range buttons on the Analytics page


def ist_date(dt):
    return (dt + IST).date()


def today_ist():
    return ist_date(utcnow())


def _person(visitor_id, user_id):
    return ("m", user_id) if user_id else ("g", visitor_id)


def _visits_since(start_utc=None):
    q = (db.session.query(Visit.visitor_id, Visit.user_id, Visitor.user_id, Visit.started_at,
                          Visit.seconds_active, Visit.pages, Visit.source, Visitor.device)
         .join(Visitor, Visitor.id == Visit.visitor_id).filter(Visitor.is_owner.is_(False)))
    if start_utc is not None:
        q = q.filter(Visit.started_at >= start_utc)
    return q.all()


def nice_duration(seconds):
    seconds = int(round(seconds or 0))
    if seconds < 60:
        return f"{seconds}s"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m}m {s:02d}s"
    h, m = divmod(m, 60)
    return f"{h}h {m:02d}m"


def summary():
    """The counters on the admin page (all time)."""
    rows = _visits_since()
    people, members, guests = set(), set(), set()
    seconds = 0
    today = today_ist()
    today_people, today_visits = set(), 0
    for vid, visit_uid, visitor_uid, started, secs, _pages, _src, _dev in rows:
        p = _person(vid, visit_uid or visitor_uid)
        people.add(p)
        (members if p[0] == "m" else guests).add(p)
        seconds += secs or 0
        if ist_date(started) == today:
            today_people.add(p)
            today_visits += 1
    n = len(people)
    return {"unique": n, "members": len(members), "guests": len(guests), "visits": len(rows),
            "today_visitors": len(today_people), "today_visits": today_visits,
            "total_seconds": seconds, "avg_seconds": seconds / n if n else 0,
            "avg_visit_seconds": seconds / len(rows) if rows else 0}


def report(days):
    """Everything the Analytics page draws, for the last `days` days (today included)."""
    days = days if days in RANGES else 30
    today = today_ist()
    first_day = today - timedelta(days=days - 1)
    start_utc = datetime.combine(first_day, datetime.min.time()) - IST
    rows = _visits_since(start_utc)

    # first day each person was ever seen (for "new vs returning" and the growth line)
    first_seen = {}
    for vid, visit_uid, visitor_uid, started, *_ in _visits_since():
        p = _person(vid, visit_uid or visitor_uid)
        d = ist_date(started)
        if p not in first_seen or d < first_seen[p]:
            first_seen[p] = d

    per_day = defaultdict(lambda: {"people": set(), "visits": 0, "seconds": 0})
    sources, devices, kinds = Counter(), Counter(), Counter()
    seen_people = set()
    for vid, visit_uid, visitor_uid, started, secs, _pages, src, dev in rows:
        p = _person(vid, visit_uid or visitor_uid)
        d = per_day[ist_date(started)]
        d["people"].add(p)
        d["visits"] += 1
        d["seconds"] += secs or 0
        sources[src or "Direct"] += 1
        if p not in seen_people:
            seen_people.add(p)
            devices[dev or "desktop"] += 1
            kinds["Members" if p[0] == "m" else "Guests"] += 1

    labels, visitors, visits, new, returning, minutes, avg_minutes, growth = [], [], [], [], [], [], [], []
    before = sum(1 for d in first_seen.values() if d < first_day)
    running = before
    for i in range(days):
        day = first_day + timedelta(days=i)
        d = per_day.get(day, {"people": set(), "visits": 0, "seconds": 0})
        n_new = sum(1 for p in d["people"] if first_seen.get(p) == day)
        running += n_new
        labels.append(day.strftime("%d %b"))
        visitors.append(len(d["people"]))
        visits.append(d["visits"])
        new.append(n_new)
        returning.append(len(d["people"]) - n_new)
        minutes.append(round(d["seconds"] / 60, 1))
        avg_minutes.append(round(d["seconds"] / 60 / len(d["people"]), 1) if d["people"] else 0)
        growth.append(running)

    total_seconds = sum(r[4] or 0 for r in rows)
    top_photos = (Photo.query.filter(Photo.views > 0).order_by(Photo.views.desc(), Photo.id.desc()).limit(8).all())
    return {
        "days": days, "labels": labels, "visitors": visitors, "visits": visits, "new": new,
        "returning": returning, "minutes": minutes, "avg_minutes": avg_minutes, "growth": growth,
        "totals": {"visitors": len(seen_people), "visits": len(rows),
                   "new": sum(new), "time": nice_duration(total_seconds),
                   "avg_time": nice_duration(total_seconds / len(seen_people)) if seen_people else "0s",
                   "growth": running - before},
        "sources": sources.most_common(6), "devices": [[k.capitalize(), v] for k, v in devices.most_common()],
        "kinds": [[k, kinds.get(k, 0)] for k in ("Members", "Guests")],
        "photos": [{"id": p.id, "title": p.title or f"Photo #{p.id}", "views": p.views,
                    "likes": p.like_count, "comments": p.comment_count} for p in top_photos],
    }
