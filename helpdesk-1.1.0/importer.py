"""Read email-style JSON into ticket fields.

Accepts a list of messages, a list wrapped in an object (emails, messages, tickets, ...), a single
message, or one message per line. Several common field names are understood, and a message that
cannot be used is skipped and reported instead of rejecting the whole file."""
import json
import re

from common import LIMITS

MAX_MESSAGES = 1000
SENDER_KEYS = ("from", "sender", "email", "from_email", "customer_email", "reply_to", "author")
BODY_KEYS = ("body", "text", "message", "content", "description", "plain", "text_body", "plain_text")
SUBJECT_KEYS = ("subject", "title", "topic")
NAME_KEYS = ("name", "from_name", "customer_name", "sender_name")
LIST_KEYS = ("emails", "messages", "tickets", "items", "data", "results")
EMAIL = re.compile(r"[^@\s<>\"',;]+@[^@\s<>\"',;]+\.[^@\s<>\"',;]+")
UNKNOWN_SENDER = "unknown@import.invalid"


class ImportProblem(ValueError):
    """The whole file cannot be used; the message says why."""


def _text(item, keys):
    for key in keys:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _sender(item):
    """Return (name, email) from values such as 'a@b.in', 'Ravi <a@b.in>' or {'name': .., 'email': ..}."""
    name = _text(item, NAME_KEYS)
    for key in SENDER_KEYS:
        value = item.get(key)
        if isinstance(value, dict):
            name = name or _text(value, ("name", "display_name"))
            value = value.get("email") or value.get("address")
        if isinstance(value, str) and EMAIL.search(value):
            found = EMAIL.search(value)
            written_name = value[:found.start()].strip(" <\"'")
            return name or written_name, found.group()
    return name, ""


def _messages(raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ImportProblem("The file is not UTF-8 text. Save it as UTF-8 and try again.") from None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        try:  # one JSON message per line
            data = [json.loads(line) for line in text.splitlines() if line.strip()]
        except json.JSONDecodeError:
            raise ImportProblem("This is not valid JSON.") from None
    if isinstance(data, dict):
        wrapped = next((data[k] for k in LIST_KEYS if isinstance(data.get(k), list)), None)
        data = wrapped if wrapped is not None else ([data] if _text(data, BODY_KEYS) else None)
    if not isinstance(data, list) or not data:
        raise ImportProblem("No messages found. Use a list such as "
                            '[{"from": "a@b.in", "subject": "Hello", "body": "Text"}].')
    if len(data) > MAX_MESSAGES:
        raise ImportProblem(f"Too many messages ({len(data)}). The limit is {MAX_MESSAGES} per file.")
    return data


def parse(raw):
    """Return (tickets, skipped). tickets are dicts with name, email, subject and message."""
    tickets, skipped = [], []
    for position, item in enumerate(_messages(raw), 1):
        if not isinstance(item, dict):
            skipped.append(f"Message {position}: not an object.")
            continue
        body = _text(item, BODY_KEYS)
        if not body:
            skipped.append(f"Message {position}: no message text.")
            continue
        name, email = _sender(item)
        subject = _text(item, SUBJECT_KEYS) or body.splitlines()[0][:60]
        tickets.append({"name": (name or email.split("@")[0] or "Unknown sender")[:LIMITS["name"]],
                        "email": (email or UNKNOWN_SENDER)[:LIMITS["email"]],
                        "subject": subject[:LIMITS["subject"]],
                        "message": body[:LIMITS["message"]]})
    return tickets, skipped
