"""Pages for customers and the login pages: ticket form, ticket tracking, login, health check."""
import logging

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import store
from common import LIMITS, PUBLIC_STATUS, clean, parse_ticket_number, ticket_number
from version import __version__

log = logging.getLogger("helpdesk")


def register(app, ctx):
    @app.route("/", methods=["GET", "POST"])
    def submit():
        form, error, status = {k: "" for k in LIMITS}, None, 200
        if request.method == "POST":
            form, error = clean(request.form)
            status = 400 if error else 200
            if not error and ctx.limited("form", 5, 60):
                error, status = "Too many tickets. Please wait a minute and try again.", 429
            if not error:
                with ctx.db() as c:
                    ticket_id = store.create_ticket(c, ctx.classifier, form["name"], form["email"],
                                                    form["subject"], form["message"])
                session["last_ticket"] = ticket_id
                log.info("Ticket %s created from the web form", ticket_number(ticket_id))
                return redirect(url_for("received"))
        return render_template("submit.html", form=form, error=error), status

    @app.route("/received")
    def received():
        if "last_ticket" not in session:
            return redirect(url_for("submit"))
        return render_template("received.html", ticket_id=session["last_ticket"])

    def own_ticket(number, email):
        """The ticket with this number and customer email, or None. Both must match."""
        ticket_id = parse_ticket_number(number)
        if not ticket_id or "@" not in (email or ""):
            return None
        return ctx.db().execute("SELECT * FROM tickets WHERE id = ? AND lower(customer_email) = lower(?)",
                                (ticket_id, email.strip())).fetchone()

    def show_ticket(ticket, number, email, error=None, status=200):
        messages = ctx.db().execute("SELECT * FROM messages WHERE ticket_id = ? AND sender != 'note' ORDER BY id",
                                    (ticket["id"],)).fetchall()
        return render_template("track.html", ticket=ticket, messages=messages, ticket_ref=number, email=email,
                               state=PUBLIC_STATUS[ticket["status"]], error=error), status

    @app.route("/track", methods=["GET", "POST"])
    def track():
        """Customers look up a ticket with its number and their email address."""
        if request.method == "GET":
            return render_template("track.html", ticket=None, ticket_ref="", email="", error=None)
        number, email = request.form.get("number", ""), request.form.get("email", "")
        if ctx.limited("track", 20, 60):
            return render_template("track.html", ticket=None, ticket_ref=number, email=email,
                                   error="Too many lookups. Please wait a minute."), 429
        ticket = own_ticket(number, email)
        if not ticket:  # one message for both cases, so numbers cannot be guessed
            return render_template("track.html", ticket=None, ticket_ref=number, email=email,
                                   error="No ticket matches that number and email address."), 404
        return show_ticket(ticket, number, email)

    @app.post("/track/reply")
    def track_reply():
        number, email = request.form.get("number", ""), request.form.get("email", "")
        body = request.form.get("body", "").strip()
        if ctx.limited("track", 20, 60):
            return render_template("track.html", ticket=None, ticket_ref=number, email=email,
                                   error="Too many requests. Please wait a minute."), 429
        ticket = own_ticket(number, email)
        if not ticket:
            return render_template("track.html", ticket=None, ticket_ref=number, email=email,
                                   error="No ticket matches that number and email address."), 404
        if not body or len(body) > LIMITS["message"]:
            return show_ticket(ticket, number, email, "Write between 1 and 5000 characters.", 400)
        with ctx.db() as c:
            store.add_message(c, ticket["id"], "customer", ticket["customer_name"], body)
            c.execute("UPDATE tickets SET status = 'open' WHERE id = ?", (ticket["id"],))
        log.info("Customer follow-up on ticket %s", ticket_number(ticket["id"]))
        flash("Your message was added to the ticket.")
        ticket = ctx.db().execute("SELECT * FROM tickets WHERE id = ?", (ticket["id"],)).fetchone()
        return show_ticket(ticket, number, email)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            if ctx.limited("login", 10, 300):
                return render_template("login.html", error="Too many attempts. Wait five minutes."), 429
            user = ctx.db().execute("SELECT * FROM users WHERE email = ?",
                                    (request.form.get("email", "").strip().lower(),)).fetchone()
            if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
                session.clear()
                session["user_id"] = user["id"]
                log.info("Login: %s", user["email"])
                return redirect(url_for("workspace"))
            log.warning("Failed login for %s from %s", request.form.get("email", "")[:100], request.remote_addr)
            error = "Wrong email or password."
        return render_template("login.html", error=error), 401 if error else 200

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/health")
    def health():
        """For monitoring: 200 when the database answers, 503 otherwise."""
        try:
            ctx.db().execute("SELECT 1").fetchone()
            return {"status": "ok", "version": __version__}
        except Exception:  # any failure means "not healthy"
            log.exception("Health check failed")
            return {"status": "database unavailable", "version": __version__}, 503
