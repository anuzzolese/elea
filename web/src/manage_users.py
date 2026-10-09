#!/usr/bin/env python3
"""Small administration CLI for ELEA user accounts."""

from __future__ import annotations

import argparse
import getpass

from api.authentication import Authentication


def password_from_prompt(confirm: bool = True) -> str:
    password = getpass.getpass("Password: ")
    if not password:
        raise SystemExit("Password cannot be empty")
    if confirm:
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            raise SystemExit("Passwords do not match")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage ELEA users")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create", help="Create a new ELEA user")
    create.add_argument("--username", required=True)
    create.add_argument(
        "--role",
        default="admin",
        choices=("admin", "editor", "annotator", "visualizer"),
    )

    reset = subparsers.add_parser("reset-password", help="Reset an ELEA user's password")
    reset.add_argument("--username", required=True)

    args = parser.parse_args()
    auth = Authentication()

    if args.command == "create":
        user_id = auth.create_user(args.username, password_from_prompt(), args.role)
        print(f"Created ELEA user {args.username!r} (id={user_id}, role={args.role}).")
    elif args.command == "reset-password":
        auth.reset_password(args.username, password_from_prompt())
        print(f"Updated password for ELEA user {args.username!r}.")


if __name__ == "__main__":
    main()
