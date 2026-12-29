"""Public pages (open to everyone unless REQUIRE_LOGIN=1)."""
import json
import random
import secrets
import time
from collections import Counter, defaultdict
from datetime import date

from markupsafe import escape
from flask import Blueprint, abort, jsonify, render_template, request, session, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

import site_settings
from models import Photo, PuzzleScore, Trip, User, db, utcnow

public = Blueprint("public", __name__)


@public.route("/")
def home():
    """Home page: the newest photos for the "Recent Work" slider."""
    photos = (Photo.query.order_by(Photo.created_at.desc(), Photo.id.desc())
              .limit(site_settings.RECENT_PHOTOS_COUNT).all())
    return render_template("public/home.html", photos=photos)


@public.route("/categories")
def categories():
    """Categories page: one tile per category with its newest photo as cover + photo count."""
    counts = dict(db.session.query(Photo.category, db.func.count(Photo.id))
                  .group_by(Photo.category).all())
    data = []
    for name in site_settings.CATEGORIES:
        cover = (Photo.query.filter_by(category=name)
                 .order_by(Photo.created_at.desc(), Photo.id.desc()).first())
        data.append({"name": name, "photo": cover, "count": counts.get(name, 0)})
    return render_template("public/categories.html", categories=data)


@public.route("/categories/<name>")
def category_detail(name):
    """All photos in one category, newest capture date first. Unknown names → 404."""
    match = next((c for c in site_settings.CATEGORIES if c.lower() == name.lower()), None)
    if not match:
        abort(404)
    photos = (Photo.query.filter_by(category=match)
              .order_by(Photo.capture_date.desc().nullslast(), Photo.id.desc()).all())
    # filter chips: which states appear in this category, and how many photos each
    state_options = Counter(p.state for p in photos if p.state).most_common()
    return render_template("public/category_detail.html", category_name=match, photos=photos,
                           filter_options=state_options)


@public.route("/locations")
def locations():
    """Interactive 'atlas': India map + side panel.
    All photos are sent once, grouped by state, so clicking a state shows its photos
    instantly (no page reload). ?state=X opens the page with that state already selected,
    so links like /locations?state=Maharashtra still work."""
    state = request.args.get("state", "").strip()
    if state and state not in site_settings.STATES:
        abort(404)

    photos = Photo.query.order_by(Photo.capture_date.desc().nullslast(), Photo.id.desc()).all()
    groups = defaultdict(list)
    for p in photos:
        if p.state:
            groups[p.state].append(p)

    # states with photos, most photos first (for the side panel list)
    states = sorted(groups, key=lambda st: (-len(groups[st]), st))

    # small summary per state for the map: count, categories and 3 preview thumbnails
    summary = {}
    for st in states:
        ps = groups[st]
        preview = sorted(ps, key=lambda p: p.category == "Abstract")[:3]   # prefer non-abstract shots
        summary[st] = {
            "count": len(ps),
            "categories": [c for c in site_settings.CATEGORIES if any(p.category == c for p in ps)],
            "thumbs": [url_for("static", filename="uploads/thumbs/" + p.thumb_filename) for p in preview],
        }

    return render_template("public/locations.html", selected=state, states=states, groups=groups,
                           summary=summary, total=len(photos))


@public.route("/trips")
def trips():
    """Trips page: upcoming/ongoing (soonest first), then completed (most recent first)."""
    all_trips = Trip.query.all()
    far_future, far_past = date.max, date.min
    upcoming = sorted((t for t in all_trips if t.status != "Completed"),
                      key=lambda t: t.start_date or far_future)
    completed = sorted((t for t in all_trips if t.status == "Completed"),
                       key=lambda t: t.start_date or far_past, reverse=True)
    return render_template("public/trips.html", upcoming=upcoming, completed=completed)


@public.route("/photo/<int:photo_id>")
def photo_page(photo_id):
    """A page for ONE photo, with its own link to share (WhatsApp/Instagram show the photo as a preview)."""
    photo = db.get_or_404(Photo, photo_id)
    more = (Photo.query.filter(Photo.category == photo.category, Photo.id != photo.id)
            .order_by(Photo.created_at.desc(), Photo.id.desc()).limit(6).all())
    return render_template("public/photo.html", photo=photo, more=more)


@public.route("/robots.txt")
def robots():
    """Tells search engines what they may look at. Admin and account pages are kept out."""
    lines = ["User-agent: *", "Disallow: /admin", "Disallow: /login", "Disallow: /register", "Disallow: /forgot",
             "Disallow: /reset", "Disallow: /t/", "Disallow: /gear/", ""]
    # ✏️ AI training robots: asked not to collect the photos (Terms § 3)
    for bot in ("GPTBot", "CCBot", "Google-Extended", "ClaudeBot", "anthropic-ai", "PerplexityBot", "Bytespider"):
        lines += [f"User-agent: {bot}", "Disallow: /", ""]
    lines.append(f"Sitemap: {url_for('public.sitemap', _external=True)}")
    return "\n".join(lines) + "\n", 200, {"Content-Type": "text/plain; charset=utf-8"}


