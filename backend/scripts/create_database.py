"""One-time setup: create this app's PostgreSQL login and its two databases.

Asks for the PostgreSQL admin password, uses it once and does not save it. The app gets its
own login with a random password, written to backend/.env (which git ignores).
"""

import argparse
import os
import secrets
import sys
from getpass import getpass
from pathlib import Path

import psycopg
from psycopg import sql

APP_LOGIN = "location_sharing_app"
APP_DATABASE = "location_sharing"
TEST_DATABASE = "location_sharing_test"
DEFAULT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--admin-user", default="postgres")
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    args = parser.parse_args()

    if args.env_file.exists():
        sys.exit(f"Already set up: {args.env_file} exists. Delete it first to start over.")

    admin_password = os.environ.get("PGPASSWORD") or getpass(
        f"PostgreSQL password for '{args.admin_user}' (typing stays hidden): "
    )
    try:
        # autocommit: PostgreSQL does not allow CREATE DATABASE inside a transaction.
        admin = psycopg.connect(
            host=args.host,
            port=args.port,
            user=args.admin_user,
            password=admin_password,
            dbname="postgres",
            autocommit=True,
        )
    except psycopg.OperationalError as error:
        sys.exit(f"Could not connect to PostgreSQL. Nothing was changed.\n{error}")

    app_password = secrets.token_urlsafe(24)
    with admin:
        login_exists = admin.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", [APP_LOGIN]
        ).fetchone()
        action = "ALTER" if login_exists else "CREATE"
        admin.execute(
            sql.SQL("{} ROLE {} LOGIN PASSWORD {}").format(
                sql.SQL(action), sql.Identifier(APP_LOGIN), sql.Literal(app_password)
            )
        )
        for database in (APP_DATABASE, TEST_DATABASE):
            database_exists = admin.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", [database]
            ).fetchone()
            if not database_exists:
                admin.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {}").format(
                        sql.Identifier(database), sql.Identifier(APP_LOGIN)
                    )
                )

    address = f"postgresql+psycopg://{APP_LOGIN}:{app_password}@{args.host}:{args.port}"
    args.env_file.write_text(
        f"DATABASE_URL={address}/{APP_DATABASE}\n"
        f"TEST_DATABASE_URL={address}/{TEST_DATABASE}\n",
        encoding="utf-8",
    )
    print(f"Done. '{APP_DATABASE}' and '{TEST_DATABASE}' are ready.")
    print(f"Connection details saved to {args.env_file}")


if __name__ == "__main__":
    main()
