"""Install, load sample data and start the helpdesk: python run.py"""
import os
import secrets
import subprocess
import sys
import venv
from pathlib import Path

BASE = Path(__file__).resolve().parent
VENV = BASE / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def install():
    ready = VENV / ".ready"
    if not ready.exists():
        print("Installing (first run only, a few minutes)...")
        try:
            venv.create(VENV, with_pip=True)
            subprocess.check_call([PYTHON, "-m", "pip", "install", "-r", BASE / "requirements.txt"])
        except (subprocess.CalledProcessError, OSError) as problem:
            raise SystemExit(f"Install failed: {problem}\nCheck your internet connection, "
                             "delete the .venv folder and run this again.")
        ready.touch()


def seed(database, count=600):
    """In an empty database, create the staff accounts and `count` of the 600 sample tickets."""
    from werkzeug.security import generate_password_hash

    import store
    from classifier import Classifier
    from generate_data import build_email_file

    connection = store.connect(database)
    store.init(connection)
    if connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        classifier = Classifier()
        lines = []
        staff = (("admin@example.com", "Admin", "admin"), ("agent@example.com", "Priya", "agent"),
                 ("agent2@example.com", "Arjun", "agent"))
        messages = build_email_file()
        messages = messages[::max(1, len(messages) // max(1, count))][:count]
        with connection:
            for email, name, role in staff:
                password = secrets.token_urlsafe(9)
                connection.execute("INSERT INTO users (email, name, password_hash, role) VALUES (?, ?, ?, ?)",
                                   (email, name, generate_password_hash(password), role))
                lines.append(f"{role}: {email}  password: {password}")
            for message in messages:
                store.create_ticket(connection, classifier, message["name"], message["from"],
                                    message["subject"], message["body"])
        (BASE / "logins.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines) + f"\n(also saved in logins.txt)\nLoaded {len(messages)} sample tickets.")
    connection.close()


def main():
    """python run.py [--samples N]: N sample tickets are loaded on the first run (default 600)."""
    if sys.version_info < (3, 10):
        raise SystemExit("This needs Python 3.10 or newer. Install it from python.org.")
    if Path(sys.prefix).resolve() != VENV.resolve():
        install()
        raise SystemExit(subprocess.call([PYTHON, __file__, *sys.argv[1:]]))
    from app import create_app

    count = int(sys.argv[sys.argv.index("--samples") + 1]) if "--samples" in sys.argv else 600
    seed(BASE / "helpdesk.db", count)
    from version import __version__
    print(f"Helpdesk {__version__}. Open http://127.0.0.1:5000  (staff: /login). Stop with Ctrl+C.")
    create_app(log_file=BASE / "helpdesk.log").run(host="127.0.0.1", port=5000)


if __name__ == "__main__":
    main()
