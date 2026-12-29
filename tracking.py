"""
VISITOR STATISTICS — powers the counters on the admin page and Admin › Analytics.

How it works (no IP addresses are stored, no outside tracking service):
  • Every browser gets a random ID in a cookie called `xk_vid` (kept 1 year). That's one "visitor".
  • Each page opened adds to that browser's current "visit". 30 minutes without activity → the next
    page starts a new visit.
  • While a page is open AND being used, static/js/track.js sends a small "still here" ping every
    30 seconds. Those pings add up to "time on site". A tab left open in the background doesn't count.
  • When someone logs in, their browser is linked to their account → "members" vs "guests".
  • Your own browsers (the admin) and search-engine robots are left out of every number.

✏️ Settings: VISIT_GAP_MINUTES, BEAT_SECONDS (must match track.js), COOKIE_DAYS below.
"""
import re
import secrets
import time
from datetime import timedelta
from urllib.parse import urlparse

from flask import Blueprint, current_app, flash, g, jsonify, request, session
from flask_login import current_user

from models import Visit, Visitor, db, utcnow

VISIT_GAP_MINUTES = 30
BEAT_SECONDS = 30
COOKIE_NAME = "xk_vid"
COOKIE_DAYS = 365

BOT_RE = re.compile(r"bot|crawl|spider|slurp|preview|facebookexternalhit|whatsapp|telegram|curl|wget|python|"
                    r"headless|lighthouse|monitor|uptime", re.I)
MOBILE_RE = re.compile(r"Mobi|Android|iPhone|iPad|iPod", re.I)
SOURCES = [("instagram", "Instagram"), ("google", "Google"), ("facebook", "Facebook"), ("fb.", "Facebook"),
           ("wa.me", "WhatsApp"), ("whatsapp", "WhatsApp"), ("t.me", "Telegram"), ("youtube", "YouTube"),
           ("linkedin", "LinkedIn"), ("bing", "Bing"), ("x.com", "X / Twitter"), ("t.co", "X / Twitter")]

tracking = Blueprint("tracking", __name__)


def _source():
    """Where this visit came from: ?utm_source=… first, then the page that linked here."""
    utm = (request.args.get("utm_source") or "").strip()[:40]
    if utm:
        return utm.capitalize()
    host = (urlparse(request.referrer or "").hostname or "").lower()
    if not host or host == (request.host or "").split(":")[0].lower():
        return "Direct"
    for key, name in SOURCES:
        if key in host:
            return name
    return host.removeprefix("www.")[:40]


def _is_trackable():
    if request.method != "GET" or request.endpoint in (None, "static") or request.blueprint in ("admin", "tracking"):
        return False
    if request.endpoint in current_app.config.get("UNTRACKED_ENDPOINTS", ()):
        return False
    if request.headers.get("Purpose") == "prefetch" or request.headers.get("Sec-Purpose", "").startswith("prefetch"):
        return False
    return not BOT_RE.search(request.user_agent.string or "")


def _visitor(create):
    vid = request.cookies.get(COOKIE_NAME, "")
    v = db.session.get(Visitor, vid) if re.fullmatch(r"[0-9a-f]{32}", vid or "") else None
    if v is None and create:
        v = Visitor(id=secrets.token_hex(16), device="mobile" if MOBILE_RE.search(request.user_agent.string or "") else "desktop",
                    source=_source())
        db.session.add(v)
        g.set_vid = v.id
    return v


def _current_visit(v, now):
    """The visitor's visit that is still going (last activity < 30 min ago), or None."""
    last = Visit.query.filter_by(visitor_id=v.id).order_by(Visit.id.desc()).first()
    if last and now - last.last_seen <= timedelta(minutes=VISIT_GAP_MINUTES):
        return last
    return None


def track_page():
    """before_request: count this page view."""
    if not _is_trackable():
        return
    try:
        now = utcnow()
        v = _visitor(create=True)
        if current_user.is_authenticated:
            v.user_id = current_user.id
            v.is_owner = v.is_owner or current_user.is_admin
        v.last_seen = now
        visit = _current_visit(v, now)
        if visit is None:
            db.session.add(Visit(visitor_id=v.id, started_at=now, last_seen=now, source=_source(),
                                 user_id=current_user.id if current_user.is_authenticated else None))
        else:
            visit.pages += 1
            visit.last_seen = now
            if current_user.is_authenticated:
                visit.user_id = current_user.id
        db.session.commit()
    except Exception:                          # statistics must never break a page
        db.session.rollback()
        current_app.logger.exception("visitor tracking failed")


def set_cookie(response):
    """after_request: give a new browser its visitor ID cookie."""
    vid = g.pop("set_vid", None)
    if vid:
        response.set_cookie(COOKIE_NAME, vid, max_age=COOKIE_DAYS * 86400, httponly=True, samesite="Lax",
                            secure=current_app.config.get("SESSION_COOKIE_SECURE", False))
    return response


@tracking.route("/t/beat", methods=["POST"])
def beat():
    """track.js: "this page is open and in use" — adds up to 30 s of time on site."""
    v = _visitor(create=False)
    if v is None or BOT_RE.search(request.user_agent.string or ""):
        return jsonify(ok=False), 200
    data = request.get_json(silent=True) or {}
    secs = data.get("s")
    if not isinstance(secs, (int, float)) or secs <= 0:
        return jsonify(ok=False), 200
    now = utcnow()
    visit = _current_visit(v, now)
    if visit is None:                          # came back after a long break without opening a new page
        visit = Visit(visitor_id=v.id, started_at=now, last_seen=now, pages=0, source="Direct",
                      user_id=current_user.id if current_user.is_authenticated else None)
        db.session.add(visit)
    # one ping can never add more than the time since the last activity (stops a script inflating numbers)
    gap = (now - visit.last_seen).total_seconds() if visit.id else BEAT_SECONDS
    visit.seconds_active += int(min(secs, BEAT_SECONDS + 5, max(gap, 1) + 2))
    visit.last_seen = v.last_seen = now
    db.session.commit()
    return jsonify(ok=True)


def link_visitor(user):
    """Called on login: this browser (and its current visit) now belongs to this member."""
    try:
        v = _visitor(create=False)
        if v is None:
            return
        v.user_id = user.id
        v.is_owner = v.is_owner or user.is_admin
        visit = _current_visit(v, utcnow())
        if visit:
            visit.user_id = user.id
        db.session.commit()
    except Exception:
        db.session.rollback()


def claim_guest_puzzle(user):
    """Called on login/sign-up: a puzzle solved as a guest in the last 10 minutes is saved to this account."""
    from routes_public import GUEST_CLAIM_MINUTES, _score_row, add_game_to_row
    result = session.pop("guest_result", None)
    session.pop("guest_game", None)
    if not result or time.time() - result.get("at", 0) > GUEST_CLAIM_MINUTES * 60 or user.is_blocked:
        return
    row = _score_row(user.id)
    add_game_to_row(row, result["score"], result["total"], result["moves"], result["seconds"])
    db.session.commit()
    flash(f"Your puzzle score ({result['score']} points) was saved to the leaderboard.", "success")
