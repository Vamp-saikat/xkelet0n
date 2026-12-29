"""Admin-only pages: upload photos, plan trips, manage visitors."""
import secrets
from datetime import datetime, timedelta

from flask import (Blueprint, abort, current_app, flash, redirect, session,
                   render_template, request, url_for)
from flask_login import current_user

import analytics
import image_tools
import site_settings
from sqlalchemy import func

from models import Comment, Feedback, Gear, LicenseRequest, Photo, PuzzleScore, SiteSetting, Trip, User, db, utcnow
from routes_auth import admin_required

admin = Blueprint("admin", __name__, url_prefix="/admin")


# ---------- helpers ----------

def _parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date() if value else None
    except ValueError:
        return None


def _photo_fields_from_form():
    """Read + validate the category / state / city / description / date fields."""
    category = request.form.get("category", "")
    state = request.form.get("state", "")
    if category not in site_settings.CATEGORIES:
        raise ValueError("Please choose a category.")
    if state and state not in site_settings.STATES:
        raise ValueError("Please choose a valid state.")
    return {
        "category": category,
        "state": state or None,
        "city": request.form.get("city", "").strip() or None,
        "description": request.form.get("description", "").strip(),
        "capture_date": _parse_date(request.form.get("capture_date")),
    }


def _trip_fields_from_form():
    title = request.form.get("title", "").strip()
    if not title:
        raise ValueError("Trip title is required.")
    status = request.form.get("status", "Upcoming")
    if status not in site_settings.TRIP_STATUSES:
        status = "Upcoming"
    start, end = _parse_date(request.form.get("start_date")), _parse_date(request.form.get("end_date"))
    if start and end and end < start:
        raise ValueError("End date can't be before the start date.")
    return {"title": title, "start_date": start, "end_date": end, "status": status,
            "itinerary": request.form.get("itinerary", "").strip()}


# ---------- dashboard ----------

@admin.route("/")
@admin_required
def dashboard():
    """Management Hub: upload + trip forms, and tables of all photos and trips."""
    photos = Photo.query.order_by(Photo.id.desc()).all()
    trips = Trip.query.order_by(Trip.start_date.desc().nullsfirst()).all()
    stats = {"photos": len(photos), "trips": len(trips),
             "viewers": User.query.filter_by(is_admin=False).count()}
    # The counters at the top come from visitor statistics (analytics.py / tracking.py):
    #   unique visitors = members counted by account + guests counted by browser. You are never counted.
    #   total visits    = every visit (30 min of nothing → the next page is a new visit)
    stats["visitors"] = analytics.summary()
    stats["latest_visitor"] = (User.query.filter(User.is_admin.is_(False), User.login_count > 0)
                               .order_by(User.last_login_at.desc()).first())
    stats["puzzle_players"] = PuzzleScore.query.filter(PuzzleScore.games_played > 0).count()
    return render_template("admin/dashboard.html", photos=photos, trips=trips, stats=stats,
                           nice_duration=analytics.nice_duration)


# ---------- analytics ----------

@admin.route("/analytics")
@admin_required
def analytics_page():
    """Charts: visitors per day, growth, time on site, new vs returning, devices, sources, top photos."""
    days = request.args.get("days", 30, type=int)
    return render_template("admin/analytics.html", r=analytics.report(days), ranges=analytics.RANGES,
                           summary=analytics.summary(), nice_duration=analytics.nice_duration)


# ---------- photos ----------

@admin.route("/photos/upload", methods=["POST"])
@admin_required
def upload_photo():
    """Save a new photo: check the file, resize it, read its date/camera, add it to the database."""
    file = request.files.get("image")
    if not file or not file.filename:
        flash("Choose an image to upload.", "error")
        return redirect(url_for("admin.dashboard"))
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in current_app.config["ALLOWED_EXTENSIONS"]:
        flash("Only JPG, PNG or WEBP images are allowed.", "error")
        return redirect(url_for("admin.dashboard"))
    try:
        fields = _photo_fields_from_form()
        saved = image_tools.process_upload(file, current_app.config["UPLOAD_DIR"])
    except ValueError as e:
        flash(str(e), "error")
        return redirect(url_for("admin.dashboard"))

    # if you left the date empty, use the date stored inside the photo
    fields["capture_date"] = fields["capture_date"] or saved["capture_date"]
    photo = Photo(filename=saved["filename"], thumb_filename=saved["thumb_filename"],
                  original_name=file.filename[:255], camera=saved["camera"], **fields)
    db.session.add(photo)
    db.session.commit()
    flash(f"Photo #{photo.id} published.", "success")
    return redirect(url_for("admin.dashboard"))


