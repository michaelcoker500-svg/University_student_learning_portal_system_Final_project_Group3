"""Run the Group Three HTTPS API on the computer hosting PostgreSQL."""

import argparse
import inspect
import json
import secrets
import time
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from . import gradebook, academic_ops, phone_page
from . import attendance
from . import qr_attendance
from .invitations import activate_invitation
from . import live_modules, dashboard_events
from . import academic_reads
from .portal_data import student_gender_options
from .portal_data import ACTIONS, Access, PortalError, audit_log, snapshot
from .settings import make_engine, read_connection
from .team_tls import server_identity
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

DENIED = "Sign-in failed. Check your username and password, or contact the account administrator."
TTL = 8 * 60 * 60

from . import lecturer_api

ACTIONS.update(
    {
        "list_lecturers": ("courses.manage", lecturer_api.list_lecturers),
        "get_lecturer": ("courses.manage", lecturer_api.get_lecturer),
        "add_lecturer": ("academics.manage", lecturer_api.add_lecturer),
        "edit_lecturer": ("academics.manage", lecturer_api.edit_lecturer),
    }
)


class PortalService:
    def __init__(self, engine):
        self.engine = engine
        self.hasher = PasswordHasher()
        self.dummy_hash = self.hasher.hash(secrets.token_urlsafe(32))
        self.sessions = {}
        self.lock = Lock()

    def login(self, username, password):
        if (
            not isinstance(username, str)
            or not isinstance(password, str)
            or not (0 < len(username) <= 80 and 0 < len(password) <= 256)
        ):
            raise PortalError(DENIED, 401)
        user_id = None
        with self.engine.begin() as conn:
            row = (
                conn.execute(
                    text("""
                SELECT user_id,login_epoch,password_hash,is_active,locked_until,failed_login_attempts,
                       coalesce(locked_until > now(), false) AS locked
                FROM uslp.users WHERE username=:username FOR UPDATE
            """),
                    {"username": username.strip().lower()},
                )
                .mappings()
                .first()
            )
            stored = row["password_hash"] if row and row["password_hash"] else self.dummy_hash
            try:
                verified = self.hasher.verify(stored, password)
            except (VerificationError, InvalidHashError):
                verified = False
            if row and row["is_active"] and not row["locked"]:
                if verified:
                    user_id = row["user_id"]
                    conn.execute(
                        text("SELECT set_config('uslp.actor_user_id',:actor,true)"),
                        {"actor": str(user_id)},
                    )
                    conn.execute(
                        text(
                            "UPDATE uslp.users SET failed_login_attempts=0,locked_until=NULL,"
                            "last_login_at=now() WHERE user_id=:uid"
                        ),
                        {"uid": user_id},
                    )
                    Access.load(conn, user_id)
                else:
                    # After a timed lock expires the next failed attempt starts a new counter.
                    attempts = 1 if row["locked_until"] else row["failed_login_attempts"] + 1
                    conn.execute(
                        text(
                            "UPDATE uslp.users SET failed_login_attempts=:attempts,"
                            "locked_until=CASE WHEN :attempts >=5 THEN now()+interval '15 minutes' "
                            "ELSE NULL END WHERE user_id=:uid"
                        ),
                        {"attempts": attempts, "uid": row["user_id"]},
                    )
        if user_id is None:
            raise PortalError(DENIED, 401)
        token = secrets.token_urlsafe(32)
        with self.lock:
            now = time.monotonic()
            self.sessions = {k: v for k, v in self.sessions.items() if v[1] > now}
            self.sessions[token] = (user_id, now + TTL, row["login_epoch"])
        return {"token": token}

    def change_password(self, conn, who, current_password, new_password):
        if (
            not isinstance(new_password, str)
            or not 12 <= len(new_password) <= 256
            or current_password == new_password
        ):
            raise PortalError("Choose a different password of 12–256 characters.")
        if not isinstance(current_password, str) or not 1 <= len(current_password) <= 256:
            raise PortalError("Enter your current password.")
        args = {"u": who.user_id}
        stored = conn.scalar(
            text("SELECT password_hash FROM uslp.users WHERE user_id=:u FOR UPDATE"), args
        )
        try:
            self.hasher.verify(stored, current_password)
        except (VerificationError, InvalidHashError):
            raise PortalError("Current password was not accepted.", 403) from None
        conn.execute(text("SELECT set_config('uslp.actor_user_id',:u,true)"), {"u": str(who.user_id)})
        conn.execute(
            text("UPDATE uslp.users SET password_hash=:h WHERE user_id=:u"),
            dict(**args, h=self.hasher.hash(new_password)),
        )
        return {"sign_in_again": True}

    def phone_verify(self, username, password, token):
        access = self.login(username, password)["token"]
        with self.lock:
            uid, _, epoch = self.sessions.pop(access)
        with self.engine.begin() as conn:
            who = Access.load(conn, uid)
            if (
                conn.scalar(text("SELECT login_epoch FROM uslp.users WHERE user_id=:u"), {"u": uid})
                != epoch
            ):
                raise PortalError("Sign in again.", 401)
            return qr_attendance.issue_code(conn, who, token)

    def request(self, operation, token, fields):
        if operation == "activate_invitation":
            with self.engine.begin() as conn:
                require_fields(activate_invitation, (conn, self.hasher), fields)
                return activate_invitation(conn, self.hasher, **fields)
        if operation == "login":
            require_fields(self.login, (), fields)
            return self.login(**fields)
        with self.lock:
            session = self.sessions.get(token)
            if not session or session[1] <= time.monotonic():
                self.sessions.pop(token, None)
                raise PortalError("Your session has ended. Please sign in again.", 401)
            if operation == "logout":
                del self.sessions[token]
                return {}
        if (
            operation != "change_password"
            and operation not in academic_ops.OPERATIONS
            and operation not in live_modules.OPERATIONS
            and operation not in qr_attendance.OPERATIONS
            and operation not in academic_reads.OPERATIONS
            and operation not in attendance.OPERATIONS
            and (
                operation not in {"snapshot", "audit_log", "student_gender_options"}
                and operation not in ACTIONS
                and operation not in gradebook.READS
                and operation not in gradebook.WRITES
            )
        ):
            raise PortalError("Unknown portal action.", 404)
        with self.engine.begin() as conn:
            if (
                (operation in {"snapshot", "audit_log"} or operation in gradebook.READS)
                or operation in attendance.READS
                or operation in academic_reads.READS
            ):
                # All lists in a response come from the same committed database snapshot.
                conn.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            try:
                who = Access.load(conn, session[0])
                if (
                    conn.scalar(
                        text("SELECT login_epoch FROM uslp.users WHERE user_id=:u"), {"u": who.user_id}
                    )
                    != session[2]
                ):
                    raise PortalError("Account changed. Sign in again.", 401)
            except PortalError:
                with self.lock:
                    self.sessions.pop(token, None)
                raise
            if operation == "change_password":
                require_fields(self.change_password, (conn, who), fields)
                return self.change_password(conn, who, **fields)
            if operation in academic_ops.OPERATIONS:
                if operation not in academic_ops.capabilities(who):
                    raise PortalError("Permission denied.", 403)
                function = academic_ops.OPERATIONS[operation]
                require_fields(function, (conn, who), fields)
                conn.execute(
                    text("SELECT set_config('uslp.actor_user_id',:uid,true)"), {"uid": str(who.user_id)}
                )
                result = function(conn, who, **fields)
                if operation in academic_ops.WRITES:
                    conn.execute(
                        text(
                            "INSERT INTO uslp.operation_history(actor,operation,record_key) VALUES(:u,:op,:k)"
                        ),
                        dict(
                            u=who.user_id,
                            op=operation,
                            k=str(
                                result.get(
                                    "id",
                                    result.get(
                                        "offering_id",
                                        result.get("class_session_id", result.get("kind", "")),
                                    ),
                                )
                            ),
                        ),
                    )
                return result
            if operation in live_modules.OPERATIONS:
                if operation not in live_modules.capabilities(who):
                    raise PortalError("Your account lacks permission for this operation.", 403)
                function = live_modules.OPERATIONS[operation]
                require_fields(function, (conn, who), fields)
                conn.execute(
                    text("SELECT set_config('uslp.actor_user_id',:uid,true)"), {"uid": str(who.user_id)}
                )
                return dashboard_events.notify(conn, operation, function(conn, who, **fields))
            if operation in qr_attendance.OPERATIONS:
                function = qr_attendance.OPERATIONS[operation]
                require_fields(function, (conn, who), fields)
                conn.execute(
                    text("SELECT set_config('uslp.actor_user_id',:uid,true)"), {"uid": str(who.user_id)}
                )
                return function(conn, who, **fields)
            if operation in academic_reads.OPERATIONS:
                function = academic_reads.OPERATIONS[operation]
                require_fields(function, (conn, who), fields)
                return function(conn, who, **fields)
            if operation in attendance.OPERATIONS:
                return dashboard_events.notify(
                    conn, operation, attendance.dispatch(conn, who, operation, fields, require_fields)
                )
            if operation == "snapshot":
                result = attendance.advertise(snapshot(conn, who), who)
                result["actions"].extend(sorted(academic_ops.capabilities(who) | {"change_password"}))
                if "semesters" not in result["lookups"]:
                    result["lookups"]["semesters"]=[dict(row) for row in conn.execute(text("""
                    SELECT semester_id AS id,concat(semester_name,' / ',session_name) AS name
                    FROM uslp.semesters JOIN uslp.academic_sessions USING(academic_session_id)
                    ORDER BY semesters.starts_on DESC""")).mappings()]
                if conn.scalar(text("SELECT to_regclass('uslp.teaching_resources') IS NOT NULL")):
                    result["actions"].extend(sorted(live_modules.capabilities(who)))
                    result["lookups"]["class_rooms"] = dashboard_events.rooms(conn, who)
                    if (
                        "Lecturer" in who.roles
                        and "grades.assigned" in who.permissions
                        and conn.scalar(
                            text(
                                "SELECT EXISTS(SELECT 1 FROM uslp.lecturers WHERE user_id=:id AND is_active)"
                            ),
                            {"id": who.user_id},
                        )
                    ):
                        result["lookups"]["lecturer_summary"] = live_modules.lecturer_summary(conn, who)
                if attendance.permitted(who, "create_class_session"):
                    result["actions"].extend(("open_qr_session", "refresh_qr_token", "close_qr_session"))
                if who.read_scope("attendance")["student"]:
                    result["actions"].append("submit_qr_attendance")
                access = gradebook.scope(who)
                if access["institution"] or access["assigned"] or access["own"]:
                    result["actions"].append("gradebook")
                return result
            if operation == "student_gender_options":
                require_fields(student_gender_options, (conn, who), fields)
                return student_gender_options(conn, who)
            if operation == "audit_log":
                if not who.staff or "audit.view" not in who.permissions:
                    raise PortalError("This account lacks audit permission.", 403)
                require_fields(audit_log, (conn, who), fields)
                return audit_log(conn, who, **fields)
            if operation in gradebook.READS or operation in gradebook.WRITES:
                access = gradebook.scope(who)
                teacher = access["institution"] or access["assigned"]
                if not teacher and not (operation == "gradebook" and access["own"]):
                    raise PortalError("Your account cannot access this grading action.", 403)
                if operation in gradebook.READS:
                    function = gradebook.READS[operation]
                    require_fields(function, (conn, who), fields)
                    return function(conn, who, **fields)
                function = gradebook.WRITES[operation]
            else:
                _, function = ACTIONS[operation]
                if not who.allows(operation):
                    raise PortalError("Your account does not have permission for that action.", 403)
            require_fields(function, (conn, who), fields)
            conn.execute(
                text("SELECT set_config('uslp.actor_user_id',:actor,true)"), {"actor": str(who.user_id)}
            )
            return dashboard_events.notify(conn, operation, function(conn, who, **fields))


