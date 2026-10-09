"""Authentication and user-account helpers for the modular ELEA application."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import time

import mysql.connector
from werkzeug.security import check_password_hash, generate_password_hash


_LEGACY_MD5_RE = re.compile(r"^[0-9a-fA-F]{32}$")


def _db_config() -> dict[str, str]:
    """Build the database configuration from the process environment."""
    password = os.getenv("DB_PASSWORD")
    if password is None:
        raise RuntimeError(
            "DB_PASSWORD is not configured. Set it explicitly (for Docker Compose, "
            "copy .env.example to .env and choose a local password)."
        )

    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "user": os.getenv("DB_USER", "elea"),
        "password": password,
        "database": os.getenv("DB_NAME", "elea_users"),
    }


class Authentication:
    """Authenticate ELEA users and manage password hashes.

    New/updated passwords use Werkzeug's modern password hashing. Existing
    32-character MD5 hashes are accepted only for backwards compatibility and
    are transparently upgraded after the next successful login.
    """

    def _get_db_connection(self):
        last_error = None
        for _ in range(10):
            try:
                return mysql.connector.connect(**_db_config())
            except mysql.connector.Error as exc:
                last_error = exc
                time.sleep(2)
        raise RuntimeError("Database not available") from last_error

    @staticmethod
    def hash_password(password: str) -> str:
        if not password:
            raise ValueError("Password cannot be empty")
        return generate_password_hash(password, method="scrypt")

    @staticmethod
    def _is_legacy_md5(password_hash: str) -> bool:
        return bool(_LEGACY_MD5_RE.fullmatch(password_hash or ""))

    @classmethod
    def _password_matches(cls, password_hash: str, password: str) -> bool:
        if cls._is_legacy_md5(password_hash):
            legacy = hashlib.md5(password.encode("utf-8")).hexdigest()
            return hmac.compare_digest(password_hash.lower(), legacy)

        try:
            return check_password_hash(password_hash, password)
        except (ValueError, TypeError):
            return False

    def authenticate(self, username: str, password: str):
        if not username or not password:
            return None

        conn = self._get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, username, password_hash, role_id FROM users WHERE username = %s",
                (username,),
            )
            user = cursor.fetchone()

            if not user or not self._password_matches(user["password_hash"], password):
                return None

            # Migrate legacy development accounts without forcing a password reset.
            if self._is_legacy_md5(user["password_hash"]):
                upgraded_hash = self.hash_password(password)
                cursor.execute(
                    "UPDATE users SET password_hash = %s WHERE id = %s",
                    (upgraded_hash, user["id"]),
                )
                conn.commit()
                user["password_hash"] = upgraded_hash

            return user
        finally:
            cursor.close()
            conn.close()

    def create_user(self, username: str, password: str, role: str = "admin") -> int:
        """Create a user and return its database identifier."""
        username = (username or "").strip()
        role = (role or "").strip()
        if not username:
            raise ValueError("Username cannot be empty")
        if not role:
            raise ValueError("Role cannot be empty")

        conn = self._get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id FROM roles WHERE name = %s", (role,))
            role_row = cursor.fetchone()
            if not role_row:
                raise ValueError(f"Unknown role: {role}")

            cursor.execute(
                "INSERT INTO users (username, password_hash, role_id) VALUES (%s, %s, %s)",
                (username, self.hash_password(password), role_row["id"]),
            )
            conn.commit()
            return int(cursor.lastrowid)
        finally:
            cursor.close()
            conn.close()

    def reset_password(self, username: str, password: str) -> None:
        """Replace an existing user's password with a modern password hash."""
        conn = self._get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "UPDATE users SET password_hash = %s WHERE username = %s",
                (self.hash_password(password), username),
            )
            if cursor.rowcount != 1:
                raise ValueError(f"Unknown user: {username}")
            conn.commit()
        finally:
            cursor.close()
            conn.close()
