"""Likes, comments and the Contact/feedback form.

All of these are called by JavaScript (static/js/social.js and static/js/contact.js) and answer
with JSON. Anyone logged in can like, comment and send feedback; a comment can be deleted by
the person who wrote it and by the admin.
"""
from datetime import timedelta

from flask import Blueprint, jsonify, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

import alerts
import site_settings
from models import Comment, Feedback, Photo, PhotoLike, db, utcnow
from routes_auth import EMAIL_RE

social = Blueprint("social", __name__)

# ✏️ Anti-spam limits
COMMENTS_PER_MINUTE = 6
FEEDBACK_PER_HOUR = 5


def _error(message, status=400):
    return jsonify(ok=False, error=message), status


def _need_login():
    if not current_user.is_authenticated:
        return _error("Log in to like or comment.", 401)
    return None


def _when(dt):
    """'just now', '5 min ago', '3 h ago', '2 d ago' or a date."""
    seconds = (utcnow() - dt).total_seconds()
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    if seconds < 86400:
        return f"{int(seconds // 3600)} h ago"
    if seconds < 7 * 86400:
        return f"{int(seconds // 86400)} d ago"
    return dt.strftime("%d %b %Y")


def _comment_json(c):
    me = current_user if current_user.is_authenticated else None
    return {
        "id": c.id,
        "user": c.user.username,
        "is_owner": c.user.is_admin,                     # shown with an "owner" badge
        "text": c.text,                                  # the browser shows it as plain text, never as HTML
        "when": _when(c.created_at),
        "can_delete": bool(me and (me.is_admin or me.id == c.user_id)),
    }


def count_view(photo_id):
    """+1 on the photo's view counter (Admin › Analytics › Most viewed). You and robots aren't counted."""
    from tracking import BOT_RE
    if (current_user.is_authenticated and current_user.is_admin) or BOT_RE.search(request.user_agent.string or ""):
        return
    db.session.execute(db.update(Photo).where(Photo.id == photo_id).values(views=Photo.views + 1))
    db.session.commit()


# ---------- likes + comments ----------

@social.route("/photos/<int:photo_id>/social")
def photo_social(photo_id):
    """Everything the viewer needs for one photo: likes, whether I liked it, and the comments."""
    photo = db.get_or_404(Photo, photo_id)
    count_view(photo.id)
    liked = bool(current_user.is_authenticated and
                 PhotoLike.query.filter_by(photo_id=photo.id, user_id=current_user.id).first())
    comments = (Comment.query.filter_by(photo_id=photo.id)
                .order_by(Comment.created_at.asc(), Comment.id.asc()).all())
    return jsonify(ok=True, likes=photo.like_count, liked=liked,
                   comments=[_comment_json(c) for c in comments])


@social.route("/photos/<int:photo_id>/like", methods=["POST"])
def toggle_like(photo_id):
    """Heart / un-heart a photo."""
    if (resp := _need_login()):
        return resp
    photo = db.get_or_404(Photo, photo_id)
    want = (request.get_json(silent=True) or {}).get("liked")    # true / false / missing = toggle
    like = PhotoLike.query.filter_by(photo_id=photo.id, user_id=current_user.id).first()
    if like and want is not True:
        db.session.delete(like)
    elif not like and want is not False:
        db.session.add(PhotoLike(photo_id=photo.id, user_id=current_user.id))
    try:
        db.session.commit()
    except IntegrityError:                     # double-click raced itself: it's liked already
        db.session.rollback()
    db.session.refresh(photo)
    liked = PhotoLike.query.filter_by(photo_id=photo.id, user_id=current_user.id).first() is not None
    return jsonify(ok=True, liked=liked, likes=photo.like_count)


@social.route("/photos/<int:photo_id>/comments", methods=["POST"])
def add_comment(photo_id):
    if (resp := _need_login()):
        return resp
    photo = db.get_or_404(Photo, photo_id)
    text = ((request.get_json(silent=True) or {}).get("text") or "").strip()
    if not text:
        return _error("Write something first.")
    if len(text) > site_settings.COMMENT_MAX_LENGTH:
        return _error(f"Comments can be up to {site_settings.COMMENT_MAX_LENGTH} characters.")
    recent = Comment.query.filter(Comment.user_id == current_user.id,
                                  Comment.created_at > utcnow() - timedelta(minutes=1)).count()
    if recent >= COMMENTS_PER_MINUTE and not current_user.is_admin:
        return _error("You're commenting very fast. Please wait a minute.", 429)
    comment = Comment(photo_id=photo.id, user_id=current_user.id, text=text)
    db.session.add(comment)
    db.session.commit()
    db.session.refresh(photo)
    return jsonify(ok=True, comment=_comment_json(comment), comments=photo.comment_count)


@social.route("/comments/<int:comment_id>/delete", methods=["POST"])
def delete_comment(comment_id):
    if (resp := _need_login()):
        return resp
    comment = db.get_or_404(Comment, comment_id)
    if not (current_user.is_admin or comment.user_id == current_user.id):
        return _error("You can only delete your own comments.", 403)
    photo = comment.photo
    db.session.delete(comment)
    db.session.commit()
    db.session.refresh(photo)
    return jsonify(ok=True, comments=photo.comment_count)


# ---------- Contact / feedback ----------

@social.route("/feedback", methods=["POST"])
def send_feedback():
    """Save a message from the Contact panel. The admin reads them at /admin/inbox."""
    data = request.get_json(silent=True) or {}
    if data.get("website"):                    # hidden trap field: only bots fill it in
        return jsonify(ok=True, name="")
    kind = data.get("kind")
    message = (data.get("message") or "").strip()
    if current_user.is_authenticated:
        name, email = current_user.username, current_user.email
    else:                                      # only possible when REQUIRE_LOGIN is off
        name = (data.get("name") or "").strip()[:60]
        email = (data.get("email") or "").strip().lower()[:120]
        if not name or not EMAIL_RE.match(email):
            return _error("Please add your name and a valid email so I can reply.")
    if kind not in site_settings.FEEDBACK_TYPES:
        return _error("Please choose what your message is about.")
    if len(message) < 3:
        return _error("Please write a message.")
    if len(message) > site_settings.FEEDBACK_MAX_LENGTH:
        return _error(f"Messages can be up to {site_settings.FEEDBACK_MAX_LENGTH} characters.")
    since = utcnow() - timedelta(hours=1)
    same_sender = Feedback.query.filter(Feedback.created_at > since,
                                        (Feedback.user_id == current_user.id) if current_user.is_authenticated
                                        else (Feedback.email == email)).count()
    if same_sender >= FEEDBACK_PER_HOUR:
        return _error("Thanks! You've sent several messages already. Please try again later.", 429)
    db.session.add(Feedback(user_id=current_user.id if current_user.is_authenticated else None,
                            name=name, email=email, kind=kind, message=message))
    db.session.commit()
    alerts.notify(f"✉️ New {kind.lower()} from {name or 'a visitor'}{' (' + email + ')' if email else ''}:\n"
                  f"{message[:600]}\nOpen: {url_for('admin.inbox', _external=True)}")
    return jsonify(ok=True, name=name)
