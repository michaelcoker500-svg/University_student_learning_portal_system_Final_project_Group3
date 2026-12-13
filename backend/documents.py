"""Bounded document format checks. Not an antivirus engine."""

from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from .portal_data import PortalError


def validate(name, data, submission):
    try:
        if name.lower().endswith(".pdf") and data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:]:
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(data), strict=True)
            if (
                not reader.is_encrypted
                and reader.trailer["/Root"]["/Type"] == "/Catalog"
                and reader.trailer["/Root"]["/Pages"]["/Count"] > 0
            ):
                return
        if submission and name.lower().endswith(".docx") and data.startswith(b"PK"):
            with ZipFile(BytesIO(data)) as z:
                names = z.namelist()
                if (
                    len(names) != len(set(names))
                    or len(names) > 2000
                    or sum(i.file_size for i in z.infolist()) > 32 * 1024**2
                ):
                    raise ValueError
                if any(
                    "vbaproject" in n.lower()
                    or ".." in n.split("/")
                    or n.startswith("/")
                    or chr(92) in n
                    for n in names
                ):
                    raise ValueError
                if z.testzip() is not None:
                    raise ValueError
                content = z.read("[Content_Types].xml")
                doc = z.read("word/document.xml")
                if b"<!DOCTYPE" in content + doc or b"<!ENTITY" in content + doc:
                    raise ValueError
                if (
                    any(
                        x.get("PartName") == "/word/document.xml"
                        and x.get("ContentType")
                        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
                        for x in ET.fromstring(content)
                    )
                    and ET.fromstring(doc).tag
                    == "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}document"
                ):
                    return
    except Exception as exc:
        raise PortalError("Invalid, encrypted or unreadable document.") from exc
    raise PortalError("Upload a valid PDF or DOCX." if submission else "Upload a valid PDF.")
