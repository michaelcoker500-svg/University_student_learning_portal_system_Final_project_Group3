"""Install Stage 7 into the open Group Three project. Use --check to preview or --extract for sources."""

import ast
import base64
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import zlib

# The four source files are compressed for copy and paste. --extract unpacks them
# into stage7_export for inspection without editing the existing project.
FILES = {
    "backend/attendance.py": (
        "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"
    ),
    "backend/attendance_setup.py": (
        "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"
    ),
    "backend/attendance_test.py": (
        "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"
    ),
    "docs/stage7_attendance_api.md": (
        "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"
    ),
}


def exactly(items, description):
    found = list(items)
    if len(found) != 1:
        raise ValueError("Cannot identify " + description + " in this service version. Open the integration notes.")
    return found[0]


def integrate(source):
    if "return attendance.dispatch(conn, who, operation, fields, require_fields)" in source:
        required = ("from . import attendance", "operation not in attendance.OPERATIONS",
                    "operation in attendance.OPERATIONS", "attendance.advertise(snapshot(conn, who), who)")
        if not all(k in source for k in required):
            raise ValueError("The previous attendance integration is incomplete.")
        return source
    tree = ast.parse(source)
    cls = exactly((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PortalService"), "PortalService")
    req = exactly((n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "request"), "request")
    conditions = [n for n in ast.walk(req) if isinstance(n, ast.If)]
    def direct_string(node, kind, value):
        return any(isinstance(s,kind) and any(isinstance(c,ast.Constant) and c.value == value
                   for c in ast.walk(s)) for s in node.body)
    guard = exactly((n for n in conditions if direct_string(n,ast.Raise,"Unknown portal action.")), "action registry")
    isolation = exactly((n for n in conditions if direct_string(n,ast.Expr,
                        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")), "transaction setup")
    def branch(name):
        return exactly((n for n in conditions if isinstance(n.test,ast.Compare)
                     and ast.unparse(n.test) == f"operation == {name!r}"), name + " branch")
    snapshot_branch, audit = branch("snapshot"), branch("audit_log")
    call = exactly((n for n in ast.walk(snapshot_branch) if isinstance(n,ast.Call)
                   and isinstance(n.func,ast.Name) and n.func.id == "snapshot"), "snapshot call")
    imports = [n for n in tree.body if isinstance(n,ast.ImportFrom) and n.module == "portal_data"]
    if not imports:
        raise ValueError("Cannot locate service imports.")
    # Python AST positions are UTF-8 byte offsets.
    raw = source.encode()
    lines = raw.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    edits = []
    def replace_expr(node, build):
        left = offsets[node.lineno-1] + node.col_offset
        right = offsets[node.end_lineno-1] + node.end_col_offset
        edits.append((left,right,build(raw[left:right].decode()).encode()))
    def before(node, addition):
        at = offsets[node.lineno-1]
        edits.append((at,at,addition.encode()))
    before(imports[0], "from . import attendance\n")
    replace_expr(guard.test, lambda old: "operation not in attendance.OPERATIONS and (" + old + ")")
    replace_expr(isolation.test, lambda old: "(" + old + ") or operation in attendance.OPERATIONS")
    pad = " " * snapshot_branch.col_offset
    before(snapshot_branch,pad + "if operation in attendance.OPERATIONS:\n" + pad +
           "    return attendance.dispatch(conn, who, operation, fields, require_fields)\n")
    replace_expr(call,lambda old: "attendance.advertise(" + old + ", who)")
    pad = " " * audit.body[0].col_offset
    before(audit.body[0],pad + 'if not who.staff or "audit.view" not in who.permissions:\n' + pad +
           '    raise PortalError("This account lacks audit permission.", 403)\n')
    for left,right,value in sorted(edits,reverse=True):
        raw = raw[:left]+value+raw[right:]
    return raw.decode()


def main():
    root = Path.cwd()
    if "--extract" in sys.argv:
        folder = root / "stage7_export"
        folder.mkdir(exist_ok=False)
        for name, blob in FILES.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(zlib.decompress(base64.b64decode(blob)))
        print("Sources and manual integration notes are in stage7_export.")
        return
    service = root / "backend" / "portal_service.py"
    if not service.is_file():
        raise ValueError("Open the VS Code folder containing backend and frontend. Run this script from that folder.")
    current = service.read_bytes()
    with_bom = current.startswith(b"\xef\xbb\xbf")
    original = current.decode("utf-8-sig").replace("\r\n","\n")
    result = integrate(original)
    compile(result,str(service),"exec")
    if b"\r\n" in current:
        result = result.replace("\n","\r\n")
    service_bytes = result.encode("utf-8-sig" if with_bom else "utf-8")
    changes = {}
    for relative, blob in FILES.items():
        path = root / relative
        contents = zlib.decompress(base64.b64decode(blob))
        if path.suffix == ".py":
            compile(contents,str(path),"exec")
        previous = path.read_bytes() if path.exists() else None
        if previous is not None:
            if previous.replace(b"\r\n",b"\n") == contents:
                continue
            raise ValueError(f"{relative} already contains different work. Compare your copy before installing.")
        changes[path] = (previous,contents)
    if current != service_bytes:
        changes[service] = (current,service_bytes)
    if not changes:
        print("Stage 7 is already installed.")
        return
    if "--check" in sys.argv:
        print("Ready to update:", *(str(p.relative_to(root)) for p in changes), sep="\n  ")
        return
    saved = []
    try:
        for path,(old,new) in changes.items():
            path.parent.mkdir(parents=True,exist_ok=True)
            with NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
                tmp.write(new)
                name = tmp.name
            try:
                if (path.read_bytes() if path.exists() else None) != old:
                    raise ValueError(f"{path.name} changed during installation. Review this file and rerun.")
                os.replace(name,path)
            finally:
                Path(name).unlink(missing_ok=True)
            saved.append(path)
    except BaseException:
        for path in reversed(saved):
            old,new = changes[path]
            if path.read_bytes() == new:
                if old is None:
                    path.unlink()
                else:
                    path.write_bytes(old)
        raise
    print("Stage 7 installed. Next run: python -m backend.attendance_setup")


if __name__ == "__main__":
    try:
        main()
    except (OSError,ValueError,SyntaxError) as error:
        sys.exit(str(error))
