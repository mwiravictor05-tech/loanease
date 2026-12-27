"""Create or change the admin login. Run: python set_admin_password.py"""

from getpass import getpass
from pathlib import Path

from dotenv import dotenv_values, set_key

from auth import hash_password


ENV_FILE = Path(__file__).resolve().parent / ".env"


def main():

    username = input("Admin username: ").strip()

    if not username or len(username) > 100:
        raise SystemExit("Enter a username of 1 to 100 characters. Nothing was changed.")

    password = getpass("New password (hidden while you type): ")

    if not 12 <= len(password) <= 128:
        raise SystemExit("Use 12 to 128 characters. Nothing was changed.")

    if getpass("Repeat password: ") != password:
        raise SystemExit("Passwords do not match. Nothing was changed.")

    ENV_FILE.touch()

    set_key(ENV_FILE, "ADMIN_USERNAME", username)
    set_key(ENV_FILE, "ADMIN_PASSWORD_HASH", hash_password(password))

    if "COOKIE_SECURE" not in dotenv_values(ENV_FILE):
        set_key(ENV_FILE, "COOKIE_SECURE", "false")

    print("Admin login saved to .env. Restart the server to use it.")


if __name__ == "__main__":
    main()
