"""Export agent corrections as a CSV so they can be reviewed or added to training data.
Usage: python export_feedback.py   ->  data/feedback.csv"""
import csv
from pathlib import Path

import store

BASE = Path(__file__).parent


def export(database=BASE / "helpdesk.db", target=BASE / "data" / "feedback.csv"):
    connection = store.connect(database)
    rows = connection.execute(
        "SELECT c.created_at, c.ticket_id, c.field, c.old_value, c.new_value, c.agent, t.language, "
        "(SELECT body FROM messages WHERE ticket_id = t.id ORDER BY id LIMIT 1) AS text "
        "FROM corrections c JOIN tickets t ON t.id = c.ticket_id ORDER BY c.id").fetchall()
    with open(target, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time_utc", "ticket", "field", "was", "now", "agent", "language", "text"])
        writer.writerows([tuple(row) for row in rows])
    connection.close()
    return len(rows)


if __name__ == "__main__":
    print(f"Wrote {export()} corrections to data/feedback.csv")