@admin.route("/photos/<int:photo_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_photo(photo_id):
    """Show the edit form (GET) or save the changes (POST). The image itself can't be replaced — delete and re-upload instead."""
    photo = db.get_or_404(Photo, photo_id)
    if request.method == "POST":
        try:
            for key, value in _photo_fields_from_form().items():
                setattr(photo, key, value)
        except ValueError as e:
            flash(str(e), "error")
            return redirect(url_for("admin.edit_photo", photo_id=photo.id))
        db.session.commit()
        flash(f"Photo #{photo.id} updated.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/edit_photo.html", photo=photo)


@admin.route("/photos/<int:photo_id>/delete", methods=["POST"])
@admin_required
def delete_photo(photo_id):
    """Delete the photo from the database AND its image files from static/uploads/."""
    photo = db.get_or_404(Photo, photo_id)
    image_tools.delete_files(photo, current_app.config["UPLOAD_DIR"])
    db.session.delete(photo)
    db.session.commit()
    flash(f"Photo #{photo_id} deleted.", "success")
    return redirect(url_for("admin.dashboard"))


# ---------- trips ----------

@admin.route("/trips/add", methods=["POST"])
@admin_required
def add_trip():
    """Create a trip from the "Schedule Expedition" form."""
    try:
        trip = Trip(**_trip_fields_from_form())
    except ValueError as e:
        flash(str(e), "error")
        return redirect(url_for("admin.dashboard"))
    db.session.add(trip)
    db.session.commit()
    flash(f"Trip “{trip.title}” added.", "success")
    return redirect(url_for("admin.dashboard"))


@admin.route("/trips/<int:trip_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_trip(trip_id):
    """Show the trip edit form (GET) or save the changes (POST)."""
    trip = db.get_or_404(Trip, trip_id)
    if request.method == "POST":
        try:
            for key, value in _trip_fields_from_form().items():
                setattr(trip, key, value)
        except ValueError as e:
            flash(str(e), "error")
            return redirect(url_for("admin.edit_trip", trip_id=trip.id))
        db.session.commit()
        flash(f"Trip “{trip.title}” updated.", "success")
        return redirect(url_for("admin.dashboard"))
    return render_template("admin/edit_trip.html", trip=trip)


@admin.route("/trips/<int:trip_id>/delete", methods=["POST"])
@admin_required
def delete_trip(trip_id):
    """Delete a trip."""
    trip = db.get_or_404(Trip, trip_id)
    db.session.delete(trip)
    db.session.commit()
    flash("Trip deleted.", "success")
    return redirect(url_for("admin.dashboard"))


# ---------- visitors ----------

@admin.route("/users")
@admin_required
def users():
    """List of all accounts (admin first, then password-reset requests, then newest sign-ups)."""
    all_users = User.query.order_by(User.is_admin.desc(), User.reset_requested_at.desc().nullslast(),
                                    User.created_at.desc()).all()
    return render_template("admin/users.html", users=all_users, reset_link=session.pop("reset_link", None))


@admin.route("/users/<int:user_id>/reset-link", methods=["POST"])
@admin_required
def make_reset_link(user_id):
    """Create a one-time "choose a new password" link (24 h) for a visitor. Shown once, to copy and send."""
    from routes_auth import RESET_HOURS, reset_hash
    user = db.get_or_404(User, user_id)
    if user.is_admin:
        flash("The admin password is reset on the server: flask --app app create-admin", "error")
        return redirect(url_for("admin.users"))
    token = secrets.token_urlsafe(32)
    user.reset_token_hash = reset_hash(token)
    user.reset_expires_at = utcnow() + timedelta(hours=RESET_HOURS)
    user.reset_requested_at = None
    db.session.commit()
    session["reset_link"] = {"user": user.username, "email": user.email,
                             "url": url_for("auth.reset_password", token=token, _external=True)}
    return redirect(url_for("admin.users"))


@admin.route("/users/<int:user_id>/block", methods=["POST"])
@admin_required
def toggle_block(user_id):
    """Block or unblock a viewer. Blocked viewers are logged out and can't log in."""
    user = db.get_or_404(User, user_id)
    if user.is_admin:
        abort(400)
    user.is_blocked = not user.is_blocked
    db.session.commit()
    flash(f"{user.username} {'blocked' if user.is_blocked else 'unblocked'}.", "success")
    return redirect(url_for("admin.users"))


@admin.route("/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id):
    """Delete a viewer account. The admin account can't be deleted here."""
    user = db.get_or_404(User, user_id)
    if user.is_admin or user.id == current_user.id:
        abort(400)
    db.session.delete(user)
    db.session.commit()
    flash(f"Account {user.username} deleted.", "success")
    return redirect(url_for("admin.users"))



# ---------- inbox: Contact-panel messages + latest comments ----------

@admin.route("/inbox")
@admin_required
def inbox():
    """Two tabs: Messages (Contact panel + latest comments) and Orders (Shop licence requests)."""
    tab = "orders" if request.args.get("tab") == "orders" else "messages"
    messages = Feedback.query.order_by(Feedback.created_at.desc()).all()
    comments = Comment.query.order_by(Comment.created_at.desc()).limit(50).all()
    orders = LicenseRequest.query.order_by(
        (LicenseRequest.status == "New").desc(), LicenseRequest.created_at.desc()).all()
    return render_template("admin/inbox.html", tab=tab, messages=messages, comments=comments, orders=orders,
                           unread=sum(1 for m in messages if not m.is_read),
                           statuses=LicenseRequest.STATUSES)


@admin.route("/inbox/<int:message_id>/read", methods=["POST"])
@admin_required
def toggle_read(message_id):
    message = db.get_or_404(Feedback, message_id)
    message.is_read = not message.is_read
    db.session.commit()
    return redirect(url_for("admin.inbox") + f"#msg-{message.id}")


@admin.route("/inbox/read-all", methods=["POST"])
@admin_required
def read_all():
    Feedback.query.filter_by(is_read=False).update({"is_read": True})
    db.session.commit()
    return redirect(url_for("admin.inbox"))


@admin.route("/inbox/<int:message_id>/delete", methods=["POST"])
@admin_required
def delete_message(message_id):
    db.session.delete(db.get_or_404(Feedback, message_id))
    db.session.commit()
    flash("Message deleted.", "success")
    return redirect(url_for("admin.inbox"))


@admin.route("/comments/<int:comment_id>/delete", methods=["POST"])
@admin_required
def delete_comment(comment_id):
    db.session.delete(db.get_or_404(Comment, comment_id))
    db.session.commit()
    flash("Comment deleted.", "success")
    return redirect(url_for("admin.inbox") + "#comments")



# ---------- Shop orders (licence requests) ----------

@admin.route("/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def order_status(order_id):
    order = db.get_or_404(LicenseRequest, order_id)
    status = request.form.get("status")
    if status in LicenseRequest.STATUSES:
        order.status = status
        db.session.commit()
        flash(f"{order.ref}: {status}.", "success")
    return redirect(url_for("admin.inbox", tab="orders") + f"#order-{order.id}")


@admin.route("/orders/<int:order_id>/delete", methods=["POST"])
@admin_required
def delete_order(order_id):
    order = db.get_or_404(LicenseRequest, order_id)
    db.session.delete(order)
    db.session.commit()
    flash(f"Request {order.ref} deleted.", "success")
    return redirect(url_for("admin.inbox", tab="orders"))


# ---------- Shop & gear ----------

def _gear_from_form(gear):
    """Fill a Gear from the add/edit form. Returns an error message, or None if everything is fine."""
    from routes_shop import is_amazon_link
    kind = request.form.get("kind", "")
    name = request.form.get("name", "").strip()
    url = request.form.get("amazon_url", "").strip()
    if kind not in site_settings.GEAR_KINDS:
        return "Choose what kind of gear it is."
    if not name:
        return "Give it a name."
    if not is_amazon_link(url):
        return "The link must be an Amazon India link (amazon.in, amzn.to or amzn.in)."
    gear.kind, gear.name, gear.amazon_url = kind, name[:80], url[:500]
    gear.why = request.form.get("why", "").strip()[:300]
    icon = request.form.get("icon", "")
    gear.icon = icon if icon in site_settings.GEAR_ICONS else "photo_camera"
    gear.camera_match = request.form.get("camera_match", "").strip()[:100] or None
    gear.is_visible = bool(request.form.get("is_visible"))
    file = request.files.get("image")
    if file and file.filename:
        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in current_app.config["ALLOWED_EXTENSIONS"]:
            return "Only JPG, PNG or WEBP pictures."
        try:
            new_name = image_tools.process_gear_image(file, current_app.config["UPLOAD_DIR"])
        except ValueError as e:
            return str(e)
        image_tools.delete_gear_image(gear.image_filename, current_app.config["UPLOAD_DIR"])
        gear.image_filename = new_name
    elif request.form.get("remove_image"):
        image_tools.delete_gear_image(gear.image_filename, current_app.config["UPLOAD_DIR"])
        gear.image_filename = None
    return None


def _camera_names():
    """Camera names found in your photos, offered as "match photos taken with…"."""
    rows = db.session.query(Photo.camera).filter(Photo.camera.isnot(None)).distinct().all()
    return sorted(r[0] for r in rows if r[0])


@admin.route("/shop")
@admin_required
def shop_admin():
    """Shop settings (Buy a photo on/off) + add gear + the list of gear on the Shop."""
    gear = Gear.query.order_by(Gear.sort_order, Gear.id).all()
    return render_template("admin/shop.html", gear=gear, cameras=_camera_names(),
                           buy_enabled=SiteSetting.get_bool("shop_buy_enabled"),
                           gear_enabled=SiteSetting.get_bool("shop_gear_enabled"), editing=None)


@admin.route("/shop/buy-toggle", methods=["POST"])
@admin_required
def toggle_buy():
    on = not SiteSetting.get_bool("shop_buy_enabled")
    SiteSetting.set("shop_buy_enabled", "1" if on else "0")
    db.session.commit()
    flash("“Buy a photo” is now ON: visitors can send licence requests." if on
          else "“Buy a photo” is now OFF: the Shop shows only My gear.", "success")
    return redirect(url_for("admin.shop_admin"))


@admin.route("/shop/gear-toggle", methods=["POST"])
@admin_required
def toggle_gear_section():
    on = not SiteSetting.get_bool("shop_gear_enabled")
    SiteSetting.set("shop_gear_enabled", "1" if on else "0")
    db.session.commit()
    flash("“My gear” is now ON: your gear and Amazon links show on the Shop." if on
          else "“My gear” is now OFF: it is hidden from the Shop.", "success")
    return redirect(url_for("admin.shop_admin"))


@admin.route("/gear/add", methods=["POST"])
@admin_required
def add_gear():
    gear = Gear(sort_order=(db.session.query(func.coalesce(func.max(Gear.sort_order), 0)).scalar() or 0) + 1)
    error = _gear_from_form(gear)
    if error:
        flash(error, "error")
        return redirect(url_for("admin.shop_admin"))
    db.session.add(gear)
    db.session.commit()
    flash(f"“{gear.name}” added{' — it is live on the Shop' if gear.is_visible else ' (hidden for now)'}.", "success")
    return redirect(url_for("admin.shop_admin"))


@admin.route("/gear/<int:gear_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_gear(gear_id):
    gear = db.get_or_404(Gear, gear_id)
    if request.method == "POST":
        error = _gear_from_form(gear)
        if error:
            flash(error, "error")
        else:
            db.session.commit()
            flash(f"“{gear.name}” saved.", "success")
            return redirect(url_for("admin.shop_admin"))
    all_gear = Gear.query.order_by(Gear.sort_order, Gear.id).all()
    return render_template("admin/shop.html", gear=all_gear, cameras=_camera_names(),
                           buy_enabled=SiteSetting.get_bool("shop_buy_enabled"),
                           gear_enabled=SiteSetting.get_bool("shop_gear_enabled"), editing=gear)


@admin.route("/gear/<int:gear_id>/visible", methods=["POST"])
@admin_required
def toggle_gear(gear_id):
    gear = db.get_or_404(Gear, gear_id)
    gear.is_visible = not gear.is_visible
    db.session.commit()
    return redirect(url_for("admin.shop_admin") + f"#gear-{gear.id}")


@admin.route("/gear/<int:gear_id>/move/<direction>", methods=["POST"])
@admin_required
def move_gear(gear_id, direction):
    """Move an item one place up or down on the Shop."""
    items = Gear.query.order_by(Gear.sort_order, Gear.id).all()
    i = next((k for k, g in enumerate(items) if g.id == gear_id), None)
    j = (i - 1 if direction == "up" else i + 1) if i is not None else None
    if j is not None and 0 <= j < len(items):
        items[i], items[j] = items[j], items[i]
        for n, g in enumerate(items):
            g.sort_order = n + 1
        db.session.commit()
    return redirect(url_for("admin.shop_admin") + f"#gear-{gear_id}")


@admin.route("/gear/<int:gear_id>/delete", methods=["POST"])
@admin_required
def delete_gear(gear_id):
    gear = db.get_or_404(Gear, gear_id)
    image_tools.delete_gear_image(gear.image_filename, current_app.config["UPLOAD_DIR"])
    db.session.delete(gear)
    db.session.commit()
    flash(f"“{gear.name}” removed from the Shop.", "success")
    return redirect(url_for("admin.shop_admin"))
