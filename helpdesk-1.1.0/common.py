"""Shared constants and small helpers."""
import re

CATEGORIES = ("billing", "technical", "security", "account", "other")
CATEGORY_LABELS = {"billing": "Billing", "technical": "Technical", "security": "Security incident",
                   "account": "Account", "other": "Other"}
LANGUAGE_LABELS = {"en": "English", "hi": "Hindi", "bn": "Bangla", "hinglish": "Hinglish", "banglish": "Banglish"}
URGENCIES = ("urgent", "high", "normal", "low")
STATUSES = ("open", "pending", "resolved", "closed")
PUBLIC_STATUS = {"open": "Received", "pending": "We have replied", "resolved": "Resolved", "closed": "Closed"}
LIMITS = {"name": 100, "email": 200, "subject": 200, "message": 5000}


def ticket_number(ticket_id):
    return f"HD-{ticket_id:05d}"


def parse_ticket_number(text):
    """Read 'HD-00012', 'hd 12' or '12' as the ticket id 12; None if it is not a number."""
    found = re.fullmatch(r"\s*(?:hd[-\s]?)?0*(\d{1,9})\s*", str(text or ""), re.IGNORECASE)
    return int(found.group(1)) if found else None


def category_label(category):
    return CATEGORY_LABELS.get(category, str(category).capitalize())


def language_label(language):
    return LANGUAGE_LABELS.get(language, str(language))


def percent(value):
    return f"{value * 100:.0f}%"


def clean(values):
    """Validate a ticket. Return (fields, error message or None)."""
    fields = {k: str(values.get(k) or "").strip() for k in LIMITS}
    if not all(fields.values()):
        return fields, "Please fill in every field."
    if any(len(fields[k]) > limit for k, limit in LIMITS.items()):
        return fields, "One of the fields is too long."
    if "@" not in fields["email"]:
        return fields, "Please enter a valid email address."
    return fields, None
