# xkelet0n — Photography website

A Flask website for your photography portfolio.

* **Admin (you):** log in, upload photos, plan trips, edit or delete anything, see who has signed up.
* **Viewers:** create an account, log in, and browse every page. They can't change anything.

---

## 1. Where everything is

```
xkelet0n/
├── app.py               ← starts the site (also the "create-admin" command)
├── site_settings.py     ← EDIT ME: site name, categories, states, social links, image sizes
├── config.py            ← technical settings (login required?, sign-up on/off, upload limit)
├── models.py            ← database tables: User, Photo, Trip, Visitor, Visit, Gear, orders…
├── tracking.py          ← visitor statistics (counts visits + time on site; no IP addresses)
├── analytics.py         ← turns those statistics into the admin counters + charts
├── alerts.py            ← optional Telegram message for new orders / messages / reset requests
├── routes_public.py     ← pages viewers see (home, categories, locations, trips, about, puzzle)
├── routes_auth.py       ← login, sign-up, logout, forgot password
├── routes_admin.py      ← admin-only pages (upload, edit, delete, users)
├── image_tools.py       ← resizes uploads, makes thumbnails, removes GPS data
├── wsgi.py              ← entry point for the web host
├── requirements.txt     ← Python packages to install
├── .env.example         ← optional settings for the web host
│
├── templates/           ← the HTML pages
│   ├── base.html            sidebar, logo, footer (shared by every page)
│   ├── public/              home, categories, category_detail, locations, trips, about, puzzle,
│   │                        shop, photo (one photo's share page), terms, privacy
│   ├── auth/                _auth_layout.html (shared photo-wall design), login, register, forgot, reset
│   ├── admin/               dashboard, analytics, shop, inbox, edit_photo, edit_trip, users
│   ├── partials/            _macros.html (photo card), _india_map.svg (the map)
│   └── errors/error.html
│
├── static/
│   ├── css/                 main.css (colours, layout, menu) + gallery.css (photo cards, glass, viewer)
│   │                        + home.css (hero + carousel), auth.css (login/sign-up), locations.css, puzzle.css, admin.css
│   ├── js/                  main.js (photo viewer, fade-ins) + slider.js (Recent Work carousel),
│   │                        auth.js (login/sign-up wall + form), gallery.js, locations.js, puzzle.js
│   ├── images/hero.jpg      the big photo on Home and About
│   ├── uploads/photos/      large versions of your photos (made automatically)
│   ├── uploads/thumbs/      small versions for grids (made automatically)
│   └── vendor/              Bootstrap + icon font (don't edit)
│
└── instance/
    └── xkelet0n.db          the database (your photos, trips, accounts)
```

### Common edits

| I want to change… | Edit this |
|---|---|
| Site name, description, social links | `site_settings.py` |
| Add a category (e.g. "Street") | add it to `CATEGORIES` in `site_settings.py` |
| Home page headline / text | `templates/public/home.html` |
| About page text | `templates/public/about.html` |
| Colours, glass blur/transparency, card roundness | the variables at the top of `static/css/main.css` |
| Card shape, grid columns | `static/css/gallery.css` |
| Locations map shading colours, zoom amount | `--heat-*` in `static/css/locations.css`, `pad` in `static/js/locations.js` |
| Login / sign-up headline and text | `templates/auth/login.html`, `templates/auth/register.html` |
| Login photo wall angle, print border, haze | `static/css/auth.css` |
| Carousel size, spacing, autoplay speed | the `.cf` block in `static/css/home.css` |
| The hero photo | replace `static/images/hero.jpg` (keep the same name) |
| Sidebar links | `templates/base.html` |

**Tip:** search the project for **✏️** (or the word `EDIT`). Every spot that's meant to be
customised (text, sizes, colours, timings) has that mark next to it. Every file also starts
with a comment explaining what it does and where its styles and scripts are.

