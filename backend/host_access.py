"""Optional database owner operations. No network routes or stored owner credentials."""

import argparse
from getpass import getpass
import psycopg
from argon2 import PasswordHasher
from .settings import read_connection

ROLES = ("Administrator", "Registrar", "Super Administrator")


def permission(c, role, code, enable):
    if role not in ROLES or code not in {"finance.manage", "notifications.send"}:
        raise ValueError("Choose an authorised staff role and supported permission.")
    pair = c.execute(
        """SELECT role_id, permission_id FROM uslp.roles CROSS JOIN uslp.permissions
    WHERE role_name=%s AND permission_code=%s""",
        (role, code),
    ).fetchone()
    if not pair:
        raise ValueError("Role or permission missing. Check your installed schema.")
    if enable:
        changed = c.execute(
            "INSERT INTO uslp.role_permissions(role_id,permission_id) VALUES(%s,%s) ON CONFLICT DO NOTHING",
            pair,
        )
    else:
        changed = c.execute(
            "DELETE FROM uslp.role_permissions WHERE role_id=%s AND permission_id=%s", pair
        )
    if changed.rowcount:
        c.execute(
            "UPDATE uslp.users SET login_epoch=login_epoch+1 WHERE user_id IN (SELECT user_id FROM uslp.user_roles WHERE role_id=%s)",
            (pair[0],),
        )
    return changed.rowcount


def reset(c, user, password):
    if not 12 <= len(password) <= 256 or not password.strip():
        raise ValueError("Enter 12 to 256 characters.")
    target = c.execute(
        """SELECT user_id FROM uslp.users WHERE username=%s AND is_active AND password_hash IS NOT NULL
        AND NOT EXISTS(SELECT 1 FROM uslp.account_invitations a WHERE a.user_id=users.user_id) FOR UPDATE""",
        (user,),
    ).fetchone()
    if not target:
        raise ValueError("Choose an existing active account without an outstanding invitation.")
    c.execute(
        "UPDATE uslp.users SET password_hash=%s,failed_login_attempts=0,locked_until=NULL WHERE user_id=%s",
        (PasswordHasher().hash(password), target[0]),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="op", required=True)
    for op in ("grant", "revoke"):
        p = sub.add_parser(op)
        p.add_argument("role", choices=ROLES)
        p.add_argument("code", choices=("notifications.send", "finance.manage"))
    sub.add_parser("reset").add_argument("username")
    args = parser.parse_args()
    cfg = read_connection()
    print("Database", cfg["dbname"], "on", cfg["host"])
    owner = input("Database owner [postgres]: ").strip() or "postgres"
    with psycopg.connect(**{**cfg, "user": owner, "password": getpass("Database owner password: ")}) as c:
        if args.op == "reset":
            if (
                input("Verify identity in person. Type the exact username again to reset: ")
                != args.username
            ):
                raise ValueError("Cancelled.")
            pw = getpass("New private portal password: ")
            if pw != getpass("Repeat: "):
                raise ValueError("Passwords differ.")
            reset(c, args.username, pw)
        else:
            n = c.execute(
                "SELECT count(*) FROM uslp.user_roles JOIN uslp.roles USING(role_id) WHERE role_name=%s",
                (args.role,),
            ).fetchone()[0]
            print(args.op, args.code, "for the ENTIRE role", args.role, "affecting", n, "accounts.")
            if input("Type the role exactly to confirm: ") != args.role:
                raise ValueError("Cancelled.")
            print("Permission changes:", permission(c, args.role, args.code, args.op == "grant"))
    print("Done. Affected users should sign in again.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, psycopg.Error) as e:
        raise SystemExit(str(e).splitlines()[0]) from None
