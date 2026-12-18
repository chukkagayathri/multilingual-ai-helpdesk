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
