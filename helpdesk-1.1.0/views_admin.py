"""Admin-only pages: routing rules and the reroute audit."""
import logging

from flask import abort, flash, g, redirect, render_template, request, url_for

from common import CATEGORIES

log = logging.getLogger("helpdesk")


def register(app, ctx):
    @app.route("/rules", methods=["GET", "POST"])
    @ctx.login_required("admin")
    def rules():
        c = ctx.db()
        queues = c.execute("SELECT * FROM queues ORDER BY id").fetchall()
        if request.method == "POST":
            valid = {q["id"] for q in queues}
            threshold = request.form.get("threshold", type=int)
            chosen = {name: request.form.get(name, type=int) for name in CATEGORIES}
            if threshold is None or not 0 <= threshold <= 100 or not set(chosen.values()) <= valid:
                abort(400)
            with c:
                for name, queue in chosen.items():
                    c.execute("UPDATE rules SET queue_id = ? WHERE category = ?", (queue, name))
                c.execute("UPDATE options SET value = ? WHERE name = 'threshold'", (str(threshold / 100),))
            log.info("%s changed the routing rules", g.user["email"])
            flash("Rules saved. They apply to new tickets.")
            return redirect(url_for("rules"))
        current = dict(c.execute("SELECT category, queue_id FROM rules").fetchall())
        threshold = round(float(c.execute("SELECT value FROM options WHERE name = 'threshold'").fetchone()[0]) * 100)
        audit = c.execute("SELECT * FROM corrections WHERE field = 'queue' ORDER BY id DESC LIMIT 50").fetchall()
        return render_template("rules.html", queues=queues, current=current, threshold=threshold, audit=audit)
