"""Login (password or Google), register, logout, the idle "ping" + the admin_required helper."""
import hashlib
import re
import secrets
import time
from datetime import timedelta
from functools import wraps
from urllib.parse import urlparse

from authlib.integrations.flask_client import OAuth
from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from flask_login import current_user, login_required, login_user, logout_user

import alerts
from models import Photo, User, db, utcnow
from tracking import claim_guest_puzzle, link_visitor

auth = Blueprint("auth", __name__)

# ✏️ Username rule: 3–30 letters, numbers, _ or .  (also used by create-admin)
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# "Sign in with Google" (set up in init_google, called from app.py)
oauth = OAuth()


def init_google(app):
    """Switch on Google sign-in when GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are set."""
    oauth.init_app(app)
    if google_enabled(app):
        oauth.register(
            name="google",
            client_id=app.config["GOOGLE_CLIENT_ID"],
            client_secret=app.config["GOOGLE_CLIENT_SECRET"],
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )


def google_enabled(app=None):
    cfg = (app or current_app).config
    return bool(cfg.get("GOOGLE_CLIENT_ID") and cfg.get("GOOGLE_CLIENT_SECRET"))


def start_visit(user, remember=False):
    """Everything that happens on a successful login (password, Google or new sign-up).

    remember=True keeps a visitor logged in for 30 days (REMEMBER_COOKIE_DURATION in config.py).
    The admin is never remembered: the admin is logged out after IDLE_TIMEOUT_MINUTES instead.
    """
    user.failed_logins = 0
    user.locked_until = None
    user.last_login_at = utcnow()
    user.login_count = (user.login_count or 0) + 1
    db.session.commit()
    login_user(user, remember=bool(remember) and not user.is_admin)
    session["last_seen"] = time.time()
    claim_guest_puzzle(user)          # a puzzle solved just before logging in gets saved now
    link_visitor(user)                # visitor statistics: this browser now belongs to this member


def _wall_photos():
    """Newest photos for the 'contact sheet' wall behind the login and sign-up forms."""
    return Photo.query.order_by(Photo.created_at.desc(), Photo.id.desc()).limit(24).all()


def admin_required(view):
    """Use on any page only the admin may open."""
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapper


def _safe_next(target):
    """Only allow redirects back to pages on this site."""
    if target and not urlparse(target).netloc and target.startswith("/"):
        return target
    return None


@auth.route("/login", methods=["GET", "POST"])
def login():
    """Log in with username OR email. Wrong passwords are counted; too many → locked for a few minutes (see config.py)."""
    if current_user.is_authenticated:
        return redirect(url_for("public.home"))

    if request.method == "POST":
        identifier = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier.lower())
        ).first() or User.query.filter(db.func.lower(User.username) == identifier.lower()).first()   # "Mira" finds "mira"

        cfg = current_app.config
        if user and user.locked_until and user.locked_until > utcnow():
            flash("Too many wrong attempts. Try again in a few minutes.", "error")
        elif user and user.is_blocked:
            flash("This account has been blocked by the site owner.", "error")
        elif user and user.check_password(password):
            start_visit(user, remember=request.form.get("remember"))
            return redirect(_safe_next(request.args.get("next")) or url_for("public.home"))
        else:
            if user:
                user.failed_logins += 1
                if user.failed_logins >= cfg["MAX_FAILED_LOGINS"]:
                    user.locked_until = utcnow() + timedelta(minutes=cfg["LOCKOUT_MINUTES"])
                    user.failed_logins = 0
                db.session.commit()
            flash("Wrong username or password.", "error")

    return render_template("auth/login.html", wall_photos=_wall_photos(),
                           username=request.form.get("username", "") if request.method == "POST" else "")


