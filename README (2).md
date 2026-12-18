# Multilingual Helpdesk

A helpdesk for tickets written in **English, Hindi, Bangla, Hinglish and Banglish** (romanised Hindi and Bangla). It detects the language, category and urgency of each ticket, routes it to a queue, drafts a reply in the customer's language, and lets agents work the ticket end to end.

Built as a 5-day project: *Hindi, Bangla and English helpdesk with automatic routing*. Version 1.1.0.

## Features
- **Public ticket form** and **JSON import** of email-style messages (up to 1,000 at once; common field names accepted). Every ticket gets a number such as `HD-00001`.
- **Customer lookup** at `/track`: ticket number plus email shows the status and replies, and allows a follow-up.
- **Detection** of language form, category (billing, technical, security incident, account, other) and urgency, each with a confidence score.
- **Security incidents** (hacked account, ransomware, phishing, leaked data and similar, in all three languages) are always urgent and go to the security queue.
- **Editable routing rules** (category to queue) and a **triage queue** for tickets below the confidence threshold (default 45%).
- **Agent workspace:** queues, search, "My tickets", assign, ticket thread, internal notes, statuses and SLA timers (first reply: urgent 1 h, high 4 h, normal 24 h, low 72 h).
- **Reply drafts** in the customer's language (25 templates, or any OpenAI-compatible model). Agents always edit before sending.
- **Corrections and audit:** every reroute or change is saved in the ticket history and feeds the routing-accuracy report.
- **Reports:** volume by language and category, routing accuracy, response times, overdue tickets.
- **Security and operations:** logins with admin and agent roles, hashed passwords, CSRF protection, rate limits, strict content policy, logging, `/health` and a staff status page.

## Install
You need Python 3.10 or newer and an internet connection for the first run.

    python run.py

Use `python3` on macOS or Linux. The first run creates a private `.venv`, installs the packages, loads the 600 sample tickets (`python run.py --samples 60` loads fewer), creates three staff accounts and prints their passwords (also saved in `logins.txt`).

Then open http://127.0.0.1:5000 for the customer form, or `/login` for staff. Stop with Ctrl+C; run `python run.py` again to restart.

## Configure the reply-draft model (optional)
Edit `settings.json` with any OpenAI-compatible chat endpoint, for example a local Ollama server:

    {"endpoint": "http://localhost:11434/v1/chat/completions", "model": "your-model-name",
     "api_key": "", "timeout": 60}

With an empty endpoint, or if the model fails, drafts come from fixed templates. With a remote endpoint the customer's message is sent to that provider. Do not commit a real API key.

## Use
- **Customers:** send a ticket at `/`; look it up at `/track`.
- **Agents:** open a queue or search, open a ticket, press *Suggest a reply*, edit, then *Send reply* (saved in the ticket; no email is sent). Add internal notes, assign, change queue, category, urgency or status.
- **Import:** upload JSON such as `data/sample-import.json`, or all 600 samples from `data/sample-tickets-email.json`.
- **Admin:** `/rules` for routing rules, threshold and reroute audit.
- `python export_feedback.py` writes agent corrections to `data/feedback.csv`.
- `python reset_password.py admin@example.com NewPassword123` resets a password.

## Test and measure
After the first run (Windows: `.venv\Scripts\python`, otherwise `.venv/bin/python`):

    python -m pytest          # 59 tests
    python evaluate.py        # rewrites ACCURACY.md

## Accuracy
Full per-language tables are in [`ACCURACY.md`](ACCURACY.md). In short:

| Test | Language | Category | Urgency |
|---|---|---|---|
| 100 fresh tickets | 100% | 95-100% | 65-85% |
| Cross-validation on new kinds of issue | 100% | 62-71% | 51-57% |

All data is synthetic and the Hindi and Bangla have **not** been checked by a native speaker. Urgency is the weakest part. Real tickets may score lower.

## Troubleshooting
- **python is not recognised:** reinstall Python with "Add Python to PATH", or try `py run.py`.
- **Install failed:** check the internet connection, delete `.venv`, run again.
- **Port 5000 busy:** close the other program or change the port at the end of `run.py`.
- **Cannot log in:** use the passwords in `logins.txt`; after 10 failures you are blocked for five minutes. Reset with `reset_password.py`.
- **Something broke:** open the Status page or read `helpdesk.log`.
- **Start fresh:** stop the app, delete `helpdesk.db` and `logins.txt`, run again.

## Uninstall
Stop the app and delete the folder. Nothing is installed anywhere else.

## Limitations
- Synthetic, template-based data; real-world accuracy will differ.
- Corrections are recorded and exportable, but the models do not retrain from them.
- Runs on one computer with Flask's development server; not for public internet use. Rate limits reset on restart, and timers update when a page is reloaded.
- The model-draft path was only tested against a fake local server.

See [`CHANGELOG.md`](CHANGELOG.md) for the version history.