@public.route("/sitemap.xml")
def sitemap():
    """List of public pages for Google. Each photo page is included."""
    pages = [url_for(e, _external=True) for e in ("public.home", "public.categories", "public.locations",
                                                 "public.trips", "public.puzzle", "public.about",
                                                 "shop.shop_page", "public.terms", "public.privacy")]
    pages += [url_for("public.category_detail", name=c, _external=True) for c in site_settings.CATEGORIES]
    pages += [url_for("public.photo_page", photo_id=pid, _external=True)
              for (pid,) in db.session.query(Photo.id).order_by(Photo.id).all()]
    body = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    body += [f"<url><loc>{escape(u)}</loc></url>" for u in pages]
    body.append("</urlset>")
    return "\n".join(body), 200, {"Content-Type": "application/xml; charset=utf-8"}


@public.route("/terms")
def terms():
    """Terms of use (copyright, permitted use, licensing, accounts). Text: templates/public/terms.html"""
    return render_template("public/terms.html")


@public.route("/privacy")
def privacy():
    """Privacy policy (what is collected and why). Text: templates/public/privacy.html"""
    return render_template("public/privacy.html")


@public.route("/about")
def about():
    """About page. Also passes the list of cameras found in your photos."""
    cameras = [c for (c,) in db.session.query(Photo.camera).distinct().all() if c]
    return render_template("public/about.html", photo_count=Photo.query.count(),
                           cameras=sorted(cameras))


@public.route("/puzzle")
def puzzle():
    """Puzzle page: every photo can be chosen as the puzzle image. The leaderboard sits below."""
    photos = Photo.query.order_by(Photo.id.desc()).all()
    return render_template("public/puzzle.html", photos=photos, **leaderboard_data())


# ================= PUZZLE LEADERBOARD =================
# How a game is kept honest:
#   1. "Shuffle & play" asks the server for the shuffled order (puzzle_start) and the server remembers it.
#   2. Every swap is recorded in the browser.
#   3. On solving, the browser sends the list of swaps (puzzle_finish). The server replays them
#      on its own copy, checks the photo really is solved, and times the game with its own clock.
# So nobody can send a made-up score.

PUZZLE_SIZES = {3: "Easy", 5: "Medium", 8: "Hard"}   # ✏️ must match the size buttons in puzzle.html
LEADERBOARD_SIZE = 10                                # ✏️ how many players are shown


def puzzle_score(pieces, moves, fewest, seconds):
    """✏️ SCORING. Bigger puzzles are worth more.
         accuracy points = pieces × 10 × (fewest possible moves ÷ your moves)
         time bonus      = pieces × 10 − seconds taken   (never below 0)
       Easy (9) is worth up to 180, Medium (25) up to 500, Hard (64) up to 1280."""
    base = pieces * 10
    accuracy = base * (fewest / moves if moves else 1)
    bonus = max(0, base - seconds)
    return round(accuracy + bonus)


