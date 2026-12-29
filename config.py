"""
Technical settings. Values can be overridden with environment variables
(see .env.example). You normally don't need to edit this file.
"""
import os
from datetime import timedelta
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

# Private settings (Google keys etc.) live in instance/.env — never in GitHub.
# Values already set by the server (systemd) win over the file.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(INSTANCE_DIR, ".env"), override=False)
except ImportError:          # python-dotenv not installed → only real environment variables are used
    pass


def _env_bool(name, default):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _load_secret_key():
    """Use SECRET_KEY from the environment, or create one once and keep it in instance/."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    key_file = os.path.join(INSTANCE_DIR, "secret_key")
    if not os.path.exists(key_file):
        with open(key_file, "w") as f:
            f.write(secrets.token_hex(32))
    with open(key_file) as f:
        return f.read().strip()


class Config:
    SECRET_KEY = _load_secret_key()

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(INSTANCE_DIR, "xkelet0n.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Where uploaded photos are stored
    UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
    MAX_CONTENT_LENGTH = 40 * 1024 * 1024          # 40 MB per upload
    ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

    # ✏️ 0 (default) = anyone can browse; an account is only needed to like, comment and save puzzle scores.
    #    1 = visitors must log in before they can see any page.
    REQUIRE_LOGIN = _env_bool("REQUIRE_LOGIN", False)
    # Visitors may create their own viewer account
    ALLOW_REGISTRATION = _env_bool("ALLOW_REGISTRATION", True)

    # Lock an account for a while after too many wrong passwords
    MAX_FAILED_LOGINS = 5
    LOCKOUT_MINUTES = 10

    # ✏️ Log people out after this many minutes with no activity (0 = never)
    IDLE_TIMEOUT_MINUTES = float(os.environ.get("IDLE_TIMEOUT_MINUTES", "10"))

    # "Sign in with Google" — the button only appears when both are set (see instance/.env)
    GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()

    # Cookies: set SECURE_COOKIES=1 once the site runs on https
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SECURE_COOKIES", False)
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # Optional instant alerts on Telegram (alerts.py). Leave empty = off.
    TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
    REMEMBER_COOKIE_DURATION = timedelta(days=30)   # ✏️ "Keep me logged in" lasts this long (not for the admin)
