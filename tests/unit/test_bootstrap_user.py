"""Tests for the idempotent initial ELEA login account bootstrap."""

import pytest
from bootstrap_user import ensure_initial_user


class FakeCursor:
    def __init__(self, *, user_exists=False, admin_role=True):
        self.user_exists = user_exists
        self.admin_role = admin_role
        self.executed = []
        self.current = None
        self.closed = False

    def execute(self, query, params):
        self.executed.append((query, params))
        if "FROM users" in query:
            self.current = {"id": 4} if self.user_exists else None
        elif "FROM roles" in query:
            self.current = {"id": 1} if self.admin_role else None
        elif query.startswith("INSERT INTO users"):
            self.current = None
        else:
            raise AssertionError(f"Unexpected SQL: {query}")

    def fetchone(self):
        return self.current

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, **kwargs):
        self.cur = FakeCursor(**kwargs)
        self.committed = False
        self.closed = False

    def cursor(self, dictionary=False):
        assert dictionary
        return self.cur

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


class FakeAuthentication:
    def __init__(self, conn):
        self.conn = conn
        self.hashed = []

    def _get_db_connection(self):
        return self.conn

    def hash_password(self, password):
        self.hashed.append(password)
        return "scrypt:16384:8:1$fake_salt$fake_hash"


def test_creates_admin_user_from_environment(monkeypatch, capsys):
    monkeypatch.setenv("DB_USER", "elea")
    monkeypatch.setenv("DB_PASSWORD", "test-password")
    conn = FakeConnection()
    auth = FakeAuthentication(conn)

    assert ensure_initial_user(auth) is True
    assert auth.hashed == ["test-password"]
    assert conn.committed and conn.closed and conn.cur.closed
    insert_queries = [
        params for sql, params in conn.cur.executed if sql.startswith("INSERT INTO users")
    ]
    assert insert_queries == [("elea", "scrypt:16384:8:1$fake_salt$fake_hash", 1)]
    assert "test-password" not in capsys.readouterr().out


def test_preserves_existing_user_and_password(monkeypatch):
    monkeypatch.setenv("DB_USER", "elea")
    monkeypatch.setenv("DB_PASSWORD", "changed-password")
    conn = FakeConnection(user_exists=True)
    auth = FakeAuthentication(conn)

    assert ensure_initial_user(auth) is False
    assert not conn.committed
    assert not auth.hashed
    assert all("INSERT INTO users" not in sql for sql, _ in conn.cur.executed)
    assert conn.closed and conn.cur.closed


def test_fails_when_admin_role_missing(monkeypatch):
    monkeypatch.setenv("DB_USER", "elea")
    monkeypatch.setenv("DB_PASSWORD", "test-password")
    conn = FakeConnection(admin_role=False)

    with pytest.raises(RuntimeError, match="admin role"):
        ensure_initial_user(FakeAuthentication(conn))
    assert not conn.committed
    assert conn.closed and conn.cur.closed


def test_requires_credentials(monkeypatch):
    monkeypatch.delenv("DB_USER", raising=False)
    monkeypatch.setenv("DB_PASSWORD", "test-password")
    with pytest.raises(RuntimeError, match="DB_USER"):
        ensure_initial_user()
