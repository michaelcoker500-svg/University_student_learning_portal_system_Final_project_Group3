"""Qt-facing models and client. Only the trusted service opens database connections."""

import argparse
import ipaddress
import json
import os
import ssl
import sys
import tempfile
from pathlib import Path
from abc import ABC, abstractmethod
from dataclasses import dataclass, fields as dataclass_fields
from http.client import HTTPSConnection, HTTPException


class PortalError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class Record(ABC):
    @abstractmethod
    def cells(self):
        """Return the text values for this record's table row."""

    @classmethod
    def from_row(cls, row):
        return cls(**{field.name: row[field.name] for field in dataclass_fields(cls)})

    @staticmethod
    def cell(value):
        return "—" if value is None else str(value)


@dataclass
class Student(Record):
    id: int
    number: str
    name: str
    programme_id: int
    programme: str
    status: str
    version: str

    gender: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    department: str | None = None
    study_level: int | None = None
    email: str | None = None
    phone_number: str | None = None
    admitted_on: str | None = None
    roster_number: int | None = None

    @classmethod
    def from_row(cls, row):
        values = dict(row)
        values.setdefault('roster_number', None)
        student = cls._from_profile_row(values)
        student.roster_number = values['roster_number']
        return student

    @classmethod
    def _from_profile_row(cls, row):
        values = dict(row)
        values.setdefault("gender", None)
        values.setdefault("first_name", None)
        values.setdefault("last_name", None)
        values.setdefault("department", None)
        values.setdefault("study_level", None)
        values.setdefault("email", None)
        values.setdefault("phone_number", values.get("phone"))
        values.setdefault("admitted_on", None)
        return super().from_row(values)

    def cells(self):
        contact_email = self.email.strip() if self.email and self.email.strip() else "Not provided"
        contact_phone = (
            self.phone_number.strip()
            if self.phone_number and self.phone_number.strip()
            else "Not provided"
        )
        return [
            self.cell(self.roster_number),
            self.number,
            self.name,
            self.first_name or "Not provided",
            self.last_name or "Not provided",
            self.cell(self.gender),
            self.department or "Not provided",
            self.programme,
            self.cell(self.study_level),
            contact_email,
            contact_phone,
            self.status.title(),
        ]


@dataclass
class Course(Record):
    id: int
    code: str
    title: str
    credits: int
    total_lessons: int | None
    department_id: int
    department: str
    version: str

    assigned_lecturers: str | None = None
    is_active: bool | None = None

    @classmethod
    def from_row(cls,row):
        return super().from_row({"assigned_lecturers":None,"is_active":None,**row})

    def cells(self):
        return [self.code, self.title, self.department, str(self.credits), self.cell(self.total_lessons)]


@dataclass
class Enrollment(Record):
    id: int
    student_number: str
    student: str
    course: str
    course_code: str
    term: str
    lessons_completed: int
    total_lessons: int | None
    status: str
    offering_id: int
    enrolled_on: str | None = None

    @classmethod
    def from_row(cls, row):
        return super().from_row({"enrolled_on": None, **row})

    @property
    def progress(self):
        return None if not self.total_lessons else round(100 * self.lessons_completed / self.total_lessons)

    def cells(self):
        return [
            str(self.id),
            self.student,
            f"{self.course_code} · {self.course}",
            self.term,
            f"{self.lessons_completed}/{self.cell(self.total_lessons)}",
            "—" if self.progress is None else f"{self.progress}%",
            self.status.title(),
        ]


DEFAULT_PROFILE = Path(__file__).resolve().parent.parent / "portal-team.json"
SAVED_PROFILE = Path(os.getenv("LOCALAPPDATA") or Path.home() / ".config") / "USLP-Client" / "portal-team.json"


@dataclass(frozen=True)
class Endpoint:
    host: str
    port: int
    context: ssl.SSLContext


def read_profile(path):
    try:
        content = Path(path).read_text(encoding="utf-8-sig")
        data = json.loads(content)
        if data["format"] != 1 or type(data["port"]) is not int or not 1 <= data["port"] <= 65535:
            raise ValueError
        host = str(ipaddress.IPv4Address(data["host"]))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_verify_locations(cadata=data["ca_pem"])
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise PortalError(f"Cannot read the team connection file at {path}. Choose the file from your backend developer.") from error
    return Endpoint(host, data["port"], context), content


