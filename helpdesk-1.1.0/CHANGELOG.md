# Changelog

## 1.1.0
- Importer accepts common field names, `Name <email>` senders, wrapped lists, JSON lines, a missing subject, and up to 1,000 messages; unreadable rows are skipped and reported.
- All 600 sample tickets load by default (`--samples N` for fewer); `data/sample-tickets-email.json` added.
- Security detection widened (compromised, trojan, DDoS, "without permission", leaked data, Hindi/Bangla/romanised forms); "water leak" and "memory leak" no longer raise alarms. Only security incidents are urgent.
- Training data now 300 distinct issue sentences; fresh test set, 25 messy messages and cross-validation reported in ACCURACY.md, with urgency "within one level".
- Agent screens: "Security incident" label, confidence in the queue list, "Unsure" tag, search, My tickets, assign to me (not counted in routing accuracy).
- Customers can look up a ticket by number and email at `/track` and send a follow-up.
- Code split into modules (app, views_public, views_staff, views_admin, importer, common). Old 1.0.x databases are upgraded automatically. 59 tests.

## 1.0.1
- Logging to the console and `helpdesk.log` (ticket text is never logged).
- `/health` for monitoring and a staff Status page; unexpected errors show a clear page and are logged.
- Removed an unused import and parameter. 41 tests.

## 1.0.0 (day 5)
- First release: documentation, troubleshooting, uninstall and limits written up.
- Version number in the page footer and start-up message; page titles and an icon.
- reset_password.py, make_review_sheet.py (native-speaker review sheet for 20 drafts).
- 38 tests.

## 0.5.0 (day 4)
- Security headers and a strict content policy; no inline scripts or styles.
- Session key kept between restarts; friendly error pages; change-password page.
- Clear install errors and a Python version check in run.py.
- 37 tests covering detection, routing rules, SLA logic, roles, rate limits and escaping.

## 0.4.0 (day 3)
- Reply drafts are specific to category and language form (25 templates); agents edit before sending.
- Model endpoint path tested against a fake server, with fallback to templates.
- Overdue tickets are highlighted; long delays shown in days.
- Reports show open tickets overdue now.

## 0.3.0 (day 2)
- Romanised word lists fix Hinglish/Banglish detection; Bangla full stop no longer read as Hindi.
- 100 fresh test tickets and a per-language accuracy table (ACCURACY.md).
- Wider security vocabulary in the three languages.
- Corrections export (export_feedback.py).

## 0.2.0
- Language, category and urgency classification, routing and triage.
- Agent workspace with notes, statuses, SLA timers and editable reply drafts.
- Logins and roles, JSON import, routing rules, reroute audit and reports.
- CSRF protection, input checks, rate limits, tests and accuracy report.

## 0.1.0
- Sample tickets, data model and ticket form.