Comments look like this, depending on the file type:
* HTML templates: `{# … #}` (never sent to visitors' browsers)
* CSS: `/* … */`
* JavaScript: `// …`
* Python: `# …` or `"""…"""`

After editing a `.py` file, restart the site (on PythonAnywhere: click **Reload**).
After editing HTML or CSS, just refresh the browser (on PythonAnywhere, also click **Reload**).

---

## 2. Run it on your own computer (Windows)

Open **Command Prompt** inside the `xkelet0n` folder:

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

flask --app app create-admin
flask --app app run --debug
```

`create-admin` asks for a username, an email and a password (the password isn't shown while
you type). Then open http://127.0.0.1:5000 and log in.

Mac/Linux: use `source venv/bin/activate` instead of `venv\Scripts\activate`.

> `--debug` is only for your own computer. The live site never runs in debug mode.

---

## 3. Put it online — DigitalOcean (recommended)

The `deploy/` folder has everything needed to run the site on a DigitalOcean server
(Ubuntu 24.04, Nginx + Gunicorn, free HTTPS). The full step-by-step guide is in the
**xkelet0n launch guide** document; the short version:

| File | Run where | What it does |
|---|---|---|
| `deploy/make_upload_zip.ps1` | Your PC | Packs the site into `xkelet0n_upload.zip` (add `-CodeOnly` for updates) |
| `deploy/server_setup.sh` | Server, once, as root | Updates, firewall, fail2ban, swap, `deploy` user, SSH hardening |
| `deploy/install_app.sh` | Server, as `deploy` | Python venv, website service, Nginx, daily DB backup |
| `deploy/update_app.sh` | Server, as `deploy` | Installs a new code zip without touching the database or photos |
| `deploy/backup_db.sh` | Server (runs nightly) | Keeps 14 days of database backups in `~/backups` |
| `deploy/backup_from_server.ps1` | Your PC | Downloads the database + photos to your PC |
| `deploy/xkelet0n.service`, `deploy/nginx-xkelet0n.conf` | (templates) | Used by `install_app.sh` |

Everyday server commands:
```bash
sudo systemctl restart xkelet0n          # restart the site
sudo journalctl -u xkelet0n -n 50        # see errors
sudo apt update && sudo apt upgrade -y   # monthly updates (security updates also install automatically)
```

## 3b. Alternative — PythonAnywhere

PythonAnywhere runs Flask sites and keeps your uploaded files and database between restarts.
The free plan gives you `yourname.pythonanywhere.com` with 512 MB of storage, which is enough
for several hundred photos. On the free plan you have to log in and click **"Run until 1 month from today"**
at least once a month, or the site is switched off. The $10/month Developer plan lets you use your own domain.

1. Sign up at https://www.pythonanywhere.com.
2. **Files** tab → upload `xkelet0n.zip` to your home folder.
3. **Consoles** tab → start a **Bash** console and run:
   ```bash
   unzip xkelet0n.zip
   cd xkelet0n
   python3.12 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   flask --app app create-admin
   ```
4. **Web** tab → **Add a new web app** → **Manual configuration** → **Python 3.12**.
5. On the Web tab, fill in:
   * **Source code:** `/home/YOURNAME/xkelet0n`
   * **Virtualenv:** `/home/YOURNAME/xkelet0n/venv`
   * **Static files:** URL `/static/` → Directory `/home/YOURNAME/xkelet0n/static`
6. Click the **WSGI configuration file** link. Delete everything in it and paste:
   ```python
   import sys, os
   path = '/home/YOURNAME/xkelet0n'
   if path not in sys.path:
       sys.path.insert(0, path)
   os.chdir(path)
   os.environ['SECURE_COOKIES'] = '1'
   from wsgi import application
   ```
   Save.
7. On the Web tab, turn on **Force HTTPS**, then click **Reload**.
8. Visit `https://YOURNAME.pythonanywhere.com`, log in with your admin account, and you'll
   see the **Admin** shield icon in the sidebar.

Replace `YOURNAME` with your PythonAnywhere username everywhere.

### Updating the live site later
Upload the changed file in the **Files** tab (or edit it there), then click **Reload** on the Web tab.
**Don't** upload a new `instance/` folder. That would replace your live database and wipe out new photos and accounts.

### Backups
Download `instance/xkelet0n.db` and the `static/uploads/` folder from the **Files** tab every so often.

---

## 4. How accounts work

* **Name and logo:** the site shows **lens_n_liners** (`SITE_NAME` in `site_settings.py`). On a
  computer the logo is ☰ while the menu is closed and turns into lens_n_liners when the menu opens.
  The login and sign-up pages have no page menu (only the logo, Instagram, Log in and Contact).
* **Logging in is optional.** Anyone can browse every page. An account is only needed to like,
  comment and save puzzle scores. (Set `REQUIRE_LOGIN=1` to go back to "log in to see anything".)
* **Admin:** created only with `flask --app app create-admin`. Run the same command again with
  the same username to reset your password. The admin password is never reset from the website.
* **Viewers:** sign up at `/register` (or with Google). Admin pages show "Only the site owner can open this page."
* **Keep me logged in:** ticked by default on the login page → visitors stay logged in for 30 days
  (Google sign-ins too). **You (admin) are never kept logged in** and are logged out after
  10 minutes of no activity ("Still there?" card 1 minute before). Change with `IDLE_TIMEOUT_MINUTES`.
* **Forgot password:** visitors press *Forgot password?* and type their username or email. You get a
  **Reset requested** badge at Admin → viewer accounts (and a Telegram message if set up). Press
  **Reset link**, copy the link and send it to them (WhatsApp / email). It works once, for 24 hours.
* **Admin → "viewer accounts"** lists every viewer: username, email, date joined, last login and
  number of logins. You can block or delete accounts there.
* Passwords are stored as one-way hashes (scrypt), so **nobody can read them, including you**.
* After 5 wrong passwords, an account is locked for 10 minutes.
* **Visitor counters (Admin hub) and Admin → Analytics:**
  * *Unique visitors* = members counted by account (phone + laptop = 1 person) **plus** guests
    counted by browser. The note under it splits members and guests.
  * *Total visits* = every visit. Coming back after 30 minutes of nothing = a new visit.
  * *Avg time per visitor* = time with a page open **and in use**, divided by visitors.
  * **Analytics** page: visitors per day, new vs returning, growth, time on site, average time,
    devices, where people came from (Instagram, Google, WhatsApp…), most viewed photos. 7/30/90 days, India time.
  * You and search-engine robots are never counted. No IP addresses are stored; a random number in
    a cookie (`xk_vid`) tells browsers apart. Code: `tracking.py`, `analytics.py`.
* **Puzzle:** anyone can play. Guests see their score with "log in to save it"; if they log in or
  sign up within 10 minutes, that score goes onto the leaderboard.
* **First-visit tour:** the first time someone opens the home page, a short guided tour points out
  the menu, Puzzle, Shop, photos, Log in and Contact. It shows once per browser; **Take the tour** in
  the footer replays it. Change the words in `static/js/tour.js`.
* **Share:** every photo has its own page, `/photo/<number>`. The **Share** button (in the viewer and
  on that page) opens the phone's share sheet or copies the link. WhatsApp/Instagram show the photo as a preview.
  `/sitemap.xml` lists every page for Google; `/robots.txt` keeps admin pages out and asks AI
  scrapers not to collect your photos.
* **Puzzle leaderboard** (below the puzzle): one row per person, showing their best game, updated
  every time they solve a puzzle. The server deals each shuffle and replays the moves to check the
  solve, so scores can't be faked. Scoring rules: `puzzle_score()` in `routes_public.py`.

* **Likes & comments:** in the full-screen photo viewer, everyone can tap ♥ (or double-tap the
  photo) and open 💬 to comment. The counts also show on the back of each photo card. People can
  delete their own comments; you can delete any comment (in the viewer or at Admin → Inbox).
  Comments are limited to 500 characters and 6 per minute per person.
* **Contact (top right of every page):** your Instagram icon and a **Contact** button. The panel
  shows your links and a message form (Feedback / Question / Work together). Messages arrive at
  **Admin → Inbox**, with a red counter in the top bar when you have new ones. Change the words,
  your email and the links in `site_settings.py` (`SOCIAL_LINKS`, `CONTACT_EMAIL`, `CONTACT_NOTE`,
  `FEEDBACK_TYPES`). To add YouTube or Facebook later, just paste the link into `SOCIAL_LINKS`.

* **On phones:** every page is built for phones (bottom menu, phones held sideways included).
  On the login page the photo wall follows the phone: tilt it to steer, wave it for a springy
  push. On iPhone, tap **Move the wall with your phone** once to allow it. The motion sensor
  only works on the live https site (and on `localhost`), not over plain http on your Wi-Fi.

* **Shop (🏪 in the menu):** one page, two tabs.
  * **Buy a photo:** visitors pick a photo, choose the licence (Personal / Social media / Commercial)
    and the file (web size or full resolution), type **what they'd like to pay** (or tick "suggest a
    price"), add a WhatsApp number and where they'll use it. No prices are shown on the site. You
    agree the price on WhatsApp, they pay by UPI, and you send the original file + a licence.
    Requests arrive at **Admin → Inbox → Orders** (WhatsApp button, status New → Price agreed →
    Paid → File sent). Switch the whole tab **on/off at Admin → Shop & gear**.
  * **My gear:** your gear with Amazon affiliate links and the required disclosure line. Add, edit,
    hide, reorder and delete items at **Admin → Shop & gear** (your own photo or an icon; optionally
    show the photos taken with that camera). Each "View on Amazon" click is counted.
  * Use the links from Amazon's **SiteStripe** bar so they carry your Associates tag. Only Amazon
    India links (amazon.in, amzn.to, amzn.in) are accepted.
  * Words for the licence choices, gear types and icons: `site_settings.py` (Shop section).
  * **My gear** has its own on/off switch too (same page). With both switched off, the Shop icon
    disappears from the menu for visitors (you still see it).
  * The full-screen photo viewer gets a **Buy** button while the Buy tab is on.

* **Copyright:** every page ends with "© 2027 lens_n_liners · All rights reserved" under
  "made with ❤", next to **Privacy** and **Terms** (`/privacy`, `/terms`). New uploads also get the
  notice written inside the image file (Artist + Copyright). For photos uploaded before this update,
  run once: `flask --app app stamp-copyright`. Change the wording in `site_settings.py`
  (`COPYRIGHT_TEXT`, `LEGAL_JURISDICTION`, `LEGAL_EFFECTIVE_DATE`).
* **Spam protection:** sign-up, feedback, forgot-password and order forms have a hidden "trap" field
  that only robots fill in; those submissions are silently thrown away.

### Instant alerts on Telegram (optional)
Get a phone notification for every new order, message and password-reset request.
1. In Telegram, message **@BotFather** → `/newbot` → copy the token it gives you.
2. Send any message to your new bot, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy the number after `"chat":{"id":`.
3. Add both to `instance/.env` (laptop and server) and restart:
   ```
   TELEGRAM_BOT_TOKEN=123456:ABC...
   TELEGRAM_CHAT_ID=123456789
   ```

### Sign in with Google (optional)
The "Continue with Google" button appears once you add two keys from Google. It's free.

1. Go to <https://console.cloud.google.com/>, create a project (e.g. `xkelet0n`).
2. Open **Google Auth Platform** (older name: *APIs & Services → OAuth consent screen*).
   Fill in the app name and your email, audience **External**, then **Publish app** so anyone can
   sign in (only name, email and profile picture are asked for, so Google doesn't need to review it).
3. **Clients → Create client → Web application**. Under **Authorised redirect URIs** add all of:
   * `http://127.0.0.1:5000/login/google/callback` (your laptop)
   * `https://yourdomain.in/login/google/callback`
   * `https://www.yourdomain.in/login/google/callback`
4. Copy the **Client ID** and **Client secret** into `instance/.env` (copy `.env.example` there first):
   ```
   GOOGLE_CLIENT_ID=1234-abc.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=GOCSPX-...
   ```
   Do the same on the server (`nano ~/xkelet0n/instance/.env`, then `sudo systemctl restart xkelet0n`).
   `instance/` is never put in GitHub or overwritten by updates, so the keys stay private.
5. On your laptop open the site at **http://127.0.0.1:5000** (not `localhost`), so it matches step 3.

Someone signing in with Google gets a viewer account (username from their email). If an account
with the same email already exists, Google sign-in is linked to it instead of making a second one.
Accounts that have used Google show a **Google** badge on the accounts page.

### Switches (optional)
Put these in `instance/.env` (on the server, the service file's values win):

| Setting | Default | Meaning |
|---|---|---|
| `REQUIRE_LOGIN` | `0` | `0` = anyone can browse (account only for likes, comments, puzzle scores). `1` = visitors must log in to see anything. |
| `ALLOW_REGISTRATION` | `1` | `0` turns off the sign-up page (only you can log in). |
| `SECURE_COOKIES` | `0` | Set to `1` when the site runs on https. |
| `SECRET_KEY` | auto | Created automatically in `instance/secret_key`. |
| `IDLE_TIMEOUT_MINUTES` | `10` | Log the **admin** out after this many minutes of no activity. `0` = never. |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | empty | Instant alerts on Telegram (see above). |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | empty | Turn on "Sign in with Google" (see above). |

---

## 5. Uploading photos

On the Admin page, choose the image, category, state and (optionally) city, then click **Publish**.

* Any size is fine (up to 40 MB). The site saves a 2400px version plus a thumbnail, so pages stay fast.
* If you leave the date empty, it's read from the photo itself.
* GPS location and other hidden metadata are removed from the published copies.
* Keep your original files on your own computer. The site doesn't store them.
