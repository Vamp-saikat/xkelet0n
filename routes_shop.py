"""The Shop page (one menu icon, two tabs):
  • Buy a photo — pick a photo, choose the licence and file, type what you'd like to pay, send a request.
                  You (the admin) can switch this tab off at Admin › Shop & gear.
  • My gear     — your camera gear with Amazon affiliate links. Also has an on/off switch.
  With both switched off, the Shop icon disappears from the menu (you, the admin, still see it).

Requests arrive at Admin › Inbox › Orders. Nothing is paid on the site: you agree the price on
WhatsApp, they pay by UPI, and you send the file + licence.
"""
import re
from datetime import timedelta
from urllib.parse import urlparse

from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for
from flask_login import current_user

import alerts
import site_settings
from models import Gear, LicenseRequest, Photo, SiteSetting, db, utcnow
from routes_auth import EMAIL_RE

shop = Blueprint("shop", __name__)

PHONE_RE = re.compile(r"^\+?[0-9][0-9 \-]{8,17}$")


def is_amazon_link(url):
    """True for https links to Amazon India or its short links (amzn.to / amzn.in)."""
    try:
        u = urlparse((url or "").strip())
    except ValueError:
        return False
    return u.scheme in ("http", "https") and (u.hostname or "").lower() in site_settings.AMAZON_HOSTS


def gear_cards():
    """Visible gear, in your order, each with up to 3 of your photos taken with it."""
    items = Gear.query.filter_by(is_visible=True).order_by(Gear.sort_order, Gear.id).all()
    cards = []
    for g in items:
        seen, count = [], 0
        if g.camera_match:
            q = Photo.query.filter(Photo.camera.ilike(f"%{g.camera_match}%"))
            count = q.count()
            seen = q.order_by(Photo.id.desc()).limit(3).all()
        cards.append({"gear": g, "seen": seen, "count": count})
    return cards


@shop.route("/shop")
def shop_page():
    buy_enabled = SiteSetting.get_bool("shop_buy_enabled")
    gear_enabled = SiteSetting.get_bool("shop_gear_enabled")
    if not buy_enabled and not gear_enabled and not (current_user.is_authenticated and current_user.is_admin):
        abort(404)                              # the whole Shop is switched off
    photos = Photo.query.order_by(Photo.id.desc()).all() if buy_enabled else []
    tab = request.args.get("tab")
    if tab == "buy" and not buy_enabled or tab == "gear" and not gear_enabled or tab not in ("buy", "gear"):
        tab = "buy" if buy_enabled else "gear"
    return render_template("public/shop.html", buy_enabled=buy_enabled, gear_enabled=gear_enabled,
                           photos=photos, gear=gear_cards() if gear_enabled else [], tab=tab,
                           open_photo=request.args.get("photo", type=int))


@shop.route("/gear/<int:gear_id>/amazon")
def gear_link(gear_id):
    """Counts the click (shown to you at Admin › Shop & gear) and sends the visitor to Amazon."""
    g = db.get_or_404(Gear, gear_id)
    if not g.is_visible or not is_amazon_link(g.amazon_url) or not SiteSetting.get_bool("shop_gear_enabled"):
        abort(404)
    g.clicks = (g.clicks or 0) + 1
    db.session.commit()
    return redirect(g.amazon_url, code=302)


@shop.route("/shop/request", methods=["POST"])
def send_request():
    """Save a licence request from the Shop's order sheet."""
    if not SiteSetting.get_bool("shop_buy_enabled"):
        return jsonify(ok=False, error="Buying photos is switched off right now."), 403
    data = request.get_json(silent=True) or {}
    if data.get("website"):                     # hidden trap field: only bots fill it in
        return jsonify(ok=True, ref="XK-0000")

    photo = db.session.get(Photo, data.get("photo_id") or 0)
    if not photo:
        return jsonify(ok=False, error="That photo isn't available any more."), 400
    usage, resolution = data.get("usage"), data.get("resolution")
    if usage not in site_settings.LICENSE_USES or resolution not in site_settings.LICENSE_FILES:
        return jsonify(ok=False, error="Please choose how you'll use it and which file you need."), 400

    suggest = bool(data.get("suggest"))
    offer = None
    if not suggest:
        try:
            offer = int(str(data.get("offer", "")).replace(",", "").strip())
        except ValueError:
            offer = None
        if offer is None or offer < 1 or offer > site_settings.OFFER_MAX:
            return jsonify(ok=False, error="Enter the amount you'd like to pay, or tick “suggest a price”."), 400

    phone = (data.get("phone") or "").strip()
    if not PHONE_RE.match(phone):
        return jsonify(ok=False, error="Please add a WhatsApp / phone number so I can reach you."), 400
    use_description = (data.get("use_description") or "").strip()[:300]
    if len(use_description) < 3:
        return jsonify(ok=False, error="Tell me briefly where you'll use the photo."), 400
    note = (data.get("note") or "").strip()[:500]

    if current_user.is_authenticated:
        name, email, user_id = current_user.username, current_user.email, current_user.id
    else:                                       # only when REQUIRE_LOGIN is off
        name = (data.get("name") or "").strip()[:60]
        email = (data.get("email") or "").strip().lower()[:120]
        user_id = None
        if not name or not EMAIL_RE.match(email):
            return jsonify(ok=False, error="Please add your name and a valid email."), 400

    recent = LicenseRequest.query.filter(
        LicenseRequest.created_at > utcnow() - timedelta(hours=1),
        (LicenseRequest.user_id == user_id) if user_id else (LicenseRequest.email == email)).count()
    if recent >= site_settings.LICENSE_REQUESTS_PER_HOUR:
        return jsonify(ok=False, error="You've sent several requests already. Please try again later."), 429

    req = LicenseRequest(photo_id=photo.id, photo_title=photo.title[:200], user_id=user_id,
                         name=name, email=email, phone=phone[:20], usage=usage, resolution=resolution,
                         offer=offer, use_description=use_description, note=note)
    db.session.add(req)
    db.session.commit()
    alerts.notify(f"🛍 New licence request {req.ref}\n{photo.title} · {usage} · "
                  f"{'₹{:,}'.format(offer) if offer else 'asked you to suggest a price'}\n"
                  f"From {name} · {phone}\nOpen: {url_for('admin.inbox', tab='orders', _external=True)}")
    return jsonify(ok=True, ref=req.ref)
