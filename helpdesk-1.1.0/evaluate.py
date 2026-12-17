"""Accuracy per language. Two tests:
1. Grouped cross-validation on the 600 training tickets (an issue's copies are never split).
2. The 100 fresh tickets in data/holdout_tickets.json, never used for training."""
from pathlib import Path

from sklearn.model_selection import GroupKFold

from classifier import Classifier
from generate_data import build_tickets
from generate_holdout import build_holdout, build_messy
from store import DEFAULT_THRESHOLD

FIELDS = ("language", "category", "urgency")
LEVELS = {"low": 0, "normal": 1, "high": 2, "urgent": 3}
ORDER = ("en", "hi", "bn", "hinglish", "banglish")


def score(model, tickets):
    """Return {language: {field: (right, total)}} plus confident-ticket counts."""
    table = {}
    for ticket in tickets:
        result = model.classify(ticket["text"])
        row = table.setdefault(ticket["language"], {f: [0, 0] for f in (*FIELDS, "near", "sure", "sure_right")})
        for field in FIELDS:
            row[field][0] += result[field] == ticket[field]
            row[field][1] += 1
        row["near"][0] += abs(LEVELS[result["urgency"]] - LEVELS[ticket["urgency"]]) <= 1
        row["near"][1] += 1
        if result["category_confidence"] >= DEFAULT_THRESHOLD:
            row["sure"][1] += 1
            row["sure_right"][0] += result["category"] == ticket["category"]
    return table


def merge(a, b):
    for language, row in b.items():
        mine = a.setdefault(language, {k: [0, 0] for k in row})
        for key, (right, total) in row.items():
            mine[key][0] += right
            mine[key][1] += total
    return a


def cross_validate():
    tickets = build_tickets()
    groups = [t["group"] for t in tickets]
    table = {}
    for train, test in GroupKFold(n_splits=6).split(tickets, groups=groups):
        merge(table, score(Classifier([tickets[i] for i in train]), [tickets[i] for i in test]))
    return table


def holdout():
    return score(Classifier(), build_holdout())


def messy():
    return score(Classifier(), build_messy())


def sure_pct(row):
    return f"{row['sure_right'][0] / row['sure'][1]:.0%}" if row["sure"][1] else "-"


def render(table):
    pct = lambda pair: f"{pair[0] / pair[1]:.0%}" if pair[1] else "-"
    lines = ["| Language | Language | Category | Urgency | Urgency within one level | Tickets sent to triage "
             "| Category right when not in triage |", "|---|---|---|---|---|---|---|"]
    for language in ORDER:
        row = table[language]
        total = row["language"][1]
        triage = f"{total - row['sure'][1]} of {total}"
        lines.append(f"| {language} | {pct(row['language'])} | {pct(row['category'])} | {pct(row['urgency'])} "
                     f"| {pct(row['near'])} | {triage} | {sure_pct(row)} |")
    return "\n".join(lines)


if __name__ == "__main__":
    report = ("# Accuracy\n\nAll tickets are synthetic and the Hindi and Bangla were not checked by a native "
              "speaker, so real tickets may score differently. Triage threshold: "
              f"{DEFAULT_THRESHOLD:.0%} category confidence.\n\n"
              "## Test 1: 100 fresh tickets never used for training\n\n" + render(holdout()) +
              "\n\n## Test 2: 25 short, messy messages (typos, no punctuation), five per language form\n\n"
              "Written after the word lists, but by the same author, so treat it as a rough guide. "
              "Only five messages per row.\n\n" + render(messy()) +
              "\n\n## Test 3: cross-validation on the 600 training tickets (issues held out together)\n\n"
              + render(cross_validate()) + "\n")
    (Path(__file__).parent / "ACCURACY.md").write_text(report, encoding="utf-8")
    print(report)
