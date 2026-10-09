import hashlib

from api.authentication import Authentication


def test_new_password_hashes_use_modern_werkzeug_format():
    password_hash = Authentication.hash_password("correct horse battery staple")

    assert len(password_hash) > 32
    assert "$" in password_hash
    assert Authentication._password_matches(password_hash, "correct horse battery staple")
    assert not Authentication._password_matches(password_hash, "wrong")


def test_legacy_md5_hashes_remain_compatible_for_migration():
    legacy_hash = hashlib.md5(b"legacy-password").hexdigest()

    assert Authentication._is_legacy_md5(legacy_hash)
    assert Authentication._password_matches(legacy_hash, "legacy-password")
    assert not Authentication._password_matches(legacy_hash, "wrong")


class _Cursor:
    def __init__(self, user):
        self.user = user
        self.executed = []

    def execute(self, query, params):
        self.executed.append((query, params))
        if query.startswith("UPDATE users SET password_hash"):
            self.user["password_hash"] = params[0]

    def fetchone(self):
        return self.user

    def close(self):
        pass


class _Connection:
    def __init__(self, user):
        self.cursor_instance = _Cursor(user)
        self.committed = False

    def cursor(self, dictionary=False):
        return self.cursor_instance

    def commit(self):
        self.committed = True

    def close(self):
        pass


def test_successful_legacy_login_upgrades_password_hash(monkeypatch):
    user = {
        "id": 7,
        "username": "legacy-user",
        "password_hash": hashlib.md5(b"secret").hexdigest(),
        "role_id": 1,
    }
    connection = _Connection(user)
    authentication = Authentication()
    monkeypatch.setattr(authentication, "_get_db_connection", lambda: connection)

    authenticated = authentication.authenticate("legacy-user", "secret")

    assert authenticated["id"] == 7
    assert connection.committed is True
    assert not Authentication._is_legacy_md5(user["password_hash"])
    assert Authentication._password_matches(user["password_hash"], "secret")
