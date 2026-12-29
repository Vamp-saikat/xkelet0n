# xkelet0n — photography portfolio (Flask)

Personal photography site. One **admin** (the owner) uploads photos and plans trips;
**viewers** (optional accounts) can like, comment and save puzzle scores; guests can browse everything
(`REQUIRE_LOGIN` defaults to off). Live at lensnliners.in on DigitalOcean (see README.md §3). The site's
copyright holder and visible site name are "lens_n_liners" (`site_settings.SITE_NAME`, `COPYRIGHT_*`; the project/folder/service is still called xkelet0n) — never put the owner's personal name on the site.
Logo: ☰ (`.brand-bars`) while the desktop menu is closed → `SITE_NAME` while it is open (pointing at ☰ opens the menu via `body:has(...)`); phones always show the name. The page menu (`show_menu` in base.html) is left off login, register, forgot and reset pages; the top-bar Log in button stays.

## Run locally (Windows, VS Code terminal)
```powershell
venv\Scripts\activate              # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
flask --app app create-admin       # first time only (also resets the admin password)
flask --app app run --debug        # http://127.0.0.1:5000
```

## Where things live
- `site_settings.py` — site name, CATEGORIES, STATES, SOCIAL_LINKS, image sizes. Prefer editing this over hard-coding.
- `config.py` — REQUIRE_LOGIN, ALLOW_REGISTRATION, upload limits, lockout, IDLE_TIMEOUT_MINUTES, GOOGLE_CLIENT_ID/SECRET (env-overridable; also loaded from `instance/.env` via python-dotenv).
- `models.py` — User (`google_sub` = linked Google account), Photo (state + city stored separately), Trip, PuzzleScore (ONE row per user: best result + games played + the server's copy of the game in progress). New columns on existing tables must also be added in `app.py → upgrade_database()`.
- `routes_public.py` / `routes_auth.py` / `routes_admin.py` — blueprints `public`, `auth`, `admin`.
- Every login (password, Google, sign-up) goes through `routes_auth.start_visit(user, remember)` — remember = 30-day cookie (REMEMBER_COOKIE_DURATION), never for the admin; it also calls `tracking.claim_guest_puzzle` and `tracking.link_visitor`.
- Idle logout is ADMIN-ONLY: `app.py → idle_logout` (server, `session['last_seen']`) + `static/js/idle.js` (only rendered for the admin). JS-called endpoints are listed in `JSON_ENDPOINTS` (401 JSON instead of a redirect); pages reachable even with REQUIRE_LOGIN=1 are in `OPEN_ENDPOINTS`.
- Visitor statistics: `tracking.py` (before_request `track_page` counts GET page views into Visitor/Visit; cookie `xk_vid`; 30-min visit gap; bots, admin blueprint and the owner's browsers excluded; `/t/beat` from `static/js/track.js` adds active seconds, capped per ping). `analytics.py` computes `summary()` (hub counters) and `report(days)` (charts, IST dates; members counted by user_id, guests by visitor id). `/admin/analytics` draws with vendored Chart.js (`static/vendor/chart.umd.min.js`) in `static/js/analytics.js`; colours in `static/css/analytics.css` (validated palette, one y-axis per chart, table view included). `Photo.views` +1 on each viewer open (`routes_social.count_view`).
- Guest puzzle: guests' games live in `session['guest_game']`; a guest win is kept in `session['guest_result']` and claimed on login within `GUEST_CLAIM_MINUTES` (10).
- Forgot password: `/forgot` (same reply either way, 3/hour per browser, never for admins) sets `User.reset_requested_at`; admin presses Reset link at `/admin/users` → token shown once (session), only sha256 stored, 24 h, single use; `/reset/<token>`.
- `alerts.notify(text)` sends a Telegram message in a background thread when TELEGRAM_BOT_TOKEN/CHAT_ID are set (off in tests).
- Shareable photo pages: `/photo/<id>` (`public/photo.html`, og: tags via `{% block og %}` in base.html); `window.xkShare` in main.js (Web Share API on touch, else clipboard); `/robots.txt`, `/sitemap.xml`.
- First-visit tour: `static/js/tour.js` (auto only on home via `data-auto`, once per browser in localStorage `xkelet0n-tour-done`; `[data-tour-start]` replays; steps skip missing targets).
- Honeypot field named `website` on register, feedback, forgot and shop request forms (class `.hp`).
- Copyright: footer + viewer + auth pages show `site.COPYRIGHT_TEXT`; `image_tools.stamp_copyright` writes EXIF Artist/Copyright into every saved JPEG; CLI `flask --app app stamp-copyright` for old files. Legal pages: `public/terms.html`, `public/privacy.html` (update them if data collection changes).
- Likes/comments/feedback: `routes_social.py` (blueprint `social`, JSON only) + `static/js/social.js` (viewer ♥ / 💬 panel, listens to the `viewer:show` / `viewer:close` events main.js dispatches on `#lightbox`) + `static/js/contact.js` (top-right Contact panel). Models PhotoLike, Comment, Feedback; `Photo.like_count` / `comment_count` are column_properties. Comment text is rendered with textContent only. Admin reads messages at `/admin/inbox`. Social links + contact words live in `site_settings.py`.
- Shop: `routes_shop.py` (blueprint `shop`: `/shop`, `/shop/request` JSON, `/gear/<id>/amazon` click counter + redirect) + `templates/public/shop.html`, `static/js/shop.js`, `static/css/shop.css`. Admin: `/admin/shop` (on/off switches stored in `SiteSetting` keys `shop_buy_enabled` and `shop_gear_enabled`; both off → `/shop` 404 for visitors and `shop_visible` hides the menu icon; gear CRUD + reorder) and `/admin/inbox?tab=orders`. Models SiteSetting, Gear, LicenseRequest (`ref` = XK-0001, `whatsapp_url`). No prices anywhere: the visitor types an offer (or asks for a suggestion). The site only stores 2400px copies, so full-resolution files are sent by the owner by hand. Gear photos live in `static/uploads/gear/`. Inbox badge = unread messages + New orders (`inbox_new`).
- Puzzle leaderboard: `/puzzle/start` deals the shuffle server-side, `/puzzle/finish` replays the client's swap list, scores with `puzzle_score()` and returns `public/_leaderboard.html`. JS POSTs send the `csrf-token` meta tag as `X-CSRFToken`.
- `image_tools.py` — every upload becomes `static/uploads/photos/<id>.jpg` (2400px) + `thumbs/<id>.jpg` (900px); EXIF/GPS stripped.
- `templates/` — `base.html` (sidebar, viewer markup; blocks: body_class, background, flashes, footer), `public/`, `auth/` (`_auth_layout.html` = contact-sheet photo wall + glass card shared by login/register), `admin/`, `partials/_macros.html` (photo_card, viewer_data, gallery_toolbar, csrf), `partials/_india_map.svg`.
- `static/css/` — `main.css` (colour + glass variables at top), `gallery.css` (flip cards, tiles, viewer), `home.css` (hero + `.cf` carousel), `auth.css` (login/sign-up), `locations.css`, `puzzle.css`, `admin.css`.
- `static/js/` — `tour.js` (first-visit tour), `track.js` (time on site), `analytics.js` (admin charts), `idle.js` (admin inactivity logout), `social.js` (likes + comments), `contact.js` (Contact panel), `main.js` (window.Viewer lightbox + slideshow, admin counter count-up), `gallery.js` (flip, tilt, filter/sort), `slider.js` (Recent Work carousel), `auth.js` (photo wall tilt + form helpers), `locations.js`, `puzzle.js`.
- `static/vendor/` — local Bootstrap + Material Icons. Don't edit.
- `instance/xkelet0n.db` — the live database. Never delete or overwrite it.
- `deploy/` — DigitalOcean production setup (Nginx + Gunicorn via systemd, `wsgi.py` uses ProxyFix when `BEHIND_PROXY=1`). Live server: user `deploy`, app in `~/xkelet0n`, service `xkelet0n`. Code updates go through `make_upload_zip.ps1 -CodeOnly` + `update_app.sh` (never overwrite `instance/` or `static/uploads/` on the server).

## Rules
- Every admin-only route uses `@admin_required`; every state-changing action is a POST with `{{ csrf() }}` in the form. Never add GET routes that change data.
- Never store or show passwords; only `set_password` / `check_password`.
- Uploads must go through `image_tools.process_upload` (validation, resize, metadata stripping).
- Categories and states must come from `site_settings` lists (the map and filters depend on exact names).
- Keep the visual identity: warm off-white `--bg`, taupe `--accent`, Georgia serif, frosted glass over photos. Use the CSS variables, not new hard-coded colours.
- Keep the plain-English comments; mark user-tweakable values with `✏️`. Template comments use `{# #}` (not sent to browsers).
- Must work on phones (≤768px: sidebar becomes bottom bar; wide-but-short landscape phones (min-width 769px, max-height 560px) get a compact side menu) and respect `prefers-reduced-motion`. `html, body { overflow-x: clip }` stops sideways scrolling; admin tables use `.stack-table` (cards on ≤600px, labels added by main.js). Check new pages at 360×740, 390×844 and 844×390.
- Login wall (`auth.js`): mouse on computers; on phones the motion sensor (deviceorientation + devicemotion) steers it, a finger takes over for 2.5 s, iPhones show the `#tiltAsk` permission button. Sensors need https.
- The owner is learning: explain changes simply and say which file changed.
