"""Small CSV transfers. No raw SQL or client-selected table names."""

import csv, hashlib, io, secrets
from sqlalchemy import text
from . import portal_data as d, lecturer_api, dashboard_events

FIELDS = {
    "students": (
        "add_student",
        "number programme first_name last_name email study_level admitted_on gender phone_number",
    ),
    "lecturers": (
        "add_lecturer",
        "staff_number first_name last_name department_id email phone_number gender",
    ),
    "courses": ("add_course", "code title department credits lessons"),
    "enrollments": ("add_enrollment", "student offering"),
}
CHECK = {
    "students": "SELECT EXISTS(SELECT 1 FROM uslp.programmes WHERE programme_id=:programme) AND NOT EXISTS(SELECT 1 FROM uslp_portal.students WHERE student_number=:number)",
    "lecturers": "SELECT EXISTS(SELECT 1 FROM uslp.departments WHERE department_id=:department_id) AND NOT EXISTS(SELECT 1 FROM uslp.lecturers WHERE staff_number=:staff_number)",
    "courses": "SELECT EXISTS(SELECT 1 FROM uslp.departments WHERE department_id=:department) AND NOT EXISTS(SELECT 1 FROM uslp.courses WHERE course_code=:code)",
    "enrollments": """SELECT EXISTS(SELECT 1 FROM uslp_portal.students WHERE student_id=:student AND status='active')
 AND EXISTS(SELECT 1 FROM uslp.course_offerings WHERE offering_id=:offering AND enrollment_open)
 AND NOT EXISTS(SELECT 1 FROM uslp.enrollments WHERE student_id=:student AND offering_id=:offering)""",
}


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def parse(c, w, kind, data):
    if not isinstance(kind, str) or kind not in FIELDS or not w.allows(FIELDS[kind][0]):
        raise d.PortalError("Import permission denied.", 403)
    if not isinstance(data, str) or len(data) > 250000 or chr(0) in data:
        raise d.PortalError("Invalid CSV.")
    try:
        source = csv.DictReader(io.StringIO(data.lstrip(chr(65279))), strict=True)
        fields = FIELDS[kind][1].split()
        if sorted(source.fieldnames or []) != sorted(fields):
            raise d.PortalError("Use columns " + ",".join(fields))
        records = list(source)
    except csv.Error:
        raise d.PortalError("Malformed CSV.") from None
    if not 1 <= len(records) <= 200:
        raise d.PortalError("Use 1–200 records per file.")
    errors = []
    seen = set()
    for i, r in enumerate(records, 2):
        try:
            if None in r or not all(x and x.strip() for x in r.values()):
                raise ValueError
            for k, v in r.items():
                r[k] = (
                    d.positive(int(v))
                    if k
                    in (
                        "programme",
                        "study_level",
                        "department_id",
                        "department",
                        "credits",
                        "lessons",
                        "student",
                        "offering",
                    )
                    else v.strip()
                )
            if kind == "students":
                d.label(r["number"], 40)
                d.label(r["first_name"], 80)
                d.label(r["last_name"], 80)
                d.required_email(r["email"])
                d.required_phone_number(r["phone_number"])
                d.required_admission_date(r["admitted_on"])
                d.checked_student_gender(r["gender"])
                d.positive(r["study_level"], 32767)
            if kind == "lecturers":
                lecturer_api.profile_fields(**r)
            if kind == "courses":
                r.update(d.course_values(**r))
            key = (r[fields[0]], r["offering"] if kind == "enrollments" else None)
            if key in seen or not c.scalar(text(CHECK[kind]), r):
                raise d.PortalError("Duplicate or invalid relationship.")
            seen.add(key)
        except (ValueError, d.PortalError) as exc:
            errors.append(
                {
                    "row": i,
                    "error": str(exc) if isinstance(exc, d.PortalError) else "Invalid or missing value.",
                }
            )
    return records, errors


def preview_import(c, w, kind, data):
    records, errors = parse(c, w, kind, data)
    result = dict(total=len(records), sample=records[:5] if not errors else [], errors=errors)
    if not errors:
        token = secrets.token_urlsafe(32)
        c.execute(text("DELETE FROM uslp.import_previews WHERE expires_at<=now()"))
        c.execute(
            text(
                "INSERT INTO uslp.import_previews VALUES(:nonce,:uid,:hash,now()+interval '10 minutes')"
            ),
            dict(nonce=digest(token), uid=w.user_id, hash=digest(kind + data)),
        )
        result["confirmation"] = token
    return result


def confirm_import(c, w, kind, data, confirmation):
    records, errors = parse(c, w, kind, data)
    if errors:
        raise d.PortalError("The import changed. Preview again.", 409)
    d.one(
        c,
        "DELETE FROM uslp.import_previews WHERE nonce_hash=:n AND payload_hash=:h AND actor=:u AND expires_at>now() RETURNING actor",
        n=digest(d.label(confirmation, 100)),
        h=digest(kind + data),
        u=w.user_id,
    )
    op = FIELDS[kind][0]
    for row in records:
        dashboard_events.notify(c, op, d.ACTIONS[op][1](c, w, **row))
    return dict(imported=len(records), kind=kind)


def export_csv(c, w, kind):
    if (
        kind not in ("students", "courses", "enrollments")
        or not w.staff
        or kind + ".view" not in w.permissions
        or "audit.view" not in w.permissions
    ):
        raise d.PortalError("Export permission denied.", 403)
    fields = {
        "students": ["number", "name", "programme", "status"],
        "courses": ["code", "title", "credits"],
        "enrollments": ["id", "student_number", "course_code", "status"],
    }[kind]
    data = d.snapshot(c, w)[kind]
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(fields)

    def safe(v):
        v = "" if v is None else str(v)
        return (
            "'" + v
            if v.lstrip().startswith(("=", "+", "-", "@")) or v.startswith(("\r", "\t", "\n"))
            else v
        )

    for row in data:
        writer.writerow([safe(row[k]) for k in fields])
    return dict(kind=kind, count=len(data), csv=stream.getvalue())
