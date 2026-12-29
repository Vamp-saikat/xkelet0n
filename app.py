"""
xkelet0n photography site — main entry point.

Run locally:   flask --app app run --debug
Create admin:  flask --app app create-admin
"""
import getpass
import os
import time

import click
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import LoginManager, current_user, logout_user
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy import inspect, text

import site_settings
from config import Config
from models import Feedback, LicenseRequest, SiteSetting, User, db
from routes_admin import admin
from routes_auth import USERNAME_RE, auth, google_enabled, init_google
from routes_public import public
from routes_social import social
from routes_shop import shop
import tracking

# Pages that work without logging in (even when REQUIRE_LOGIN is on)
OPEN_ENDPOINTS = {"auth.login", "auth.register", "auth.google_login",
                  "auth.google_callback", "auth.ping", "static",
                  "public.terms", "public.privacy",      # the legal pages are always readable
                  "auth.forgot", "auth.reset_password", "public.robots", "public.sitemap", "tracking.beat"}

# Pages called by JavaScript: they answer with JSON instead of redirecting to the login page
JSON_ENDPOINTS = {"auth.ping", "public.puzzle_start", "public.puzzle_finish",
                  "social.photo_social", "social.toggle_like", "social.add_comment",
                  "social.delete_comment", "social.send_feedback", "shop.send_request",
                  "tracking.beat"}


