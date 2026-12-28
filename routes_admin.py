"""Admin-only pages: upload photos, plan trips, manage visitors."""
from datetime import datetime

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, url_for)
from flask_login import current_user

import image_tools
import site_settings
from sqlalchemy import func

from models import Comment, Feedback, Photo, PuzzleScore, Trip, User, db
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
    # The two counters at the top. Your own (admin) logins are not counted.
    #   unique_visitors = people who have logged in at least once (each person counted once)
    #   total_visits    = every login added up (one person logging in twice = 2)
    visitors = User.query.filter(User.is_admin.is_(False), User.login_count > 0)
    stats["unique_visitors"] = visitors.count()
    stats["total_visits"] = (db.session.query(func.coalesce(func.sum(User.login_count), 0))
                             .filter(User.is_admin.is_(False)).scalar())
    stats["latest_visitor"] = visitors.order_by(User.last_login_at.desc()).first()
    stats["puzzle_players"] = PuzzleScore.query.filter(PuzzleScore.games_played > 0).count()
    return render_template("admin/dashboard.html", photos=photos, trips=trips, stats=stats)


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
    """List of all accounts (admin first, then newest sign-ups)."""
    all_users = User.query.order_by(User.is_admin.desc(), User.created_at.desc()).all()
    return render_template("admin/users.html", users=all_users)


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
    """Messages sent from the Contact panel (newest first) and the latest photo comments."""
    messages = Feedback.query.order_by(Feedback.created_at.desc()).all()
    comments = Comment.query.order_by(Comment.created_at.desc()).limit(50).all()
    return render_template("admin/inbox.html", messages=messages, comments=comments,
                           unread=sum(1 for m in messages if not m.is_read))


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
