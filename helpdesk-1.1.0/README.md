# Multilingual helpdesk 1.1.0

A helpdesk that accepts tickets in English, Hindi, Bangla, Hinglish and Banglish (romanised
Hindi and Bangla). It detects the language, category and urgency, routes each ticket to a
queue, drafts a reply in the customer's language and lets agents work tickets end to end.

## 1. Install
You need Python 3.10 or newer (python.org; on Windows tick "Add Python to PATH") and an
internet connection for the first run. Unzip the release, open a terminal in the folder and run:

    python run.py

(Use `python3` on macOS or Linux.) The first run takes a few minutes: it creates a private
`.venv` folder, installs the packages, loads the 600 sample tickets (`python run.py --samples 60` loads fewer), creates three staff accounts (one admin, two agents), and
prints their passwords (also saved in `logins.txt`). Then open **http://127.0.0.1:5000**
for the customer form, or **/login** for staff. Stop with Ctrl+C; run `python run.py` again to restart.

## 2. Configure the reply-draft model (optional)
Edit `settings.json` with any OpenAI-compatible chat endpoint, for example a local Ollama server:

    {"endpoint": "http://localhost:11434/v1/chat/completions", "model": "your-model-name",
     "api_key": "", "timeout": 60}

With an empty endpoint, or if the model fails, drafts come from fixed templates (one per
language form and category). With a remote endpoint the customer's message is sent to that
provider. Agents always edit and send replies themselves. Restart is not needed after editing.

## 3. Use
- **Customers** send a ticket at `/` and receive a number such as HD-00001. At `/track` they
  look a ticket up with its number and their email address, read the replies and send a follow-up.
- **Queues:** open a ticket, press *Suggest a reply*, edit it, *Send reply*; add internal notes;
  change queue, category, urgency or status. Every change is saved in the ticket history.
- **Search and assign:** the search box finds tickets by number, name, email, subject or text;
  *My tickets* lists what is assigned to you; *Assign to me* takes a ticket. The list shows the
  category, urgency and confidence; "Unsure" marks tickets below the triage threshold.
- **Import:** upload a JSON file of up to 1,000 email-style messages. Common field names are
  accepted (`from`/`sender`/`email`, `body`/`text`/`message`/`content`, optional `subject`),
  as are `Name <email>` senders, one message per line, or a list inside `{"emails": [...]}`.
  Messages that cannot be read are skipped and listed. Examples: `data/sample-import.json`
  (a few messages) and `data/sample-tickets-email.json` (all 600 sample tickets):
  `[{"from": "ravi@example.com", "subject": "Refund", "body": "Mujhe refund nahi mila"}]`
- **Reports:** volume by language and category, routing accuracy from agent corrections,
  response times, missed first-reply targets.
- **Admin rules** (admin only): category-to-queue rules, the triage threshold and the reroute audit.
- **Status:** counts of tickets, triage and overdue tickets, model setting; admins also see the recent log. `/health` returns `ok` for monitoring tools.
- **Password:** change your own password in the top bar.
- First-reply targets: urgent 1 hour, high 4, normal 24, low 72. "Send reply" saves the reply in
  the ticket; no email is sent.
- `python export_feedback.py` writes agent corrections to `data/feedback.csv`.

## 4. Test and measure
After the first run (Windows: `.venv\Scripts\python`, otherwise `.venv/bin/python`):

    .venv\Scripts\python -m pytest            (59 tests, about a minute)
    .venv\Scripts\python evaluate.py          (rewrites ACCURACY.md, about a minute)

## 5. Troubleshooting
- **python is not recognised:** reinstall Python with "Add Python to PATH", or try `py run.py`.
- **Install failed:** check the internet connection, delete the `.venv` folder, run again.
- **Port 5000 busy:** close the other program, or change the port at the end of `run.py`.
- **Cannot log in:** use the passwords in `logins.txt`. After 10 failures you are blocked for
  five minutes. Reset a password with
  `.venv\Scripts\python reset_password.py admin@example.com NewPassword123`.
- **"Too many tickets":** the public form allows 5 per minute per address.
- **Something broke:** open the Status page, or read `helpdesk.log` in this folder.
- **Lost everything / start fresh:** stop the app, delete `helpdesk.db` and `logins.txt`, run again.

## 6. Uninstall
Stop the app and delete this folder. Nothing is installed anywhere else.

## Accuracy
See `ACCURACY.md` (per language: 100 fresh tickets, 25 messy messages, and cross-validation on the 600
training tickets) and the limits below.

## Limitations
- All data is synthetic (300 different issue sentences, two wordings each). On 100 fresh
  tickets, language is 100% right, category 95-100% and urgency 65-85% (95-100% within one
  level). On completely new kinds of issue (cross-validation) category falls to about 62-71%
  and urgency to about 51-57%. Urgency is the weakest part. On 25 short messy messages
  category was right 22 times; Bangla was the weakest (3 of 5). Only security incidents are
  ever marked urgent. The language word lists and the messy set were written by the same author,
  so real-world accuracy may be lower.
- The Hindi and Bangla in the data and reply templates should be reviewed by a native speaker
  (`make_review_sheet.py` creates a sheet for this; it needs `pip install openpyxl`).
- Security keywords catch common attack words in all three languages, not every phrasing.
- Corrections are recorded and exportable; the models do not retrain from them.
- Runs on one computer with Flask's development server; not for public internet use.
  Rate limits reset when the app restarts. Timers update when a page is reloaded.
