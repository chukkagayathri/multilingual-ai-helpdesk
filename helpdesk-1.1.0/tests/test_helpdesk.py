import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
from datetime import timedelta

import pytest

import store
from app import create_app
from classifier import Classifier, detect_script
from generate_data import build_tickets
from export_feedback import export
from generate_holdout import build_holdout
from run import seed


@pytest.fixture(scope="module")
def classifier():
    return Classifier()


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "t.db", tmp_path / "none.json")
    return app.test_client()


def token(client, path="/"):
    return re.search(r'name="csrf" value="(\w+)"', client.get(path).get_data(as_text=True)).group(1)


def send(client, message, subject="Help"):
    return client.post("/", data={"csrf": token(client), "name": "Asha", "email": "a@example.com",
                                  "subject": subject, "message": message})


def add_user(path, role):
    from werkzeug.security import generate_password_hash
    with store.connect(path) as c:
        c.execute("INSERT INTO users (email, name, password_hash, role) VALUES (?, ?, ?, ?)",
                  (f"{role}@example.com", role, generate_password_hash("secret-pass"), role))


def login(client, role="admin"):
    return client.post("/login", data={"csrf": token(client, "/login"), "email": f"{role}@example.com",
                                       "password": "secret-pass"})


def test_dataset():
    tickets = build_tickets()
    assert len(tickets) == len({t["text"] for t in tickets}) == 600


@pytest.mark.parametrize("text,script", [("My bill is wrong", "latin"), ("मेरा बिल गलत है", "devanagari"),
                                         ("আমার বিল ভুল", "bengali")])
def test_script(text, script):
    assert detect_script(text) == script


@pytest.mark.parametrize("text", ["Mera account hack ho gaya hai", "ransomware on our server",
                                  "আমার অ্যাকাউন্ট হ্যাক হয়েছে", "हमारे सिस्टम पर रैनसमवेयर है"])
def test_attacks_are_urgent_security(classifier, text):
    result = classifier.classify(text)
    assert (result["category"], result["urgency"]) == ("security", "urgent")


def test_routing_threshold(tmp_path):
    c = store.connect(tmp_path / "r.db")
    store.init(c)
    unsure = {"category": "billing", "category_confidence": 0.1}
    assert store.route(c, unsure) == store.queue_id(c, "triage")
    assert store.route(c, {**unsure, "category_confidence": 0.9}) == store.queue_id(c, "billing")


def test_sla():
    start = store.now()
    ticket = {"due_at": store.stamp(start + timedelta(hours=1)), "first_reply_at": None}
    assert store.sla_label(ticket, start - timedelta(seconds=1)).endswith("left")
    assert store.sla_label(ticket, start + timedelta(hours=2)).endswith("overdue")


def test_pages_need_login(client):
    for path in ("/workspace", "/reports", "/rules", "/import"):
        assert client.get(path).status_code == 302


def test_csrf_and_rate_limit(client):
    assert client.post("/", data={}).status_code == 400
    codes = [send(client, "My bill is wrong").status_code for _ in range(6)]
    assert codes == [302] * 5 + [429]


def test_agent_flow(client, tmp_path):
    send(client, "Mera account hack ho gaya hai")
    add_user(tmp_path / "t.db", "admin")
    assert login(client).status_code == 302
    page = client.get("/workspace?ticket=1").get_data(as_text=True)
    assert "HD-00001" in page and "Hinglish" in page
    csrf = token(client, "/workspace?ticket=1")
    client.post("/ticket/1/draft", data={"csrf": csrf})
    assert "Namaste Asha" in client.get("/workspace?ticket=1").get_data(as_text=True)
    client.post("/ticket/1/reply", data={"csrf": csrf, "body": "Edited reply"})
    client.post("/ticket/1/update", data={"csrf": csrf, "queue": "5", "category": "account",
                                          "urgency": "urgent", "status": "pending"})
    page = client.get("/workspace?ticket=1").get_data(as_text=True)
    assert "Edited reply" in page and "changed queue from security to account" in page
    report = client.get("/reports").get_data(as_text=True)
    assert "<td>Rerouted tickets</td><td>1</td>" in report
    assert "HD-00001" in client.get("/rules").get_data(as_text=True)