def require_fields(function, positional, fields):
    try:
        inspect.signature(function).bind(*positional, **fields)
    except TypeError:
        raise PortalError("The request is missing a field or contains an unknown field.") from None


def database_error(error):
    code = getattr(error.orig, "sqlstate", None)
    messages = {
        "23P01": "That time overlaps another class for the offering, lecturer or room.",
        "23505": "That identifier or relationship already exists.",
        "23503": "This record is linked to other data, or a selected record is missing. "
        "Keep the history and deactivate or withdraw the record where appropriate.",
        "23514": "The change conflicts with a database rule. Check the dates, status and values.",
        "23502": "A required value is missing.",
        "22001": "An entered value is too long.",
        "40001": "Another user changed the record. Refresh and try again.",
        "40P01": "Another update is in progress. Refresh and try again.",
        "42501": "The service login needs database grants. On the host run python -m backend.upgrade_live.",
        "42P01": "The project tables are missing. Check the database you selected in setup.",
        "42703": "A database column is missing. Check the selected database and run the live upgrade.",
    }
    if code == "23001":  # RESTRICT on newer PostgreSQL versions
        code = "23503"
    if code in messages:
        return PortalError(messages[code], 409)
    return PortalError(
        "The database request could not finish. Check PostgreSQL and your local setup.", 503
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/attendance/verify" and phone_page.origin():
            return phone_page.serve(self)
        if self.path != "/health":
            return self.reply(404, {"error": "Unknown portal action."})
        try:
            with self.server.service.engine.connect() as conn:
                conn.exec_driver_sql("SELECT 1 FROM uslp.v_student_directory LIMIT 1")
        except SQLAlchemyError:
            return self.reply(
                503, {"error": "Database unavailable. Check the backend terminal and PostgreSQL."}
            )
        return self.reply(200, {"status": "ok", "api_version": 1})

    def do_POST(self):
        # The API accepts JSON requests from the desktop application.
        mobile = self.path == "/attendance/verify"
        if mobile and (not phone_page.origin() or self.headers.get("Origin") != phone_page.origin()):
            return self.reply(403, {"error": "Invalid phone origin."})
        if (
            not mobile and self.headers.get("Origin")
        ) or self.headers.get_content_type() != "application/json":
            return self.reply(403, {"error": "Use the desktop client."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            max_size = 1024 * 1024 if self.path == "/save_marks" else 32768
            if self.path in {"/preview_import", "/confirm_import"}:
                max_size = 512 * 1024
            if self.path in {"/create_resource", "/update_resource", "/submit_work", "/resubmit_work"}:
                max_size = 7 * 1024 * 1024
            if not 1 <= size <= max_size:
                raise PortalError("Invalid request size.", 413)
            fields = json.loads(self.rfile.read(size))
            if not isinstance(fields, dict):
                raise PortalError("Invalid request.")
            if mobile:
                if set(fields) != {"username", "password", "token"}:
                    raise PortalError("Missing verification fields.")
                result = self.server.service.phone_verify(**fields)
                return self.reply(200, result)
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            result = self.server.service.request(self.path.removeprefix("/"), token, fields)
        except PortalError as error:
            return self.reply(error.status, {"error": str(error)})
        except DBAPIError as error:
            print(
                "Database operation failed. SQLSTATE",
                getattr(error.orig, "sqlstate", "unknown"),
                file=sys.stderr,
            )
            translated = database_error(error)
            return self.reply(translated.status, {"error": str(translated)})
        except (ValueError, TypeError, UnicodeError):
            return self.reply(400, {"error": "The supplied fields are invalid."})
        except SQLAlchemyError:
            return self.reply(
                503, {"error": "PostgreSQL could not complete the request. Check the server and retry."}
            )
        return self.reply(200, result)

    def reply(self, status, payload):
        body = json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass


class TeamServer(ThreadingHTTPServer):
    def __init__(self, host, port, engine, context):
        phone_page.origin()
        self.context = context
        self.service = PortalService(engine)
        super().__init__((host, port), Handler)

    def service_actions(self):
        super().service_actions()
        if time.monotonic() < getattr(self, "next_delivery", 0):
            return
        self.next_delivery = time.monotonic() + 30
        if getattr(self, "delivery", None) and self.delivery.is_alive():
            return
        from threading import Thread

        self.delivery = Thread(target=self.deliver, daemon=True)
        self.delivery.start()

    def deliver(self):
        try:
            with self.service.engine.begin() as conn:
                academic_ops.deliver_due(conn)
        except (SQLAlchemyError, PortalError):
            print(
                "Announcement delivery deferred. Check database upgrade and service grants.",
                file=sys.stderr,
            )

    def get_request(self):
        client, peer = super().get_request()
        client.settimeout(15)
        # The first read performs the handshake in the request thread.
        return self.context.wrap_socket(client, server_side=True, do_handshake_on_connect=False), peer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="this computer's reachable IPv4 address")
    parser.add_argument("--port", type=int, default=8765, help="API port (default 8765)")
    args = parser.parse_args()
    db = None
    try:
        config = read_connection()
        db = make_engine(config)
        with db.connect() as conn:
            conn.exec_driver_sql("SELECT 1 FROM uslp.v_student_directory LIMIT 1")
        context, profile = server_identity(args.host, args.port)
        with TeamServer(args.host, args.port, db, context) as server:
            print(
                f"Portal API ready at https://{args.host}:{args.port}  |  Database: {config['dbname']}",
                flush=True,
            )
            print(f"Team connection file: {profile}", flush=True)
            print("Leave this terminal open during live tests. Press Ctrl+C to stop.", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except SQLAlchemyError:
        print(
            "Database connection failed. Check the PostgreSQL service and run python -m backend.check_database.",
            file=sys.stderr,
        )
        return 1
    except (OSError, ValueError) as error:
        print(f"Portal service could not start: {error}", file=sys.stderr)
        return 1
    finally:
        if db is not None:
            db.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
