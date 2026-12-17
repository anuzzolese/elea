"""Idempotently provision the initial ELEA login account on application startup.

The Docker Compose service maps ELEA_DB_USER / ELEA_DB_PASSWORD from .env
onto DB_USER / DB_PASSWORD. The same username is created in the ELEA `users`
table, with an `admin` role and a Werkzeug scrypt password hash.

Existing accounts are deliberately never reset or changed.
"""

from __future__ import annotations

import os

from api.authentication import Authentication


def ensure_initial_user(authentication: Authentication | None = None) -> bool:
    """Create the initial admin account if missing; return True if created.

    This is safe to invoke every time the application starts. It does not
    overwrite existing users, even if the configured DB password changes.
    """
    username = os.environ.get("DB_USER", "").strip()
    password = os.environ.get("DB_PASSWORD", "")
    if not username or not password:
        raise RuntimeError("DB_USER and DB_PASSWORD must be configured")

    auth = authentication if authentication is not None else Authentication()
    conn = auth._get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
        if cursor.fetchone() is not None:
            print(f"ELEA login user {username!r} already exists; leaving it unchanged.")
            return False

        cursor.execute("SELECT id FROM roles WHERE name = %s", ("admin",))
        role = cursor.fetchone()
        if role is None:
            raise RuntimeError("The admin role does not exist; verify db-init completed")

        cursor.execute(
            "INSERT INTO users (username, password_hash, role_id) "
            "VALUES (%s, %s, %s)",
            (username, auth.hash_password(password), role["id"]),
        )
        conn.commit()
        print(f"Created ELEA login user {username!r} with the admin role.")
        return True
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    ensure_initial_user()
