"""Create two local demonstration accounts in an existing, migrated database.

Run from the repository root after starting the backend once:
    uv run --project backend --locked python backend/scripts/create_test_accounts.py --database backend/data/learning.sqlite3

The password is entered privately at the prompt and is never stored in this script.
Existing accounts are left untouched.
"""

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from argon2 import PasswordHasher, Type
from app.database.connection import connect
from app.database.identity import new_guest


ACCOUNTS = (("мовсар", "movsar@example.com"), ("мохьмад", "mohmad@example.com"))


def create_accounts(database: Path, password: str) -> list[str]:
    if len(password) < 8:
        raise ValueError("The test password must contain at least 8 characters")
    hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, type=Type.ID)
    created = []
    with connect(database.resolve(), write=True) as db:
        for name, email in ACCOUNTS:
            if db.execute("SELECT 1 FROM accounts WHERE email_key = ?", (email,)).fetchone():
                continue
            owner_id, _ = new_guest(db, usable=False)
            db.execute(
                "INSERT INTO accounts (owner_id, email, email_key, name, password_hash) VALUES (?, ?, ?, ?, ?)",
                (owner_id, email, email, name, hasher.hash(password)),
            )
            created.append(email)
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True, help="Path to an existing local SQLite database")
    args = parser.parse_args()
    password = getpass.getpass("Password for the test accounts: ")
    if password != getpass.getpass("Confirm password: "):
        parser.error("Passwords do not match")
    try:
        created = create_accounts(args.database, password)
    except ValueError as error:
        parser.error(str(error))
    for _, email in ACCOUNTS:
        print(f"{email}: {'created' if email in created else 'already exists; left unchanged'}")


if __name__ == "__main__":
    main()
