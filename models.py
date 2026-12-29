"""Database tables: User, Photo, Trip, PuzzleScore, PhotoLike, Comment, Feedback, SiteSetting, Gear, LicenseRequest."""
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, select
from sqlalchemy.orm import column_property
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    # Only a one-way hash is stored. Nobody (including the admin) can read a password.
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_blocked = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    last_login_at = db.Column(db.DateTime)
    login_count = db.Column(db.Integer, default=0, nullable=False)
    failed_logins = db.Column(db.Integer, default=0, nullable=False)
    locked_until = db.Column(db.DateTime)
    # Google's permanent ID for this person, set the first time they use "Sign in with Google"
    google_sub = db.Column(db.String(64), unique=True, index=True)
    # "Forgot password?": the visitor asks → you (admin) create a one-time link and send it to them.
    reset_requested_at = db.Column(db.DateTime)
    reset_token_hash = db.Column(db.String(64), index=True)   # only a hash of the link is stored
    reset_expires_at = db.Column(db.DateTime)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self):  # used by Flask-Login: blocked users can't log in
        return not self.is_blocked

    @property
    def role(self):
        return "Admin" if self.is_admin else "Viewer"


class Photo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(100), nullable=False)        # web-size image
    thumb_filename = db.Column(db.String(100), nullable=False)  # small image for grids
    original_name = db.Column(db.String(255))                  # name of the file you uploaded
    category = db.Column(db.String(50), nullable=False, index=True)
    state = db.Column(db.String(100), index=True)
    city = db.Column(db.String(100))
    description = db.Column(db.Text, default="")
    capture_date = db.Column(db.Date)
    camera = db.Column(db.String(100))
    views = db.Column(db.Integer, default=0, nullable=False)   # times opened in the full-screen viewer
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    @property
    def place(self):
        """'Mumbai, Maharashtra' or just 'Maharashtra'."""
        return ", ".join(p for p in (self.city, self.state) if p)

    @property
    def title(self):
        return self.description or self.place or f"Capture #{self.id}"


class Trip(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(20), default="Upcoming", nullable=False)
    itinerary = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class PuzzleScore(db.Model):
    """The puzzle leaderboard: ONE row per user, updated every time they solve a puzzle.

    Only their best result is kept for ranking; games_played counts every solved puzzle.
    Scores are worked out on the server (routes_public.py), so they can't be faked
    from the browser.
    """
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"),
                        unique=True, nullable=False, index=True)
    best_score = db.Column(db.Integer, default=0, nullable=False, index=True)
    best_pieces = db.Column(db.Integer, default=0, nullable=False)    # 9, 25 or 64
    best_moves = db.Column(db.Integer, default=0, nullable=False)
    best_seconds = db.Column(db.Integer, default=0, nullable=False)
    games_played = db.Column(db.Integer, default=0, nullable=False)
    total_score = db.Column(db.Integer, default=0, nullable=False)
    last_played_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    # the game in progress (the server's copy of the shuffled board), cleared once it's finished
    active_token = db.Column(db.String(32))
    active_n = db.Column(db.Integer)
    active_order = db.Column(db.Text)
    active_started = db.Column(db.Float)

    user = db.relationship("User", backref=db.backref("puzzle_score", uselist=False,
                                                      cascade="all, delete-orphan"))



# ================= LIKES, COMMENTS, FEEDBACK =================

class PhotoLike(db.Model):
    """One heart from one user on one photo (a user can like a photo only once)."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    photo_id = db.Column(db.Integer, db.ForeignKey("photo.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "photo_id", name="uq_like_user_photo"),)


class Comment(db.Model):
    """A comment under a photo. The writer and the admin can delete it."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    photo_id = db.Column(db.Integer, db.ForeignKey("photo.id", ondelete="CASCADE"), nullable=False, index=True)
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    user = db.relationship("User")
    photo = db.relationship("Photo")


class Feedback(db.Model):
    """A message sent from the "Contact" panel (top right). Read them at Admin → Inbox."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), index=True)
    name = db.Column(db.String(60), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    kind = db.Column(db.String(20), nullable=False)          # one of site_settings.FEEDBACK_TYPES
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)


# Deleting a photo or a user also deletes its likes and comments.
Photo.likes = db.relationship(PhotoLike, cascade="all, delete-orphan")
Photo.comments = db.relationship(Comment, cascade="all, delete-orphan",
                                 overlaps="photo")
User.likes = db.relationship(PhotoLike, cascade="all, delete-orphan")
User.comments = db.relationship(Comment, cascade="all, delete-orphan",
                                overlaps="user")
User.feedback = db.relationship(Feedback)   # messages stay, the link is cleared

# photo.like_count / photo.comment_count — worked out by the database every time photos are loaded
Photo.like_count = column_property(
    select(func.count(PhotoLike.id)).where(PhotoLike.photo_id == Photo.id)
    .correlate_except(PhotoLike).scalar_subquery())
Photo.comment_count = column_property(
    select(func.count(Comment.id)).where(Comment.photo_id == Photo.id)
    .correlate_except(Comment).scalar_subquery())



# ================= SHOP: settings, gear, licence requests =================

class SiteSetting(db.Model):
    """On/off switches you change from the admin pages (e.g. the Shop's "Buy a photo" tab)."""
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.String(200), nullable=False)

    DEFAULTS = {"shop_buy_enabled": "1", "shop_gear_enabled": "1"}      # ✏️ starting values

    @classmethod
    def get(cls, key):
        row = db.session.get(cls, key)
        return row.value if row else cls.DEFAULTS.get(key, "")

    @classmethod
    def get_bool(cls, key):
        return cls.get(key) == "1"

    @classmethod
    def set(cls, key, value):
        row = db.session.get(cls, key)
        if row is None:
            db.session.add(cls(key=key, value=str(value)))
        else:
            row.value = str(value)