class Portal:
    preview = False

    @property
    def token(self):
        """The current session credential, cleared on logout."""
        return self.__token

    @token.setter
    def token(self, value):
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError("A session token must be a non-empty string or None.")
        self.__token = value

    def __init__(self, profile=None):
        self.connection_state = "Disconnected"
        self.endpoint = None
        self.clear()
        if profile is not None:
            self.configure(profile)

    def configure(self, path, remember=False):
        endpoint, content = read_profile(path)
        if remember:
            try:
                SAVED_PROFILE.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=SAVED_PROFILE.parent,
                                                 delete=False) as f:
                    temp = Path(f.name)
                    f.write(content)
                try:
                    os.replace(temp, SAVED_PROFILE)
                finally:
                    temp.unlink(missing_ok=True)
            except OSError as error:
                raise PortalError("Cannot save the selected team connection under your user profile.") from error
        self.clear()
        self.endpoint = endpoint

    def clear(self):
        self.token = None
        self.user = {}
        self.actions = set()
        self.students, self.courses, self.enrollments, self.lookups = {}, {}, {}, {}

    def request(self, action, **fields):
        endpoint = self.endpoint
        if endpoint is None:
            raise PortalError("Choose the portal-team.json file supplied by your backend developer.")
        self.connection_state = "Connecting"
        conn = HTTPSConnection(endpoint.host, endpoint.port, context=endpoint.context, timeout=7)
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        try:
            if action == "health":
                conn.request("GET", "/health")
            else:
                conn.request("POST", "/" + action, body=json.dumps(fields).encode(), headers=headers)
            response = conn.getresponse()
            data = json.loads(response.read())
            if not isinstance(data, dict):
                raise ValueError
        except TimeoutError:
            self.connection_state = "Request timeout"
            raise PortalError("Request timed out. Refresh before retrying.", 504) from None
        except ssl.SSLCertVerificationError:
            self.connection_state = "Disconnected"
            raise PortalError("The server identity could not be verified. Check the team profile and both computers' clocks.", 503) from None
        except ValueError:
            self.connection_state = "Server error"
            raise PortalError("The service returned an invalid response.",502) from None
        except (OSError, HTTPException):
            self.connection_state = "Disconnected"
            message = f"Cannot confirm a reply from {endpoint.host}:{endpoint.port}. Check the host and team network."
            if action not in {"health", "login", "logout", "snapshot"}:
                message += " Refresh and check the record before repeating the change."
            raise PortalError(message, 503) from None
        finally:
            conn.close()
        if response.status != 200:
            self.connection_state = {401:"Authentication expired" if action!="login" else "Access denied",403:"Access denied"}.get(response.status,"Server error" if response.status>=500 else "Connected")
            if response.status >= 500:
                raise PortalError("Service unavailable. Refresh before retrying.",response.status)
            raise PortalError(data.get("error", "The request failed."), response.status)
        self.connection_state = "Connected"
        return data

    def login(self, username, password):
        self.clear()
        token = self.request("login", username=username, password=password).get("token")
        if not isinstance(token,str) or not token:
            raise PortalError("Sign-in could not be confirmed.",502)
        self.token = token
        try:
            self.refresh()
        except PortalError:
            self.logout()
            raise

    def apply_snapshot(self, data):
        try:
            user, capabilities, lookups = data["user"], data["actions"], data["lookups"]
            if not isinstance(user, dict) or not isinstance(lookups, dict):
                raise TypeError
            if not isinstance(capabilities, list) or not all(isinstance(action, str) for action in capabilities):
                raise TypeError
            actions = set(capabilities)
            collections = {}
            for key, model in (("students", Student), ("courses", Course), ("enrollments", Enrollment)):
                if not isinstance(data[key], list):
                    raise TypeError
                collections[key] = {row["id"]: model.from_row(row) for row in data[key]}
        except (TypeError, KeyError) as error:
            raise PortalError("This GUI and backend use different record formats. Check out compatible versions.", 502) from error
        changed = self.user != user or self.actions != actions or self.lookups != lookups
        for key, records in collections.items():
            changed = changed or records != getattr(self, key)
            setattr(self, key, records)
        self.user, self.actions, self.lookups = user, actions, lookups
        return changed

    def refresh(self):
        return self.apply_snapshot(self.request("snapshot"))

    def audit_log(self, limit=50, offset=0):
        """Read a staff-authorized page from the persistent server audit log."""
        return self.request("audit_log", limit=limit, offset=offset)

    def logout(self):
        try:
            if self.token:
                self.request("logout")
        except PortalError:
            pass
        finally:
            self.clear()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check the API and PostgreSQL using a team connection file.")
    parser.add_argument("profile", type=Path, nargs="?", default=None)
    args = parser.parse_args()
    try:
        path = args.profile or (SAVED_PROFILE if SAVED_PROFILE.is_file() else DEFAULT_PROFILE)
        client = Portal(path)
        result = client.request("health")
        print(f"API {client.endpoint.host}:{client.endpoint.port}  |  Status: {result['status']}  |  API version: {result['api_version']}")
    except (PortalError, KeyError) as error:
        sys.exit(str(error))
