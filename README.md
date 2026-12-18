# Multilingual Helpdesk 1.1.0

A helpdesk for tickets in English, Hindi, Bangla, Hinglish and Banglish (romanised Hindi and Bangla). It detects the language, category and urgency of each ticket, routes it to a queue, drafts a reply in the customer's language and lets agents work tickets end to end.

## 1. Install
You need Python 3.10 or newer (python.org; on Windows tick "Add Python to PATH") and an internet connection for the first run. Unzip the release, open a terminal in the folder and run:

    python run.py

(Use `python3` on macOS or Linux.) The first run takes a few minutes. It creates a private `.venv` folder, installs the packages, loads the 600 sample tickets, creates three staff accounts (one admin, two agents) and prints their passwords (also saved in `logins.txt`).

Then open http://127.0.0.1:5000 for the customer form, or /login for staff. Stop with Ctrl+C. Run `python run.py` again to restart.

`python run.py --samples 60` loads only 60 sample tickets.

## 2. Configure
Reply drafts work without any setup, using fixed templates. To use a language model, edit `settings.json` with any OpenAI-compatible chat endpoint, for example a local Ollama server:

    {"endpoint": "http://localhost:11434/v1/chat/completions", "model": "your-model-name",
     "api_key": "", "timeout": 60}

- With an empty endpoint, or if the model fails, drafts come from templates.
- With a remote endpoint, the customer's message is sent to that provider.
- Agents always edit and send replies themselves. No restart is needed after editing.
- The triage threshold (default 45%) and the routing rules are changed in the app at /rules (admin only).

## 3. Use
- **Customers:** send a ticket at `/` and get a number such as HD-00001. At `/track`, enter the number and your email to see the status and replies, and to send a follow-up.
- **Queues:** open a ticket, press *Suggest a reply*, edit it, then *Send reply*. Add internal notes. Change queue, category, urgency or status. Every change is saved in the ticket history.
- **Search and assign:** the search box finds tickets by number, name, email, subject or text. *My tickets* shows what is assigned to you. *Assign to me* takes a ticket.
- **Confidence:** the list shows category and urgency with confidence. "Unsure" marks tickets below the triage threshold.
- **Import:** upload a JSON file of up to 1,000 email-style messages. Common field names are accepted (`from`, `sender`, `email`; `body`, `text`, `message`, `content`; `subject` is optional), as are `Name <email>` senders, one message per line, or a list inside `{"emails": [...]}`. Messages that cannot be read are skipped and listed. Examples: `data/sample-import.json` and `data/sample-tickets-email.json`.
- **Reports:** volume by language and category, routing accuracy from agent corrections, response times, overdue tickets.
- **Admin rules:** category-to-queue rules, the triage threshold and the reroute audit.
- **Status:** ticket counts, triage and overdue tickets, model setting. `/health` returns `ok` for monitoring tools.
- **First-reply targets:** urgent 1 hour, high 4, normal 24, low 72. "Send reply" saves the reply in the ticket; no email is sent.
- **Security incidents:** hacked-account or ransomware tickets are marked urgent and go to the security queue.
- `python export_feedback.py` writes agent corrections to `data/feedback.csv`.

## 4. Troubleshoot
- **python is not recognised:** reinstall Python with "Add Python to PATH", or try `py run.py`.
- **Install failed:** check the internet connection, delete the `.venv` folder, run again.
- **Port 5000 busy:** close the other program, or change the port at the end of `run.py`.
- **Cannot log in:** use the passwords in `logins.txt`. After 10 failures you are blocked for five minutes. Reset a password with `.venv\Scripts\python reset_password.py admin@example.com NewPassword123` (on macOS or Linux, `.venv/bin/python`).
- **"Too many tickets":** the public form allows 5 per minute per address.
- **Something broke:** open the Status page, or read `helpdesk.log` in this folder.
- **Lost everything / start fresh:** stop the app, delete `helpdesk.db` and `logins.txt`, run again.

To run the tests (59) or rebuild the accuracy table:

    .venv\Scripts\python -m pytest
    .venv\Scripts\python evaluate.py

## 5. Uninstall
Stop the app and delete this folder. Nothing is installed anywhere else.

## Accuracy and limits
Per-language tables are in `ACCURACY.md`. On 100 fresh tickets, language is 100% right, category 95-100% and urgency 65-85%. On completely new kinds of issue category falls to about 62-71% and urgency to about 51-57%.

- All data is synthetic. The Hindi and Bangla have not been checked by a native speaker.
- Corrections are recorded and exportable; the models do not retrain from them.
- Runs on one computer with Flask's development server; not for public internet use. Rate limits reset on restart. Timers update when a page is reloaded.
- The model-draft path was only tested against a fake local server.
# Final summary for reviewers: Multilingual Helpdesk 1.1.0

**Project:** Hindi, Bangla and English helpdesk with automatic routing
**Release:** helpdesk-1.1.0.zip (source, README and CHANGELOG included)

## What it does
Customers send a ticket through a web form, or an agent imports email-style JSON. Each ticket gets a number (HD-00001) and is analysed for language form (English, Hindi, Bangla, Hinglish, Banglish), category (billing, technical, security incident, account, other) and urgency, each with a confidence score. It is routed to a queue by editable rules. Tickets below the confidence threshold go to a triage queue. Hacked-account and ransomware tickets are always urgent and go to the security queue.

Agents work tickets in a workspace with queues, search, assignment, a ticket thread, internal notes, statuses and SLA timers. A reply draft in the customer's language is written for them. The agent edits it before sending. Every reroute is saved in the ticket history and feeds the routing-accuracy report. Customers can look up a ticket by number and email and send a follow-up.

## How to run it
`python run.py` (Python 3.10+). It installs the packages in a private folder, loads the 600 sample tickets, creates three staff accounts and prints the passwords. Details for install, configure, use, troubleshoot and uninstall are in README.md.

## Checks against the brief
| Brief item | Where to see it |
|---|---|
| 600 labelled sample tickets, five language forms, with urgency | `data/tickets.json`; all load by default |
| Language detection of at least 95% | 100% on 100 fresh tickets (ACCURACY.md) |
| Hack or ransomware ticket gives urgent and security queue | Send "my account was hacked" (also in Hindi, Bangla, Hinglish) |
| Reroute shows in ticket history and routing-accuracy report | Change a ticket's queue, then open its history and /reports |
| Works on new data | Import any JSON of messages at /import; common field names accepted |
| Logins, roles, rate limit, input validation | Admin and agent roles; 5 tickets a minute on the public form |
| Logs and health view | `helpdesk.log`, `/health`, staff Status page |
| Tests | 59 automated tests |

## Accuracy
| Test | Language | Category | Urgency |
|---|---|---|---|
| 100 fresh tickets | 100% | 95-100% | 65-85% |
| Cross-validation, new kinds of issue | 100% | 62-71% | 51-57% |

Per-language tables are in ACCURACY.md.

## Known limits
- All data is synthetic and template-based, so real tickets may score lower. Urgency is the weakest part.
- The Hindi and Bangla text and reply templates have not been checked by a native speaker (review sheet prepared).
- Reply drafts use fixed templates unless a model endpoint is set in settings.json. The model path was tested only against a fake local server.
- Corrections are recorded and exportable, but the models do not retrain from them.
- Runs on Flask's development server on one computer. Timers update on page reload. "Send reply" saves the reply in the ticket and sends no email.
- The clean-machine install from the README has been tested by the author on: [fill in your machine and Python version and how long it took].

## Version history
See CHANGELOG.md (0.2.0 through 1.1.0).
