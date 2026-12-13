from getpass import getpass

import psycopg

from .settings import read_connection
from .setup_portal import add_account


def main():
    config = read_connection()

    print(f"Portal database: {config['dbname']}")
    print("1. Student")
    print("2. Lecturer")
    choice = input("Choose 1 or 2: ").strip()

    if choice == "1":
        role = "Student"
        profile = input("Official student ID: ").strip()
    elif choice == "2":
        role = "Lecturer"
        profile = input("Lecturer staff number: ").strip()
    else:
        raise ValueError("Choose 1 for Student or 2 for Lecturer.")

    username = input("New portal username: ").strip().lower()
    display_name = input("Person's full name: ").strip()
    password = getpass("New portal password (12 to 256 characters): ")
    if password != getpass("Confirm new portal password: "):
        raise ValueError("The portal passwords do not match.")

    owner = input("PostgreSQL database owner [postgres]: ").strip() or "postgres"
    owner_password = getpass("PostgreSQL owner password: ")

    with psycopg.connect(
        host=config["host"],
        port=config["port"],
        dbname=config["dbname"],
        user=owner,
        password=owner_password,
        connect_timeout=5,
    ) as connection:
        add_account(connection, username, display_name, role, password, profile)

    print(f"Created {role} account '{username}'. The person can now sign in.")


if __name__ == "__main__":
    try:
        main()
    except psycopg.errors.UniqueViolation:
        raise SystemExit("That username or profile is already in use. No account was created.")
    except (ValueError, psycopg.Error) as error:
        raise SystemExit(f"Account creation stopped: {error}")