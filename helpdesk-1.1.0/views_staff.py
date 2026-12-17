"""Pages for support staff: workspace, ticket actions, import, reports, status, password."""
import json
import logging
import time
from datetime import timedelta
from pathlib import Path

from flask import abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import importer
import store
from common import CATEGORIES, LIMITS, STATUSES, URGENCIES, category_label, language_label, parse_ticket_number, \
    ticket_number
from drafts import draft_reply
from version import __version__

log = logging.getLogger("helpdesk")
LIST_LIMIT = 100
ACTIVE, FINISHED = ("open", "pending"), ("resolved", "closed")
TICKET_SELECT = ("SELECT t.*, u.name AS assignee, "
                 "(SELECT body FROM messages WHERE ticket_id = t.id ORDER BY id LIMIT 1) AS preview "
                 "FROM tickets t LEFT JOIN users u ON u.id = t.assigned_to ")


def like_pattern(text):
    """Match text anywhere, treating %, _ and \\ in the search as ordinary characters."""
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def register(app, ctx):
    @app.route("/workspace")
    @ctx.login_required()
    def workspace():
        c = ctx.db()
        queues = c.execute(
            "SELECT q.id, q.name, COUNT(t.id) AS total FROM queues q LEFT JOIN tickets t "
            "ON t.queue_id = q.id AND t.status IN ('open', 'pending') GROUP BY q.id ORDER BY q.id").fetchall()
        ticket = None
        ticket_id = request.args.get("ticket", type=int)
        if ticket_id:
            ticket = c.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone() or abort(404)
        search = request.args.get("q", "").strip()[:100]
        mine = request.args.get("mine") == "1" and not search
        show = "closed" if request.args.get("show") == "closed" else "active"
        statuses = FINISHED if show == "closed" else ACTIVE
        selected = request.args.get("queue", type=int) or (ticket["queue_id"] if ticket else queues[0]["id"])

        if search:
            like = like_pattern(search)
            where = ("WHERE (t.id = ? OR t.customer_name LIKE ? ESCAPE '\\' OR t.customer_email LIKE ? ESCAPE '\\' "
                     "OR t.subject LIKE ? ESCAPE '\\' OR EXISTS (SELECT 1 FROM messages m WHERE m.ticket_id = t.id "
                     "AND m.body LIKE ? ESCAPE '\\'))")
            params = [parse_ticket_number(search) or 0, like, like, like, like]
            heading, keep = f"Search results for “{search}”", {"q": search}
        elif mine:
            where, params = "WHERE t.assigned_to = ? AND t.status IN (?, ?)", [g.user["id"], *statuses]
            heading, keep = "My tickets", {"mine": 1, "show": show}
        else:
            where, params = "WHERE t.queue_id = ? AND t.status IN (?, ?)", [selected, *statuses]
            name = next(q["name"] for q in queues if q["id"] == selected)
            heading, keep = f"{name.capitalize()} queue", {"queue": selected, "show": show}
        total = c.execute(f"SELECT COUNT(*) FROM tickets t {where}", params).fetchone()[0]
        tickets = c.execute(f"{TICKET_SELECT}{where} ORDER BY t.due_at LIMIT {LIST_LIMIT}", params).fetchall()

        messages, history = [], []
        if ticket:
            messages = c.execute("SELECT * FROM messages WHERE ticket_id = ? ORDER BY id", (ticket_id,)).fetchall()
            history = c.execute("SELECT * FROM corrections WHERE ticket_id = ? ORDER BY id", (ticket_id,)).fetchall()
        draft, source = None, None
        saved = session.pop("draft", None)
        if saved and saved[0] == ticket_id:
            draft, source = saved[1], saved[2]
        threshold = float(c.execute("SELECT value FROM options WHERE name = 'threshold'").fetchone()[0])
        staff = c.execute("SELECT id, name FROM users ORDER BY name").fetchall()
        return render_template("workspace.html", queues=queues, selected=selected, tickets=tickets, total=total,
                               ticket=ticket, messages=messages, history=history, show=show, draft=draft,
                               source=source, heading=heading, keep=keep, search=search, mine=mine,
                               threshold=threshold, staff=staff, limit=LIST_LIMIT)

    @app.post("/ticket/<int:ticket_id>/<action>")
    @ctx.login_required()
    def ticket_action(ticket_id, action):
        c = ctx.db()
        ticket = c.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone() or abort(404)
        agent = g.user["name"]
        if action == "draft":
            first = c.execute("SELECT body FROM messages WHERE ticket_id = ? ORDER BY id LIMIT 1", (ticket_id,)).fetchone()
            text, source = draft_reply(ticket, first["body"], ticket_number(ticket_id), ctx.settings)
            session["draft"] = [ticket_id, text, source]
        elif action in ("reply", "note"):
            body = request.form.get("body", "").strip()
            if not body or len(body) > LIMITS["message"]:
                flash("Write between 1 and 5000 characters.")
            else:
                with c:
                    store.add_message(c, ticket_id, "agent" if action == "reply" else "note", agent, body)
                    if action == "reply":
                        c.execute("UPDATE tickets SET first_reply_at = COALESCE(first_reply_at, ?), "
                                  "status = 'pending' WHERE id = ?", (store.stamp(), ticket_id))
                flash("Reply saved to the ticket." if action == "reply" else "Note added.")
        elif action == "assign":
            wanted = request.form.get("assignee", "")
            person = c.execute("SELECT id, name FROM users WHERE id = ?", (wanted,)).fetchone() if wanted else None
            if wanted and not person:
                abort(400)
            old = c.execute("SELECT name FROM users WHERE id = ?", (ticket["assigned_to"],)).fetchone()
            old_name, new_name = (old["name"] if old else "nobody"), (person["name"] if person else "nobody")
            if old_name != new_name:
                with c:
                    c.execute("UPDATE tickets SET assigned_to = ? WHERE id = ?", (person["id"] if person else None, ticket_id))
                    store.correct(c, ticket_id, "assignee", old_name, new_name, agent)
                log.info("%s assigned ticket %s to %s", agent, ticket_number(ticket_id), new_name)
            flash(f"Assigned to {new_name}." if person else "Ticket is now unassigned.")
        elif action == "update":
            queue = c.execute("SELECT * FROM queues WHERE id = ?", (request.form.get("queue", type=int),)).fetchone()
            category, urgency, status = (request.form.get(k) for k in ("category", "urgency", "status"))
            if not queue or category not in CATEGORIES or urgency not in URGENCIES or status not in STATUSES:
                abort(400)
            old_queue = c.execute("SELECT name FROM queues WHERE id = ?", (ticket["queue_id"],)).fetchone()[0]
            changes = (("queue", old_queue, queue["name"]), ("category", ticket["category"], category),
                       ("urgency", ticket["urgency"], urgency), ("status", ticket["status"], status))
            due = ticket["due_at"]
            if urgency != ticket["urgency"]:
                due = store.stamp(store.parse(ticket["created_at"]) + timedelta(hours=store.SLA_HOURS[urgency]))
            with c:
                for field, old, new in changes:
                    if old != new:
                        store.correct(c, ticket_id, field, old, new, agent)
                c.execute("UPDATE tickets SET queue_id = ?, category = ?, urgency = ?, status = ?, due_at = ? "
                          "WHERE id = ?", (queue["id"], category, urgency, status, due, ticket_id))
            log.info("%s updated ticket %s", agent, ticket_number(ticket_id))
            flash("Ticket updated.")
        else:
            abort(404)
        return redirect(url_for("workspace", ticket=ticket_id))

    @app.route("/import", methods=["GET", "POST"])
    @ctx.login_required()
    def import_tickets():
        error, created, skipped = None, [], []
        if request.method == "POST":
            upload = request.files.get("file")
            try:
                if upload is None:
                    raise importer.ImportProblem("Choose a JSON file first.")
                tickets, skipped = importer.parse(upload.read())
                if not tickets:
                    raise importer.ImportProblem("None of the messages could be used.")
                with ctx.db() as c:
                    created = [store.create_ticket(c, ctx.classifier, t["name"], t["email"], t["subject"], t["message"])
                               for t in tickets]
                log.info("%s imported %s tickets, skipped %s", g.user["email"], len(created), len(skipped))
            except importer.ImportProblem as problem:
                error = str(problem)
        return render_template("import.html", error=error, created=created, skipped=skipped,
                               first_ids=created[:20]), (400 if error else 200)

    @app.route("/reports")
    @ctx.login_required()
    def reports():
        c = ctx.db()
        by_language = [(language_label(name), total) for name, total in
                       c.execute("SELECT language, COUNT(*) FROM tickets GROUP BY language ORDER BY 2 DESC")]
        by_category = [(category_label(name), total) for name, total in
                       c.execute("SELECT category, COUNT(*) FROM tickets GROUP BY category ORDER BY 2 DESC")]
        # Accuracy counts only tickets an agent has handled (replied to or corrected). Assigning a
        # ticket to someone is not a correction.
        reviewed, rerouted = c.execute(
            "SELECT COUNT(*), COALESCE(SUM(id IN (SELECT ticket_id FROM corrections WHERE field = 'queue') "
            "AND queue_id != first_queue_id), 0) FROM tickets WHERE first_reply_at IS NOT NULL "
            "OR id IN (SELECT ticket_id FROM corrections WHERE field != 'assignee')").fetchone()
        everything = c.execute("SELECT * FROM tickets").fetchall()
        minutes = [(store.parse(t["first_reply_at"]) - store.parse(t["created_at"])).total_seconds() / 60
                   for t in everything if t["first_reply_at"]]
        missed = sum((store.parse(t["first_reply_at"]) if t["first_reply_at"] else store.now())
                     > store.parse(t["due_at"]) for t in everything)
        performance = [
            ("Routing accuracy (handled tickets)", f"{(reviewed - rerouted) / reviewed:.0%}" if reviewed else "No data yet"),
            ("Handled tickets", reviewed), ("Rerouted tickets", rerouted),
            ("Open tickets overdue now", sum(1 for t in everything if not t["first_reply_at"]
                                             and store.parse(t["due_at"]) < store.now())),
            ("Average first response", f"{sum(minutes) / len(minutes):.0f} min" if minutes else "No data yet"),
            ("SLA missed", missed)]
        return render_template("reports.html", by_language=by_language, by_category=by_category,
                               performance=performance)

    @app.route("/status")
    @ctx.login_required()
    def status():
        c = ctx.db()
        count = lambda sql: c.execute(sql).fetchone()[0]
        figures = [
            ("Tickets in total", count("SELECT COUNT(*) FROM tickets")),
            ("Open or pending", count("SELECT COUNT(*) FROM tickets WHERE status IN ('open', 'pending')")),
            ("Waiting in triage", count("SELECT COUNT(*) FROM tickets t JOIN queues q ON q.id = t.queue_id "
                                        "WHERE q.name = 'triage' AND t.status IN ('open', 'pending')")),
            ("Overdue, no reply yet", count("SELECT COUNT(*) FROM tickets WHERE first_reply_at IS NULL AND due_at < '%s'"
                                            % store.stamp())),
            ("Staff accounts", count("SELECT COUNT(*) FROM users")),
        ]
        try:
            configured = bool(json.loads(Path(ctx.settings).read_text(encoding="utf-8")).get("endpoint"))
        except (OSError, ValueError, AttributeError):
            configured = False
        figures += [("Reply drafts from", "a model endpoint" if configured else "templates (no model configured)"),
                    ("Version", __version__), ("Running for", f"{int((time.time() - ctx.started) // 60)} minutes")]
        tail = []
        if g.user["role"] == "admin" and ctx.log_file and Path(ctx.log_file).exists():
            tail = Path(ctx.log_file).read_text(encoding="utf-8").splitlines()[-25:]
        return render_template("status.html", figures=figures, tail=tail)

    @app.route("/password", methods=["GET", "POST"])
    @ctx.login_required()
    def password():
        error = None
        if request.method == "POST":
            new = request.form.get("new", "")
            if not check_password_hash(g.user["password_hash"], request.form.get("old", "")):
                error = "Your current password is wrong."
            elif len(new) < 10:
                error = "The new password must have at least 10 characters."
            else:
                with ctx.db() as c:
                    c.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                              (generate_password_hash(new), g.user["id"]))
                flash("Password changed.")
                return redirect(url_for("workspace"))
        return render_template("password.html", error=error), 400 if error else 200
