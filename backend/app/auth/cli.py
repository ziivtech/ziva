"""Command line for setting up the CEO account.

docker compose run --rm backend python -m app.auth.cli create-ceo
"""

import argparse
import sys
from getpass import getpass

from sqlalchemy.orm import Session

from app.auth import passwords, totp
from app.auth.service import AccountExistsError, create_ceo
from app.clock import utcnow
from app.db import get_engine


def _ask_password() -> str:
    while True:
        password = getpass("New password: ")
        problem = passwords.check_strength(password)
        if problem:
            print(problem)
            continue
        if getpass("Repeat password: ") != password:
            print("The passwords do not match.")
            continue
        return password


def _confirm_authenticator(secret: str, email: str) -> int:
    print("\nAdd ZIVA to your authenticator app (for example Google Authenticator or 1Password).")
    print(f"  Setup key: {secret}")
    print(f"  Or open this link on the phone: {totp.provisioning_uri(secret, email)}\n")
    for _ in range(3):
        code = input("Enter the 6-digit code the app shows: ").strip()
        counter = totp.matching_counter(secret, code, utcnow(), last_used=None)
        if counter is not None:
            return counter
        print("That code does not match. Check the phone's clock and try again.")
    sys.exit("Authenticator not confirmed. Nothing was saved.")


def create_ceo_command() -> None:
    email = input("CEO email: ").strip()
    password = _ask_password()
    secret = totp.new_secret()
    counter = _confirm_authenticator(secret, email)
    with Session(get_engine()) as db:
        try:
            create_ceo(
                db, email=email, password=password, totp_secret=secret, verified_counter=counter
            )
        except AccountExistsError:
            sys.exit("An account already exists. Nothing was saved.")
        db.commit()
    print("CEO account created. You can now sign in.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.auth.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("create-ceo", help="Create the single CEO account.")
    args = parser.parse_args()
    if args.command == "create-ceo":
        create_ceo_command()


if __name__ == "__main__":
    main()
