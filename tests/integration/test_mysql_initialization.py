"""Checks for the ELEA authentication database bootstrap contract.

These tests don't require Docker/MySQL.  A live database smoke test is documented
in README.md for developers with Docker Compose available.
"""

from pathlib import Path
import os
import subprocess

import yaml


ROOT = Path(__file__).resolve().parents[2]


def test_compose_initializes_database_before_starting_application():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    services = compose["services"]

    db = services["db"]
    init = services["db-init"]
    web = services["web"]

    assert db["healthcheck"]["test"][0] == "CMD-SHELL"
    assert init["depends_on"]["db"]["condition"] == "service_healthy"
    assert init["entrypoint"] == ["/bin/sh", "/schema/init-schema.sh"]
    assert init["restart"] == "no"
    assert web["depends_on"]["db-init"]["condition"] == "service_completed_successfully"
    assert any("/schema/init.sql:ro" in volume for volume in init["volumes"])
    assert services["phpmyadmin"]["depends_on"]["db-init"]["condition"] == "service_completed_successfully"


def test_schema_is_reentrant_and_does_not_create_default_users():
    sql = (ROOT / "db" / "init.sql").read_text().lower()

    assert "create table if not exists roles" in sql
    assert "create table if not exists users" in sql
    assert "insert ignore into roles" in sql
    for role in ("admin", "editor", "annotator", "visualizer"):
        assert f"'{role}'" in sql
    assert "insert into users" not in sql
    assert "drop table" not in sql
    assert "truncate table" not in sql


def test_bootstrap_invokes_mysql_client_with_configured_schema(tmp_path):
    """Use a fake mysql client to verify the shell script with no server."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    client = bin_dir / "mysql"
    client.write_text(
        "#!/bin/sh\n"
        'printf "%s\\n" "$@" > "$CAPTURE_ARGS"\n'
        'printf "%s" "$MYSQL_PWD" > "$CAPTURE_PWD"\n'
        'cat > "$CAPTURE_SQL"\n'
    )
    client.chmod(0o755)

    env = os.environ.copy()
    env.update(
        PATH=f"{bin_dir}:{env.get('PATH', '')}",
        ELEA_DB_USER="elea",
        ELEA_DB_PASSWORD="non-public-test-password",
        ELEA_DB_NAME="elea_users",
        ELEA_DB_SCHEMA_FILE=str(ROOT / "db" / "init.sql"),
        CAPTURE_ARGS=str(tmp_path / "args"),
        CAPTURE_PWD=str(tmp_path / "password"),
        CAPTURE_SQL=str(tmp_path / "sql"),
    )
    result = subprocess.run(
        ["/bin/sh", str(ROOT / "db" / "init-schema.sh")],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )

    assert "schema is initialized" in result.stdout
    assert (tmp_path / "password").read_text() == env["ELEA_DB_PASSWORD"]
    assert (tmp_path / "sql").read_text() == (ROOT / "db" / "init.sql").read_text()
    args = (tmp_path / "args").read_text()
    assert "--host=db" in args
    assert "--database=elea_users" in args
    assert "--user=elea" in args
    assert env["ELEA_DB_PASSWORD"] not in args
    assert env["ELEA_DB_PASSWORD"] not in result.stdout
