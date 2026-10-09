#!/usr/bin/env python3
"""Check ELEA repository hygiene before publishing or tagging a release."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = (
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CHANGELOG.md",
    ".env.example",
    "docs/release.md",
)

FORBIDDEN_PATHS = (
    "web/src/app.py",
    "web/src/helpers.py",
    "web/src/store_mgr.py",
    "web/src/back.py",
    "web/src/templates",
    "web/src/static",
    "web/src/containers",
    "web/src/mappers",
)

RUNTIME_DIRS = (
    "logs",
    "graphdb/home",
    "web/src/ingestion/data",
    "web/src/ingestion/meta",
    "web/src/store_manager/graphs",
    "web/src/triplifier/graphs",
)

TEXT_SUFFIXES = {".py", ".yml", ".yaml", ".json", ".sql", ".toml"}
SENSITIVE_PATTERNS = (
    (re.compile(r"auth\s*=\s*\(\s*['\"][^'\"]+['\"]\s*,\s*['\"][^'\"]+['\"]\s*\)"), "literal HTTP credentials"),
    (re.compile(r"secret_key\s*=\s*['\"][^'\"]+['\"]", re.IGNORECASE), "literal application secret"),
    (re.compile(r"(?:password|passwd|pwd)\s*[:=]\s*['\"](?:admin|airflow|andrea|password)['\"]", re.IGNORECASE), "well-known literal password"),
    (re.compile(r"dev-only-change-me|change-this-secret-key", re.IGNORECASE), "development fallback secret"),
)

ALLOWED_PLACEHOLDER_FILES = {ROOT / ".env.example"}


def fail(message: str, errors: list[str]) -> None:
    errors.append(message)


def iter_repository_files():
    ignored_parts = {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if ignored_parts.intersection(path.parts):
            continue
        yield path


def check_required(errors: list[str]) -> None:
    for relative in REQUIRED_FILES:
        if not (ROOT / relative).exists():
            fail(f"Missing required release file: {relative}", errors)


def check_forbidden_paths(errors: list[str]) -> None:
    for relative in FORBIDDEN_PATHS:
        if (ROOT / relative).exists():
            fail(f"Legacy/release-forbidden path is present: {relative}", errors)

    for path in ROOT.glob("graphdb/*.license"):
        fail(f"GraphDB licence file must not be committed: {path.relative_to(ROOT)}", errors)

    if (ROOT / ".env").exists():
        fail("Local .env must not be committed", errors)


def check_runtime_state(errors: list[str]) -> None:
    for relative in RUNTIME_DIRS:
        directory = ROOT / relative
        if not directory.exists():
            continue
        unexpected = [
            path for path in directory.rglob("*")
            if path.is_file() and path.name != ".gitkeep"
        ]
        for path in unexpected:
            fail(f"Runtime artefact is present: {path.relative_to(ROOT)}", errors)


def check_large_files(errors: list[str], limit_mb: int = 10) -> None:
    limit = limit_mb * 1024 * 1024
    for path in iter_repository_files():
        if path.stat().st_size > limit:
            fail(
                f"Large file ({path.stat().st_size / 1024 / 1024:.1f} MiB): {path.relative_to(ROOT)}",
                errors,
            )



def check_env_template(errors: list[str]) -> None:
    compose_path = ROOT / "docker-compose.yml"
    env_example = ROOT / ".env.example"
    if not compose_path.exists() or not env_example.exists():
        return

    required = set(re.findall(r"\$\{([A-Z0-9_]+):\?", compose_path.read_text(encoding="utf-8")))
    available = {
        line.split("=", 1)[0].strip()
        for line in env_example.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#") and "=" in line
    }
    for name in sorted(required - available):
        fail(f"Required Compose variable missing from .env.example: {name}", errors)

def check_literal_secrets(errors: list[str]) -> None:
    for path in iter_repository_files():
        if path in {ROOT / ".env.example", ROOT / "scripts/release_check.py"}:
            continue
        if path.suffix not in TEXT_SUFFIXES and path.name not in {"Dockerfile"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pattern, label in SENSITIVE_PATTERNS:
            if pattern.search(text):
                fail(f"Possible {label}: {path.relative_to(ROOT)}", errors)


def check_strict_release(errors: list[str]) -> None:
    if not (ROOT / "LICENSE").exists() and not (ROOT / "LICENSE.md").exists():
        fail("Strict release check: project licence has not been selected", errors)
    if not (ROOT / "CITATION.cff").exists():
        fail("Strict release check: CITATION.cff has not been finalised", errors)
    version_file = ROOT / "VERSION"
    if not version_file.exists() or version_file.read_text(encoding="utf-8").strip() in {"", "development"}:
        fail("Strict release check: VERSION has not been finalised", errors)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="also require owner decisions needed for an actual tagged public release",
    )
    args = parser.parse_args()

    errors: list[str] = []
    check_required(errors)
    check_forbidden_paths(errors)
    check_runtime_state(errors)
    check_large_files(errors)
    check_env_template(errors)
    check_literal_secrets(errors)
    if args.strict:
        check_strict_release(errors)

    if errors:
        print("Release check failed:")
        for item in errors:
            print(f" - {item}")
        return 1

    print("Release hygiene check passed.")
    if not args.strict:
        print("Run with --strict before a tagged public release.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
