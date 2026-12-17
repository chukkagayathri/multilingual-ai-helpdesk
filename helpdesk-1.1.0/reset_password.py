"""Set a new password for a staff account.
Usage: python reset_password.py admin@example.com NewPassword123"""
import sys
from pathlib import Path

from werkzeug.security import generate_password_hash

import store

BASE = Path(__file__).parent


def reset(email, password, database=BASE / "helpdesk.db"):
    if len(password) < 10:
        raise SystemExit("The password must have at least 10 characters.")
    connection = store.connect(database)
    with connection:
        changed = connection.execute("UPDATE users SET password_hash = ? WHERE email = ?",
                                     (generate_password_hash(password), email.strip().lower())).rowcount
    connection.close()
    if not changed:
        raise SystemExit(f"No account with email {email}. Existing accounts: see the users table.")
    print(f"Password changed for {email}. Log in with it now.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    reset(sys.argv[1], sys.argv[2])
