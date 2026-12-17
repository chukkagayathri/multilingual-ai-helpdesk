"""Multilingual helpdesk: application factory. The pages live in views_public, views_staff and views_admin."""
import logging
import secrets
import time
from collections import defaultdict, deque
from functools import wraps
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, abort, g, redirect, render_template, request, session, url_for

import store
import views_admin
import views_public
import views_staff
from classifier import Classifier
from common import (CATEGORIES, STATUSES, URGENCIES, category_label, language_label, percent,
                    ticket_number)
from version import __version__

BASE = Path(__file__).parent
log = logging.getLogger("helpdesk")


def load_secret(path):
    """Keep the session key between restarts so staff are not logged out."""
    path = Path(path)
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


def setup_logging(log_file):
    """Log to the console and, for real runs, to a rotating file. Ticket text is never logged."""
    log.setLevel(logging.INFO)
    form = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    if not any(getattr(h, "_helpdesk", False) for h in log.handlers):
        console = logging.StreamHandler()
        console.setFormatter(form)
        console._helpdesk = True
        log.addHandler(console)
    if log_file and not any(getattr(h, "baseFilename", None) == str(Path(log_file).resolve()) for h in log.handlers):
        handler = RotatingFileHandler(log_file, maxBytes=500_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(form)
        log.addHandler(handler)


class Context:
    """What every views module needs: database access, the classifier, settings and rate limits."""

    def __init__(self, database, settings, classifier, log_file):
        self.database, self.settings, self.classifier, self.log_file = database, settings, classifier, log_file
        self.started = time.time()
        self.recent = defaultdict(deque)

    def db(self):
        if "db" not in g:
            g.db = store.connect(self.database)
        return g.db

    def limited(self, bucket, maximum, seconds):
        """Sliding-window limit per visitor address."""
        calls = self.recent[bucket, request.remote_addr]
        while calls and calls[0] < time.monotonic() - seconds:
            calls.popleft()
        if len(calls) >= maximum:
            return True
        calls.append(time.monotonic())
        return False

    def login_required(self, role=None):
        def decorate(view):
            @wraps(view)
            def wrapped(*args, **kwargs):
                if not g.user:
                    return redirect(url_for("login"))
                if role and g.user["role"] != role:
                    abort(403)
                return view(*args, **kwargs)
            return wrapped
        return decorate


def create_app(database=BASE / "helpdesk.db", settings=BASE / "settings.json", secret=None, log_file=None):
    setup_logging(log_file)
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secret or load_secret(Path(database).parent / ".secret_key"),
                      MAX_CONTENT_LENGTH=4 * 1024 * 1024, SESSION_COOKIE_SAMESITE="Lax")
    connection = store.connect(database)
    store.init(connection)
    connection.close()
    ctx = Context(database, settings, Classifier(), log_file)

    @app.teardown_appcontext
    def close_db(_error):
        if "db" in g:
            g.db.close()

    @app.before_request
    def protect():
        session.setdefault("csrf", secrets.token_hex(16))
        sent = request.form.get("csrf", "")
        if request.method == "POST" and not secrets.compare_digest(sent.encode(), session["csrf"].encode()):
            abort(400, "This form has expired. Go back, reload the page and try again.")
        g.user = None
        if "user_id" in session:
            g.user = ctx.db().execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

    app.jinja_env.globals.update(
        version=__version__, number=ticket_number, sla=store.sla_label, categories=CATEGORIES,
        urgencies=URGENCIES, statuses=STATUSES, label=category_label, language_name=language_label,
        pct=percent)

    @app.after_request
    def add_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; script-src 'none'; frame-ancestors 'none'; form-action 'self'")
        if request.path not in ("/", "/received"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def friendly_error(error):
        notes = {400: "That request could not be used. Go back, reload the page and try again.",
                 403: "You do not have permission to open this page.",
                 404: "This page does not exist.", 413: "That file is too large (limit 4 MB).",
                 500: "Something went wrong on our side. It has been logged; please try again."}
        if error.code == 500:
            log.error("Unhandled error on %s %s", request.method, request.path,
                      exc_info=getattr(error, "original_exception", None))
        custom = error.code == 400 and error.description != error.__class__.description
        return render_template("error.html", code=error.code,
                               message=error.description if custom else notes[error.code]), error.code

    views_public.register(app, ctx)
    views_staff.register(app, ctx)
    views_admin.register(app, ctx)
    return app