class Gear(db.Model):
    """One item on Shop › My gear, with its Amazon affiliate link. Managed at Admin › Shop & gear."""
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(30), nullable=False)            # one of site_settings.GEAR_KINDS
    name = db.Column(db.String(80), nullable=False)
    why = db.Column(db.String(300), default="")                # "why I use it", shown on the card
    amazon_url = db.Column(db.String(500), nullable=False)
    icon = db.Column(db.String(40), default="photo_camera")    # used when there's no picture
    image_filename = db.Column(db.String(100))                 # your own photo of it (static/uploads/gear/)
    camera_match = db.Column(db.String(100))                   # photos whose camera contains this get shown
    is_visible = db.Column(db.Boolean, default=True, nullable=False)
    sort_order = db.Column(db.Integer, default=0, nullable=False, index=True)
    clicks = db.Column(db.Integer, default=0, nullable=False)  # "View on Amazon" clicks
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class LicenseRequest(db.Model):
    """A request to license a photo, sent from Shop › Buy a photo. Read them at Admin › Inbox › Orders."""
    STATUSES = ["New", "Price agreed", "Paid", "File sent", "Declined"]    # ✏️ order of the steps
    __table_args__ = {"sqlite_autoincrement": True}    # request numbers (XK-0007) are never reused

    id = db.Column(db.Integer, primary_key=True)
    photo_id = db.Column(db.Integer, db.ForeignKey("photo.id", ondelete="SET NULL"), index=True)
    photo_title = db.Column(db.String(200), nullable=False)    # kept even if the photo is deleted later
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), index=True)
    name = db.Column(db.String(60), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    usage = db.Column(db.String(20), nullable=False)           # one of site_settings.LICENSE_USES keys
    resolution = db.Column(db.String(10), nullable=False)      # "Web" or "Full"
    offer = db.Column(db.Integer)                              # what they'd like to pay (₹); empty = "suggest a price"
    use_description = db.Column(db.String(300), nullable=False)
    note = db.Column(db.String(500), default="")
    status = db.Column(db.String(20), default="New", nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)

    photo = db.relationship("Photo")

    @property
    def ref(self):
        return f"XK-{self.id:04d}"

    @property
    def whatsapp_url(self):
        """wa.me link that opens a chat with them, with a first message already typed."""
        from urllib.parse import quote
        digits = "".join(ch for ch in self.phone if ch.isdigit())
        if len(digits) == 10:                 # an Indian number written without +91
            digits = "91" + digits
        text = f"Hi {self.name}, this is about your request {self.ref} to license “{self.photo_title}”."
        return f"https://wa.me/{digits}?text={quote(text)}"


Photo.license_requests = db.relationship(LicenseRequest, overlaps="photo")   # deleting a photo keeps its requests (link cleared)
User.license_requests = db.relationship(LicenseRequest)   # deleting a user keeps their requests (link cleared)



# ================= VISITOR STATISTICS (tracking.py) =================

class Visitor(db.Model):
    """One browser. Identified only by a random number in the `xk_vid` cookie — no IP address, no name.
    It is linked to an account once that person logs in on this browser."""
    id = db.Column(db.String(32), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), index=True)
    is_owner = db.Column(db.Boolean, default=False, nullable=False)   # the admin's own browsers are left out of the numbers
    device = db.Column(db.String(10), default="desktop")             # "mobile" or "desktop"
    source = db.Column(db.String(40), default="Direct")              # where they first came from (Instagram, Google…)
    first_seen = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    last_seen = db.Column(db.DateTime, default=utcnow, nullable=False)


class Visit(db.Model):
    """One visit = a stretch of activity. After 30 minutes without activity the next page starts a new visit."""
    id = db.Column(db.Integer, primary_key=True)
    visitor_id = db.Column(db.String(32), db.ForeignKey("visitor.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), index=True)
    started_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    last_seen = db.Column(db.DateTime, default=utcnow, nullable=False)
    pages = db.Column(db.Integer, default=1, nullable=False)
    seconds_active = db.Column(db.Integer, default=0, nullable=False)  # time with the page open and in use
    source = db.Column(db.String(40), default="Direct")

    visitor = db.relationship("Visitor", backref=db.backref("visits", cascade="all, delete-orphan"))


User.visitors = db.relationship(Visitor)      # deleting a user keeps the (anonymous) statistics
User.visits = db.relationship(Visit)
