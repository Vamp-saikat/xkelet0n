"""
INSTANT ALERTS on your phone (optional) — a Telegram message when:
  • a new licence request (order) arrives      • a new message / feedback arrives
  • someone asks for a password reset

Switched off until you set two values in instance/.env (see .env.example):
    TELEGRAM_BOT_TOKEN=123456:ABC...     ← from @BotFather in Telegram (/newbot)
    TELEGRAM_CHAT_ID=123456789           ← your chat ID (send your bot a message, then open
                                           https://api.telegram.org/bot<TOKEN>/getUpdates and copy "chat":{"id":…})
Messages are sent in the background, so a slow Telegram never slows the site down.
"""
import json
import threading
import urllib.request

from flask import current_app


def _post(token, chat_id, text, logger):
    try:
        data = json.dumps({"chat_id": chat_id, "text": text, "disable_web_page_preview": True}).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data,
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).close()
    except Exception as e:                      # never break the site because of an alert
        logger.warning("Telegram alert failed: %s", e)


def notify(text):
    """Send `text` to your Telegram, if it is set up. Returns True if a message was queued."""
    token = current_app.config.get("TELEGRAM_BOT_TOKEN")
    chat_id = current_app.config.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id or current_app.testing:
        return False
    threading.Thread(target=_post, args=(token, chat_id, text[:3500], current_app.logger), daemon=True).start()
    return True
