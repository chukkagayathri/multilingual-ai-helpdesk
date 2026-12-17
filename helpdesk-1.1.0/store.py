"""Database access and ticket rules (routing, SLA)."""
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_THRESHOLD = 0.45
SLA_HOURS = {"urgent": 1, "high": 4, "normal": 24, "low": 72}
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def stamp(moment=None):
    return (moment or now()).strftime(TIME_FORMAT)


def parse(text):
    return datetime.strptime(text, TIME_FORMAT)


def connect(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init(connection):
    schema = Path(__file__).parent / "schema.sql"
    connection.executescript(schema.read_text(encoding="utf-8"))
    # Databases made by version 1.0.x have no assignee column; add it without losing data.
    if "assigned_to" not in [row[1] for row in connection.execute("PRAGMA table_info(tickets)")]:
        connection.execute("ALTER TABLE tickets ADD COLUMN assigned_to INTEGER REFERENCES users(id)")
        connection.commit()


def queue_id(connection, name):
    return connection.execute("SELECT id FROM queues WHERE name = ?", (name,)).fetchone()[0]


def route(connection, result):
    """Security goes straight to its rule; other unsure tickets go to triage."""
    threshold = float(connection.execute(
        "SELECT value FROM options WHERE name = 'threshold'").fetchone()[0])
    if result["category"] != "security" and result["category_confidence"] < threshold:
        return queue_id(connection, "triage")
    return connection.execute(
        "SELECT queue_id FROM rules WHERE category = ?", (result["category"],)).fetchone()[0]


def create_ticket(connection, classifier, name, email, subject, body):
    result = classifier.classify(f"{subject}\n{body}" if subject.strip() else body)
    # The subject is often English, so the body decides the language.
    language = classifier.classify(body)
    for key in ("language", "script", "language_confidence"):
        result[key] = language[key]
    created = now()
    queue = route(connection, result)
    values = {"customer_name": name, "customer_email": email, "subject": subject, **result,
              "queue_id": queue, "first_queue_id": queue, "created_at": stamp(created),
              "due_at": stamp(created + timedelta(hours=SLA_HOURS[result["urgency"]]))}
    columns = ", ".join(values)
    marks = ", ".join("?" * len(values))
    ticket_id = connection.execute(
        f"INSERT INTO tickets ({columns}) VALUES ({marks})", list(values.values())).lastrowid
    add_message(connection, ticket_id, "customer", name, body)
    return ticket_id


def add_message(connection, ticket_id, sender, author, body):
    connection.execute(
        "INSERT INTO messages (ticket_id, sender, author, body, created_at) VALUES (?, ?, ?, ?, ?)",
        (ticket_id, sender, author, body, stamp()))


def correct(connection, ticket_id, field, old, new, agent):
    connection.execute(
        "INSERT INTO corrections (ticket_id, field, old_value, new_value, agent, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)", (ticket_id, field, old, new, agent, stamp()))


def sla_label(ticket, at=None):
    """Time left for the first reply, or whether it was on time."""
    due = parse(ticket["due_at"])
    if ticket["first_reply_at"]:
        return "Replied in time" if parse(ticket["first_reply_at"]) <= due else "Replied late"
    seconds = int((due - (at or now())).total_seconds())
    hours, minutes = divmod(abs(seconds) // 60, 60)
    state = "left" if seconds >= 0 else "overdue"
    if hours >= 48:
        return f"{hours // 24}d {hours % 24:02d}h {state}"
    return f"{hours:02d}:{minutes:02d} {state}"
