"""
Entry point for web servers.
  - DigitalOcean / any Linux server:  gunicorn wsgi:app   (see deploy/)
  - PythonAnywhere:                   the WSGI file imports `application` from here

BEHIND_PROXY=1 (set in deploy/xkelet0n.service) tells the site it sits behind Nginx,
so it trusts Nginx's "this visitor is on https" header. Without it, secure cookies
and full links (like the og:image preview) would think the site is on plain http.
"""
import os

from werkzeug.middleware.proxy_fix import ProxyFix

from app import app as application

if os.environ.get("BEHIND_PROXY") == "1":
    application.wsgi_app = ProxyFix(application.wsgi_app, x_for=1, x_proto=1, x_host=1)

app = application