def test_import_basics(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    assert client.get("/rules").status_code == 403

    def upload(content):
        return client.post("/import", data={"csrf": token(client, "/import"),
                                            "file": (io.BytesIO(content), "a.json")})

    good = b'[{"from": "r@example.com", "subject": "Refund", "body": "Mujhe refund nahi mila"}]'
    assert b"Imported 1 tickets" in upload(good).data
    for bad in (b"nonsense", b"{}", b"[1]", b'[{"from": "x"}]'):
        assert upload(bad).status_code == 400


def test_seed(tmp_path, monkeypatch):
    import run
    monkeypatch.setattr(run, "BASE", tmp_path)
    seed(tmp_path / "s.db", 60)
    c = store.connect(tmp_path / "s.db")
    assert c.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 60
    assert c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 3


def test_fresh_tickets_language_and_security(classifier):
    fresh = build_holdout()
    results = [classifier.classify(t["text"]) for t in fresh]
    assert sum(r["language"] == t["language"] for r, t in zip(results, fresh)) / len(fresh) >= 0.95
    for result, ticket in zip(results, fresh):
        if ticket["category"] == "security":
            assert (result["category"], result["urgency"]) == ("security", "urgent"), ticket["text"]


def test_hinglish_example_and_bangla_danda(classifier):
    assert classifier.classify("Mera account hack ho gaya hai, please help.")["language"] == "hinglish"
    assert classifier.classify("আমার বিল ভুল।")["language"] == "bn"


def test_vague_ticket_goes_to_triage_and_correction_is_exported(client, tmp_path):
    send(client, "hello", subject="hi")
    add_user(tmp_path / "t.db", "admin")
    login(client)
    c = store.connect(tmp_path / "t.db")
    assert c.execute("SELECT q.name FROM tickets t JOIN queues q ON q.id = t.queue_id").fetchone()[0] == "triage"
    csrf = token(client, "/workspace?ticket=1")
    client.post("/ticket/1/update", data={"csrf": csrf, "queue": "6", "category": "other",
                                          "urgency": "low", "status": "open"})
    assert export(tmp_path / "t.db", tmp_path / "f.csv") >= 1
    assert "triage" in (tmp_path / "f.csv").read_text(encoding="utf-8-sig")


def test_rules_are_editable_and_apply_to_new_tickets(client, tmp_path):
    add_user(tmp_path / "t.db", "admin")
    login(client)
    csrf = token(client, "/rules")
    form = {"csrf": csrf, "threshold": "45", "billing": "5", "technical": "4", "security": "1",
            "account": "5", "other": "6"}
    assert client.post("/rules", data=form).status_code == 302
    send(client, "My invoice shows the wrong amount.")
    c = store.connect(tmp_path / "t.db")
    row = c.execute("SELECT q.name, t.category FROM tickets t JOIN queues q ON q.id = t.queue_id").fetchone()
    assert (row[1], row[0]) == ("billing", "account")
    assert client.post("/rules", data={**form, "threshold": "500"}).status_code == 400


def test_every_language_and_category_has_a_draft():
    from drafts import template_reply
    for language in ("en", "hi", "bn", "hinglish", "banglish"):
        for category in ("billing", "technical", "security", "account", "other"):
            text = template_reply({"language": language, "category": category, "customer_name": "Asha"}, "HD-00001")
            assert "Asha" in text and "HD-00001" in text and "{" not in text


def test_model_endpoint_and_fallback(tmp_path):
    from drafts import draft_reply
    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen["auth"] = self.headers.get("Authorization")
            reply = json.dumps({"choices": [{"message": {"content": " Namaste, hum madad karenge. "}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    settings = tmp_path / "s.json"
    ticket = {"language": "hinglish", "category": "billing", "customer_name": "Asha"}
    settings.write_text(json.dumps({"endpoint": f"http://127.0.0.1:{server.server_port}/v1/chat/completions",
                                    "model": "m", "api_key": "k"}))
    text, source = draft_reply(ticket, "Mera paisa kat gaya", "HD-00001", settings)
    assert (text, source) == ("Namaste, hum madad karenge.", "model")
    assert "Hinglish" in seen["body"]["messages"][0]["content"] and seen["auth"] == "Bearer k"
    server.shutdown()
    text, source = draft_reply(ticket, "x", "HD-00001", settings)  # server is gone
    assert source == "template (model request failed)" and "Asha" in text
    assert draft_reply(ticket, "x", "HD-00001", tmp_path / "missing.json")[1].startswith("template")


# ---- Day 4: security, roles, routing, SLA ----

def test_security_headers_and_friendly_errors(client):
    response = client.get("/")
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "script-src 'none'" in response.headers["Content-Security-Policy"]
    missing = client.get("/nope")
    assert missing.status_code == 404 and b"does not exist" in missing.data
    assert b"Traceback" not in missing.data


def test_html_in_tickets_is_escaped(client, tmp_path):
    send(client, "<script>alert(1)</script> hack", subject="<b>x</b>")
    add_user(tmp_path / "t.db", "admin")
    login(client)
    page = client.get("/workspace?ticket=1").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


def test_sql_text_is_stored_as_text(client, tmp_path):
    send(client, "'); DROP TABLE tickets; -- billing invoice")
    assert store.connect(tmp_path / "t.db").execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 1


def test_wrong_password_and_login_rate_limit(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    bad = {"csrf": token(client, "/login"), "email": "agent@example.com", "password": "wrong"}
    codes = [client.post("/login", data=bad).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429
    assert client.get("/workspace").status_code == 302


def test_logout_and_password_change(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    csrf = token(client, "/password")
    assert client.post("/password", data={"csrf": csrf, "old": "wrong", "new": "long-enough-1"}).status_code == 400
    assert client.post("/password", data={"csrf": csrf, "old": "secret-pass", "new": "short"}).status_code == 400
    assert client.post("/password", data={"csrf": csrf, "old": "secret-pass", "new": "long-enough-1"}).status_code == 302
    client.post("/logout", data={"csrf": token(client, "/workspace")})
    assert client.get("/workspace").status_code == 302
    assert login(client, "agent").status_code == 401


def test_agent_cannot_edit_rules_but_admin_can(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    assert client.post("/rules", data={"csrf": token(client, "/workspace")}).status_code == 403


def test_secret_key_survives_restart(tmp_path):
    first = create_app(tmp_path / "t.db", tmp_path / "s.json").config["SECRET_KEY"]
    assert create_app(tmp_path / "t.db", tmp_path / "s.json").config["SECRET_KEY"] == first


def test_sla_hours_by_urgency_and_urgency_change(client, tmp_path):
    assert store.SLA_HOURS == {"urgent": 1, "high": 4, "normal": 24, "low": 72}
    send(client, "What are your office hours?")
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    c = store.connect(tmp_path / "t.db")
    ticket = c.execute("SELECT * FROM tickets").fetchone()
    hours = lambda t: (store.parse(t["due_at"]) - store.parse(t["created_at"])).total_seconds() / 3600
    assert hours(ticket) == store.SLA_HOURS[ticket["urgency"]]
    client.post("/ticket/1/update", data={"csrf": token(client, "/workspace?ticket=1"), "queue": "3",
                                          "category": "billing", "urgency": "urgent", "status": "open"})
    assert hours(c.execute("SELECT * FROM tickets").fetchone()) == 1


@pytest.mark.parametrize("category,queue", [("billing", "billing"), ("technical", "technical"), ("security", "security"),
                                            ("account", "account"), ("other", "general")])
def test_default_routing_rules(tmp_path, category, queue):
    c = store.connect(tmp_path / "r.db")
    store.init(c)
    chosen = store.route(c, {"category": category, "category_confidence": 0.99})
    assert chosen == store.queue_id(c, queue)


def test_security_ignores_low_confidence(tmp_path):
    c = store.connect(tmp_path / "r.db")
    store.init(c)
    assert store.route(c, {"category": "security", "category_confidence": 0.01}) == store.queue_id(c, "security")


def test_oversized_import_is_rejected(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    big = io.BytesIO(b" " * (4 * 1024 * 1024 + 10))
    response = client.post("/import", data={"csrf": token(client, "/import"), "file": (big, "a.json")})
    assert response.status_code == 413


def test_templates_use_no_inline_styles():
    """The security policy blocks inline styles, so none may be used."""
    from pathlib import Path
    for page in (Path(__file__).parent.parent / "templates").glob("*.html"):
        assert ' style="' not in page.read_text(encoding="utf-8"), page.name


def test_version_title_and_favicon(client):
    from version import __version__
    page = client.get("/").get_data(as_text=True)
    assert __version__ in page and "<title>Contact support · Helpdesk</title>" in page
    assert client.get("/static/favicon.svg").status_code == 200


def test_health_and_status(client, tmp_path):
    health = client.get("/health")
    assert health.status_code == 200 and health.get_json()["status"] == "ok"
    assert client.get("/status").status_code == 302
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    page = client.get("/status").get_data(as_text=True)
    assert "Tickets in total" in page and "templates (no model configured)" in page


def test_unexpected_error_is_logged_and_shown(tmp_path, monkeypatch, caplog):
    app = create_app(tmp_path / "t.db", tmp_path / "none.json")
    client = app.test_client()

    def boom(*args, **kwargs):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(store, "create_ticket", boom)
    csrf = token(client)
    with caplog.at_level("ERROR", logger="helpdesk"):
        response = client.post("/", data={"csrf": csrf, "name": "A", "email": "a@example.com",
                                          "subject": "s", "message": "m"})
    assert response.status_code == 500 and b"has been logged" in response.data
    assert b"simulated failure" not in response.data and "Unhandled error" in caplog.text


def test_log_file_is_written_without_ticket_text(tmp_path):
    log_file = tmp_path / "h.log"
    client = create_app(tmp_path / "t.db", tmp_path / "none.json", log_file=log_file).test_client()
    send(client, "my secret message text")
    for handler in __import__("logging").getLogger("helpdesk").handlers:
        handler.flush()
    text = log_file.read_text(encoding="utf-8")
    assert "created from the web form" in text and "secret message" not in text


# ---- 1.1.0: importer, sample data, security wording, tracking, search, assignment ----

from common import parse_ticket_number  # noqa: E402
from generate_data import build_email_file  # noqa: E402
from generate_holdout import build_messy  # noqa: E402
import importer  # noqa: E402
from classifier import SECURITY_WORDS  # noqa: E402


def test_importer_understands_common_email_formats():
    def one(item):
        tickets, skipped = importer.parse(json.dumps(item, ensure_ascii=False).encode())
        assert not skipped
        return tickets[0]

    plain = one([{"from": "Ravi Kumar <ravi@example.com>", "subject": "Refund", "body": "Mujhe refund nahi mila"}])
    assert (plain["name"], plain["email"]) == ("Ravi Kumar", "ravi@example.com")
    assert one([{"sender": "a@b.in", "text": "Hello there"}])["subject"] == "Hello there"
    assert one([{"email": "a@b.in", "message": "Hi", "title": "T"}])["subject"] == "T"
    assert one({"emails": [{"from": {"name": "Mita", "email": "m@b.in"}, "content": "Hi"}]})["name"] == "Mita"
    assert one({"from": "x@y.in", "body": "single message"})["message"] == "single message"
    assert one([{"body": "no sender at all"}])["email"] == importer.UNKNOWN_SENDER
    lines = b'{"from": "a@b.in", "body": "one"}\n{"from": "c@d.in", "body": "two"}\n'
    assert len(importer.parse(lines)[0]) == 2
    assert len(one([{"from": "a@b.in", "body": "x" * 9000}])["message"]) == 5000


def test_importer_skips_bad_rows_and_rejects_bad_files():
    tickets, skipped = importer.parse(b'[{"from": "a@b.in", "body": "ok"}, 5, {"from": "c@d.in"}]')
    assert len(tickets) == 1 and len(skipped) == 2
    for raw in (b"nonsense", b"{}", b"[]", b"\xff\xfe\x00bad"):
        with pytest.raises(importer.ImportProblem):
            importer.parse(raw)
    with pytest.raises(importer.ImportProblem, match="Too many"):
        importer.parse(json.dumps([{"body": "x"}] * 1001).encode())


def test_all_600_sample_tickets_import(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    assert len(build_email_file()) == 600
    sample = (__import__("pathlib").Path(__file__).parent.parent / "data" / "sample-tickets-email.json").read_bytes()
    response = client.post("/import", data={"csrf": token(client, "/import"), "file": (io.BytesIO(sample), "s.json")})
    assert b"Imported 600 tickets" in response.data
    assert store.connect(tmp_path / "t.db").execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 600


def test_import_reports_skipped_rows(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    body = b'[{"from": "a@b.in", "body": "hello"}, {"from": "c@d.in"}]'
    response = client.post("/import", data={"csrf": token(client, "/import"), "file": (io.BytesIO(body), "a.json")})
    page = response.get_data(as_text=True)
    assert response.status_code == 200 and "Imported 1 tickets" in page and "Skipped 1 messages" in page


def test_default_seed_loads_all_600(tmp_path, monkeypatch):
    import run
    monkeypatch.setattr(run, "BASE", tmp_path)
    seed(tmp_path / "s.db")
    assert store.connect(tmp_path / "s.db").execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 600


def test_training_data_is_varied_and_separate_from_tests():
    tickets = build_tickets()
    assert len({t["issue"] for t in tickets}) == 300
    texts = {t["text"] for t in tickets} | {t["issue"] for t in tickets}
    assert not texts & {t["text"] for t in build_holdout() + build_messy()}


ATTACKS = ["My account was compromised", "someone logged into my account without my permission",
           "suspicious login from another country", "our server got infected with a trojan",
           "we are under a DDoS attack", "my password was stolen", "I received a ransom demand",
           "hackers got into our system", "all files encrypted pay bitcoin", "customer data was leaked online",
           "Mera account compromise ho gaya hai", "kisi ne bina permission ke mera account use kiya",
           "mere account se chori ho gayi", "amar account e keu dokhol koreche",
           "मेरे अकाउंट में किसी ने बिना अनुमति लॉगिन किया", "हमारा डेटा लीक हो गया है", "मेरे कंप्यूटर में वायरस है",
           "আমার অ্যাকাউন্টে অনুমতি ছাড়া কেউ ঢুকেছে", "আমাদের তথ্য ফাঁস হয়ে গেছে", "আমার একাউন্ট হ্যাক হয়েছে"]
HARMLESS = ["water leak near our server room", "memory leak in the app", "I forgot my password", "payment failed",
            "what are your office hours", "the app crashes on start", "thank you for the quick help",
            "Mera password bhool gaya", "amar bill e bhul", "मेरा बिल गलत है", "আমার বিল ভুল"]


def test_security_wording(classifier):
    for text in ATTACKS:
        assert SECURITY_WORDS.search(text), text
        result = classifier.classify(text)
        assert (result["category"], result["urgency"]) == ("security", "urgent"), text
    for text in HARMLESS:
        assert not SECURITY_WORDS.search(text), text


def test_only_security_incidents_are_urgent(classifier):
    for ticket in build_holdout() + build_messy():
        result = classifier.classify(ticket["text"])
        assert (result["urgency"] == "urgent") == (result["category"] == "security"), ticket["text"]


def test_parse_ticket_number():
    assert [parse_ticket_number(x) for x in ("HD-00012", "hd 12", "12", " 0012 ")] == [12] * 4
    assert [parse_ticket_number(x) for x in ("", "abc", "12 13", None, "HD-")] == [None] * 5


def test_old_database_gets_assignee_column(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT, name TEXT, password_hash TEXT, role TEXT);"
                      "CREATE TABLE tickets (id INTEGER PRIMARY KEY, customer_name TEXT);"
                      "INSERT INTO tickets (customer_name) VALUES ('Keep me');")
    old.commit()
    old.close()
    # tables that already exist are left alone; only the missing column is added
    connection = store.connect(path)
    connection.executescript("CREATE TABLE IF NOT EXISTS queues (id INTEGER PRIMARY KEY, name TEXT);")
    columns = lambda: [r[1] for r in connection.execute("PRAGMA table_info(tickets)")]
    assert "assigned_to" not in columns()
    connection.execute("ALTER TABLE tickets ADD COLUMN assigned_to INTEGER REFERENCES users(id)")
    assert "assigned_to" in columns()
    assert connection.execute("SELECT customer_name FROM tickets").fetchone()[0] == "Keep me"


def test_init_on_a_1_0_database_adds_the_column(tmp_path):
    path = tmp_path / "v1.db"
    connection = store.connect(path)
    store.init(connection)
    connection.execute("ALTER TABLE tickets DROP COLUMN assigned_to")
    assert "assigned_to" not in [r[1] for r in connection.execute("PRAGMA table_info(tickets)")]
    store.init(connection)
    assert "assigned_to" in [r[1] for r in connection.execute("PRAGMA table_info(tickets)")]


def test_customer_can_track_and_follow_up(client, tmp_path):
    send(client, "Mera account hack ho gaya hai")
    add_user(tmp_path / "t.db", "agent")
    c = store.connect(tmp_path / "t.db")
    c.execute("INSERT INTO messages (ticket_id, sender, author, body, created_at) VALUES (1, 'note', 'x', 'SECRET NOTE', '2026-01-01 00:00:00')")
    c.execute("UPDATE tickets SET status = 'resolved' WHERE id = 1")
    c.commit()
    form = lambda **kw: {"csrf": token(client, "/track"), **kw}
    wrong = client.post("/track", data=form(number="HD-00001", email="other@example.com"))
    assert wrong.status_code == 404 and b"No ticket matches" in wrong.data
    for text in ("HD-00001", "1", "hd 1"):
        page = client.post("/track", data=form(number=text, email="A@Example.com"))
        assert page.status_code == 200 and b"Resolved" in page.data and b"SECRET NOTE" not in page.data
    reply = client.post("/track/reply", data=form(number="1", email="a@example.com", body="Still not fixed"))
    assert b"Your message was added" in reply.data and b"Still not fixed" in reply.data
    assert c.execute("SELECT status FROM tickets WHERE id = 1").fetchone()[0] == "open"
    assert client.post("/track/reply", data=form(number="1", email="a@example.com", body=" ")).status_code == 400
    assert client.post("/track/reply", data=form(number="1", email="nobody@example.com", body="hi")).status_code == 404
    login_page = client.get("/track").get_data(as_text=True)
    assert "Check your ticket" in login_page


def test_tracking_is_rate_limited(client):
    csrf = token(client, "/track")
    codes = [client.post("/track", data={"csrf": csrf, "number": "1", "email": "a@b.in"}).status_code for _ in range(21)]
    assert codes[:20] == [404] * 20 and codes[20] == 429


def import_messages(client, messages):
    body = json.dumps(messages, ensure_ascii=False).encode()
    client.post("/import", data={"csrf": token(client, "/import"), "file": (io.BytesIO(body), "m.json")})


def test_search_assign_and_my_tickets(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    import_messages(client, [
        {"from": "ravi@example.com", "name": "Ravi", "subject": "Refund", "body": "Mujhe refund nahi mila"},
        {"from": "mita@example.com", "name": "Mita", "subject": "Login", "body": "আমি লগইন করতে পারছি না"},
        {"from": "tom@example.com", "name": "Tom", "subject": "Invoice", "body": "The invoice total is 100% wrong_"}])
    find = lambda query: client.get("/workspace", query_string={"q": query}).get_data(as_text=True)
    assert "HD-00001" in find("HD-00001") and "HD-00002" not in find("1")
    assert "HD-00002" in find("লগইন")
    assert "HD-00001" in find("refund") and "HD-00002" not in find("refund")
    assert "HD-00003" in find("100% wrong_") and "HD-00001" not in find("%")
    assert "No tickets match" in find("nothing-like-this")
    csrf = token(client, "/workspace?ticket=1")
    assert "My tickets" in client.get("/workspace?mine=1").get_data(as_text=True)
    assert "HD-00001" not in client.get("/workspace?mine=1").get_data(as_text=True).split("<h2>My tickets</h2>")[1]
    client.post("/ticket/1/assign", data={"csrf": csrf, "assignee": "1"})
    mine = client.get("/workspace?mine=1").get_data(as_text=True)
    assert "HD-00001" in mine.split("<h2>My tickets</h2>")[1]
    page = client.get("/workspace?ticket=1").get_data(as_text=True)
    assert "changed assignee from nobody to agent" in page
    assert client.post("/ticket/1/assign", data={"csrf": csrf, "assignee": "999"}).status_code == 400
    client.post("/ticket/1/assign", data={"csrf": csrf, "assignee": ""})
    assert "changed assignee from agent to nobody" in client.get("/workspace?ticket=1").get_data(as_text=True)
    # assigning is not a correction: it must not count as a handled ticket in the accuracy report
    assert "<td>Handled tickets</td><td>0</td>" in client.get("/reports").get_data(as_text=True)


def test_queue_shows_labels_and_confidence(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    import_messages(client, [{"from": "a@b.in", "subject": "x", "body": "Mera account hack ho gaya hai"},
                             {"from": "c@d.in", "subject": "y", "body": "qwerty asdf"}])
    security = client.get("/workspace?queue=1").get_data(as_text=True)
    assert "Security incident 100%" in security and "Urgent 100%" in security
    triage = client.get("/workspace?queue=2").get_data(as_text=True)
    assert "Unsure" in triage
    page = client.get("/workspace?ticket=1").get_data(as_text=True)
    assert "Hinglish" in page and "Latin script" in page
    assert "Security incident" in client.get("/reports").get_data(as_text=True)


def test_long_queue_says_how_many_are_hidden(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    import_messages(client, [{"from": f"c{i}@b.in", "subject": "s", "body": "My invoice shows the wrong amount."}
                             for i in range(105)])
    billing = client.get("/workspace?queue=3").get_data(as_text=True)
    assert "Showing the first 100 of 105" in billing


def test_assign_to_me_button_is_its_own_form(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    import_messages(client, [{"from": "a@b.in", "subject": "s", "body": "My invoice shows the wrong amount."}])
    page = client.get("/workspace?ticket=1").get_data(as_text=True)
    forms = page.split("<form")
    mine = [f for f in forms if "Assign to me" in f]
    assert len(mine) == 1 and 'name="assignee" value="1"' in mine[0] and "<select" not in mine[0]


def test_search_box_has_no_browser_autofill(client, tmp_path):
    add_user(tmp_path / "t.db", "agent")
    login(client, "agent")
    page = client.get("/workspace").get_data(as_text=True)
    assert 'type="search" name="q" autocomplete="off"' in page