def upgrade_database():
    """Add columns that newer versions of the site need to an older database (safe to run every start)."""
    columns = {c["name"] for c in inspect(db.engine).get_columns("user")}
    with db.engine.begin() as conn:
        photo_cols = {c["name"] for c in inspect(db.engine).get_columns("photo")}
        if "views" not in photo_cols:
            conn.execute(text("ALTER TABLE photo ADD COLUMN views INTEGER NOT NULL DEFAULT 0"))
        for col, kind in (("reset_requested_at", "DATETIME"), ("reset_token_hash", "VARCHAR(64)"),
                          ("reset_expires_at", "DATETIME")):
            if col not in columns:
                conn.execute(text(f'ALTER TABLE "user" ADD COLUMN {col} {kind}'))
        if "google_sub" not in columns:
            conn.execute(text('ALTER TABLE "user" ADD COLUMN google_sub VARCHAR(64)'))
            conn.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS ix_user_google_sub ON "user" (google_sub)'))


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    CSRFProtect(app)

    login_manager = LoginManager(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to continue."
    login_manager.login_message_category = "info"

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    app.register_blueprint(public)
    app.register_blueprint(auth)
    app.register_blueprint(admin)
    app.register_blueprint(social)
    app.register_blueprint(shop)
    app.register_blueprint(tracking.tracking)

    # ---- always serve the newest CSS / JS after an update ----
    # Nginx tells browsers to keep files from /static/ for 30 days. Each link to a style, script or
    # site image gets ?v=<time the file last changed>, so a changed file has a new address and
    # browsers download it at once, while unchanged files still come from the browser's cache.
    @app.url_defaults
    def static_file_version(endpoint, values):
        name = values.get("filename") if endpoint == "static" else None
        if name and name.startswith(("css/", "js/", "vendor/", "images/")) and "v" not in values:
            try:
                values["v"] = int(os.stat(os.path.join(app.static_folder, name)).st_mtime)
            except OSError:
                pass
    init_google(app)

    with app.app_context():
        db.create_all()          # creates any missing tables (e.g. the puzzle leaderboard)
        upgrade_database()       # adds any missing columns to existing tables

    # ---- log the ADMIN out after IDLE_TIMEOUT_MINUTES with no activity (config.py) ----
    # Every page request counts as activity, and so does static/js/idle.js pinging /ping
    # while you move the mouse, type or touch the screen.
    @app.before_request
    def idle_logout():
        minutes = app.config["IDLE_TIMEOUT_MINUTES"]
        if (not minutes or request.endpoint == "static" or not current_user.is_authenticated
                or not current_user.is_admin):          # only the admin is logged out when idle
            return None
        now = time.time()
        last = session.get("last_seen")
        if last is not None and now - last > minutes * 60:
            logout_user()
            session.pop("last_seen", None)
            if request.endpoint in JSON_ENDPOINTS:
                return jsonify(ok=False, error="logged_out"), 401
            flash(f"You were logged out after {minutes:g} minutes of inactivity.", "info")
            if request.method == "GET":
                return redirect(request.full_path.rstrip("?"))   # → login page, then straight back here
            return redirect(url_for("auth.login"))
        if last is None or now - last > 15:      # don't rewrite the cookie on every single request
            session["last_seen"] = now
        return None

    # ---- everyone must log in before seeing the site ----
    @app.before_request
    def require_login():
        if not app.config["REQUIRE_LOGIN"] or current_user.is_authenticated:
            return None
        if request.endpoint in OPEN_ENDPOINTS or request.endpoint is None:
            return None
        if request.endpoint in JSON_ENDPOINTS:
            return jsonify(ok=False, error="logged_out"), 401
        return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))

    # ---- visitor statistics (tracking.py): count page views, set the visitor cookie ----
    app.before_request(tracking.track_page)
    app.after_request(tracking.set_cookie)

    # ---- values available in every template ----
    @app.context_processor
    def inject_settings():
        unread = new_orders = 0
        if current_user.is_authenticated and current_user.is_admin:
            unread = Feedback.query.filter_by(is_read=False).count()
            new_orders = LicenseRequest.query.filter_by(status="New").count()
        return {"unread_messages": unread, "new_orders": new_orders,
                "inbox_new": unread + new_orders,           # red number on the Inbox icon / tab
                "shop_buy_enabled": SiteSetting.get_bool("shop_buy_enabled"),
                # the Shop icon shows if either section is on (the admin always sees it)
                "shop_visible": (SiteSetting.get_bool("shop_buy_enabled") or SiteSetting.get_bool("shop_gear_enabled")
                                 or (current_user.is_authenticated and current_user.is_admin)),
                "site": site_settings,
                "allow_registration": app.config["ALLOW_REGISTRATION"],
                "require_login": app.config["REQUIRE_LOGIN"],
                "google_enabled": google_enabled(app),
                "idle_minutes": app.config["IDLE_TIMEOUT_MINUTES"]}

    @app.template_filter("nice_date")
    def nice_date(value):
        return value.strftime("%d %b %Y") if value else ""

    # ---- basic security headers ----
    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # ---- error pages ----
    @app.errorhandler(403)
    def forbidden(_):
        return render_template("errors/error.html", code=403,
                               message="Only the site owner can open this page."), 403

    @app.errorhandler(404)
    def not_found(_):
        return render_template("errors/error.html", code=404,
                               message="That page doesn't exist."), 404

    @app.errorhandler(413)
    def too_large(_):
        return render_template("errors/error.html", code=413,
                               message="That file is too large (max 40 MB)."), 413

    @app.errorhandler(CSRFError)
    def csrf_error(_):
        return render_template("errors/error.html", code=400,
                               message="Your form expired. Go back, refresh the page and try again."), 400

    # ---- command: flask --app app stamp-copyright ----
    @app.cli.command("stamp-copyright")
    def stamp_copyright_command():
        """Write the copyright notice into every photo already on the site (run once after updating).
        Usage: flask --app app stamp-copyright"""
        import image_tools
        done = 0
        for sub in ("photos", "thumbs", "gear"):
            folder = os.path.join(app.config["UPLOAD_DIR"], sub)
            if not os.path.isdir(folder):
                continue
            for name in os.listdir(folder):
                if name.lower().endswith((".jpg", ".jpeg")):
                    image_tools.stamp_copyright(os.path.join(folder, name))
                    done += 1
        click.echo(f"Copyright notice written into {done} image files.")

    # ---- command: flask --app app create-admin ----
    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--email", prompt=True)
    def create_admin(username, email):
        """Create the admin account, or reset its password if it already exists."""
        if not USERNAME_RE.match(username):
            raise click.ClickException("Username: 3–30 letters, numbers, _ or .")
        password = getpass.getpass("Password (min 8 chars): ")
        if len(password) < 8 or password != getpass.getpass("Repeat password: "):
            raise click.ClickException("Passwords must match and be at least 8 characters.")
        # find the account by username OR email, so re-running this resets that account
        user = User.query.filter(
            (User.username == username) | (User.email == email.strip().lower())
        ).first()
        if user is not None and user.username != username:
            click.echo(f"That email belongs to '{user.username}' — resetting that account's password.")
        if user is None:
            user = User(username=username, email=email.strip().lower())
            db.session.add(user)
        user.is_admin = True
        user.is_blocked = False
        user.set_password(password)
        db.session.commit()
        click.echo(f"Admin '{user.username}' is ready. Log in at /login with that username.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run()