@auth.route("/register", methods=["GET", "POST"])
def register():
    """Sign-up form. Creates a VIEWER account (never an admin) and logs them straight in."""
    if not current_app.config["ALLOW_REGISTRATION"]:
        abort(404)
    if current_user.is_authenticated:
        return redirect(url_for("public.home"))

    form = {"username": "", "email": ""}
    if request.method == "POST" and request.form.get("website"):     # hidden trap field: only bots fill it in
        return redirect(url_for("public.home"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        form = {"username": username, "email": email}

        errors = []
        if not USERNAME_RE.match(username):
            errors.append("Username must be 3–30 characters: letters, numbers, _ or .")
        if not EMAIL_RE.match(email):
            errors.append("Please enter a valid email address.")
        if len(password) < 8:            # ✏️ minimum password length
            errors.append("Password must be at least 8 characters.")
        if password != confirm:
            errors.append("The two passwords don't match.")
        if User.query.filter(db.func.lower(User.username) == username.lower()).first():   # Mira = mira
            errors.append("That username is taken.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with that email already exists.")

        if errors:
            for e in errors:
                flash(e, "error")
        else:
            user = User(username=username, email=email, is_admin=False)
            user.set_password(password)
            db.session.add(user)
            start_visit(user, remember=True)
            flash(f"Welcome, {username}!", "success")
            return redirect(url_for("public.home"))

    return render_template("auth/register.html", form=form, wall_photos=_wall_photos())


@auth.route("/logout", methods=["POST"])
@login_required
def logout():
    """Log out. Uses POST (a button, not a link) so other sites can't log you out."""
    logout_user()
    session.pop("last_seen", None)
    flash("You've been logged out.", "success")
    return redirect(url_for("auth.login"))


# ---------- Sign in with Google ----------

def _username_from(email, name):
    """Make a valid, unused username for a new Google user, e.g. 'asha' or 'asha2'."""
    base = re.sub(r"[^A-Za-z0-9_.]", "", (email.split("@")[0] if email else "") or name or "")[:26]
    if len(base) < 3:
        base = (base + "user")[:26]
    candidate, n = base, 1
    while User.query.filter(db.func.lower(User.username) == candidate.lower()).first():
        n += 1
        candidate = f"{base}{n}"
    return candidate


@auth.route("/login/google")
def google_login():
    """Step 1: send the visitor to Google's sign-in page."""
    if not google_enabled():
        abort(404)
    session["after_login"] = _safe_next(request.args.get("next"))
    try:
        return oauth.google.authorize_redirect(url_for("auth.google_callback", _external=True))
    except Exception:                       # Google unreachable (no internet, firewall…)
        current_app.logger.exception("Google sign-in could not start")
        flash("Google sign-in isn't available right now. Please use your username and password.", "error")
        return redirect(url_for("auth.login"))


@auth.route("/login/google/callback")
def google_callback():
    """Step 2: Google sends them back here. Find their account (or create a viewer account) and log in."""
    if not google_enabled():
        abort(404)
    try:
        token = oauth.google.authorize_access_token()
    except Exception:                       # cancelled on Google's page, expired, or Google unreachable
        flash("Google sign-in was cancelled or failed. Please try again.", "error")
        return redirect(url_for("auth.login"))

    info = token.get("userinfo") or {}
    google_id = info.get("sub")
    email = (info.get("email") or "").strip().lower()
    if not google_id or not email or not info.get("email_verified"):
        flash("Google didn't share a verified email address, so we couldn't sign you in.", "error")
        return redirect(url_for("auth.login"))

    # 1) already linked  2) same email as an existing account → link it  3) brand new → viewer account
    user = User.query.filter_by(google_sub=google_id).first()
    if user is None:
        user = User.query.filter_by(email=email).first()
        if user is not None:
            user.google_sub = google_id
    if user is None:
        if not current_app.config["ALLOW_REGISTRATION"]:
            flash("There's no account for that Google email, and sign-up is closed.", "error")
            return redirect(url_for("auth.login"))
        user = User(username=_username_from(email, info.get("name")), email=email,
                    google_sub=google_id, is_admin=False)
        # Google users never type a password here; give them a long random one nobody knows.
        user.set_password(secrets.token_urlsafe(32))
        db.session.add(user)
        flash(f"Welcome, {user.username}!", "success")

    if user.is_blocked:
        db.session.commit()
        flash("This account has been blocked by the site owner.", "error")
        return redirect(url_for("auth.login"))

    start_visit(user, remember=True)     # Google sign-ins stay logged in for 30 days (not the admin)
    return redirect(session.pop("after_login", None) or url_for("public.home"))


# ---------- inactivity logout ----------

# ---------- forgot password (approved by the admin) ----------
#   1. /forgot: the visitor types their username or email. The same answer is shown whether or not
#      the account exists (so nobody can use this page to find out who has an account).
#   2. You see "Reset requested" at Admin › Accounts and press "Create reset link" (valid 24 hours).
#   3. You send that link to them (WhatsApp, email, Instagram). They open it and choose a new password.
#   The admin's own password is never reset here: use  flask --app app create-admin  on the server.
RESET_HOURS = 24
FORGOT_PER_HOUR = 3


def reset_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


@auth.route("/forgot", methods=["GET", "POST"])
def forgot():
    if current_user.is_authenticated:
        return redirect(url_for("public.home"))
    sent = False
    if request.method == "POST":
        sent = True
        recent = [t for t in session.get("forgot_times", []) if time.time() - t < 3600]
        who = (request.form.get("who") or "").strip().lower()[:120]
        if not request.form.get("website") and who and len(recent) < FORGOT_PER_HOUR:
            session["forgot_times"] = recent + [time.time()]
            user = User.query.filter((db.func.lower(User.username) == who) | (User.email == who)).first()
            if user and not user.is_admin and not user.is_blocked:
                user.reset_requested_at = utcnow()
                db.session.commit()
                alerts.notify(f"🔑 {user.username} asked for a password reset.\n"
                              f"Create their link: {url_for('admin.users', _external=True)}")
    return render_template("auth/forgot.html", sent=sent)


@auth.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    user = User.query.filter_by(reset_token_hash=reset_hash(token)).first() if len(token) < 100 else None
    if user is None or user.is_admin or not user.reset_expires_at or user.reset_expires_at < utcnow():
        return render_template("auth/reset.html", invalid=True), 404
    error = None
    if request.method == "POST":
        pw, pw2 = request.form.get("password") or "", request.form.get("password2") or ""
        if len(pw) < 8:
            error = "Use at least 8 characters."
        elif pw != pw2:
            error = "The two passwords don't match."
        else:
            user.set_password(pw)
            user.reset_token_hash = user.reset_expires_at = user.reset_requested_at = None
            user.failed_logins, user.locked_until = 0, None
            db.session.commit()
            flash("Password changed. Log in with your new password.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", invalid=False, username=user.username, error=error)


@auth.route("/ping")
def ping():
    """Called by static/js/idle.js while you're moving the mouse, typing or touching the screen,
    so reading a page or playing the puzzle counts as being active."""
    if not current_user.is_authenticated:
        return jsonify(ok=False), 401
    return jsonify(ok=True)