def _shuffled(total):
    """A random order that isn't already nearly solved (same rule the game used before)."""
    while True:
        order = list(range(total))
        random.shuffle(order)
        if sum(1 for slot, piece in enumerate(order) if slot == piece) <= max(1, total // 8):
            return order


def _fewest_swaps(order):
    """The smallest number of swaps that could solve this order (= pieces − cycles)."""
    seen, cycles = [False] * len(order), 0
    for i in range(len(order)):
        if not seen[i]:
            cycles += 1
            j = i
            while not seen[j]:
                seen[j] = True
                j = order[j]
    return len(order) - cycles


def _score_row(user_id):
    """This user's single leaderboard row (created the first time they play)."""
    row = PuzzleScore.query.filter_by(user_id=user_id).first()
    if row is None:
        row = PuzzleScore(user_id=user_id)
        db.session.add(row)
        try:
            db.session.flush()
        except IntegrityError:                 # created a moment ago by another tab
            db.session.rollback()
            row = PuzzleScore.query.filter_by(user_id=user_id).first()
    return row


def leaderboard_data():
    """Top players + where the logged-in user stands. Used by the page and after each solved game."""
    base = (PuzzleScore.query.join(User)
            .filter(PuzzleScore.games_played > 0, User.is_blocked.is_(False)))
    top = (base.order_by(PuzzleScore.best_score.desc(), PuzzleScore.best_seconds.asc(),
                         PuzzleScore.last_played_at.asc())
           .limit(LEADERBOARD_SIZE).all())
    me, my_rank = None, None
    if current_user.is_authenticated:
        me = base.filter(PuzzleScore.user_id == current_user.id).first()
        if me:
            ahead = base.filter((PuzzleScore.best_score > me.best_score) |
                                ((PuzzleScore.best_score == me.best_score) &
                                 (PuzzleScore.best_seconds < me.best_seconds)))
            my_rank = ahead.count() + 1
    return {"leaders": top, "my_score": me, "my_rank": my_rank, "size_names": PUZZLE_SIZES}


@public.route("/puzzle/start", methods=["POST"])
def puzzle_start():
    """Deal a new shuffled board and remember it (one game at a time).
    Members: kept on their leaderboard row.  Guests: kept in their (signed) session cookie."""
    data = request.get_json(silent=True) or {}
    n = data.get("n")
    if n not in PUZZLE_SIZES or not db.session.get(Photo, data.get("photo_id") or 0):
        return jsonify(ok=False, error="bad_request"), 400
    order = _shuffled(n * n)
    token = secrets.token_hex(16)
    if current_user.is_authenticated:
        row = _score_row(current_user.id)
        row.active_token, row.active_n = token, n
        row.active_order, row.active_started = json.dumps(order), time.time()
        db.session.commit()
    else:
        session["guest_game"] = {"token": token, "n": n, "order": order, "started": time.time()}
    return jsonify(ok=True, token=token, order=order)


def check_solution(order, n, swaps):
    """Replay the swaps on the server's copy of the board. Returns True if they really solve it."""
    board, total = list(order), n * n
    if not isinstance(swaps, list) or len(swaps) > 5000:
        return False
    for pair in swaps:
        if (not isinstance(pair, list) or len(pair) != 2
                or not all(isinstance(x, int) and 0 <= x < total for x in pair) or pair[0] == pair[1]):
            return False
        a, b = pair
        board[a], board[b] = board[b], board[a]
    return board == list(range(total))


def add_game_to_row(row, score, total, moves, seconds):
    """Count one solved game on a member's leaderboard row. Returns True if it's a new best."""
    row.games_played += 1
    row.total_score += score
    row.last_played_at = utcnow()
    new_best = score > row.best_score
    if new_best:
        row.best_score, row.best_pieces = score, total
        row.best_moves, row.best_seconds = moves, seconds
    return new_best


GUEST_CLAIM_MINUTES = 10   # ✏️ a guest who logs in within this many minutes of solving keeps that score


@public.route("/puzzle/finish", methods=["POST"])
def puzzle_finish():
    """Check a solved game and score it.
    Members: their ONE leaderboard row is updated.
    Guests: the score is shown but not saved, unless they log in / sign up within 10 minutes."""
    data = request.get_json(silent=True) or {}
    if current_user.is_authenticated:
        row = PuzzleScore.query.filter_by(user_id=current_user.id).first()
        if row is None or not row.active_token or data.get("token") != row.active_token:
            return jsonify(ok=False, error="unknown_game"), 400
        n, order, started = row.active_n, json.loads(row.active_order), row.active_started
        row.active_token = row.active_order = row.active_n = row.active_started = None   # a game counts once
    else:
        game = session.pop("guest_game", None)                                         # a game counts once
        if not game or data.get("token") != game.get("token"):
            return jsonify(ok=False, error="unknown_game"), 400
        n, order, started = game["n"], game["order"], game["started"]

    seconds = max(1, round(time.time() - started))
    swaps = data.get("swaps")
    if not check_solution(order, n, swaps):
        db.session.commit()
        return jsonify(ok=False, error="not_solved"), 400

    total, moves = n * n, len(swaps)
    score = puzzle_score(total, moves, _fewest_swaps(order), seconds)

    if not current_user.is_authenticated:
        # remembered for a few minutes so logging in right now can still save it (tracking.claim_guest_puzzle)
        session["guest_result"] = {"score": score, "total": total, "moves": moves,
                                   "seconds": seconds, "at": time.time()}
        return jsonify(ok=True, guest=True, score=score, seconds=seconds, moves=moves,
                       login_url=url_for("auth.login", next=url_for("public.puzzle") + "#leaderboard"),
                       register_url=url_for("auth.register"), minutes=GUEST_CLAIM_MINUTES)

    new_best = add_game_to_row(row, score, total, moves, seconds)
    db.session.commit()

    board_info = leaderboard_data()
    return jsonify(ok=True, score=score, best=row.best_score, new_best=new_best,
                   first_game=row.games_played == 1, rank=board_info["my_rank"],
                   games=row.games_played, seconds=seconds, moves=moves,
                   html=render_template("public/_leaderboard.html", **board_info))
