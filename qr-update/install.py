"""Run inside the USLP repository: python PATH/TO/install.py"""
from pathlib import Path
import subprocess

root = Path.cwd()
if not (root/"backend/portal_service.py").is_file():
    raise SystemExit("Open the VS Code terminal in the folder containing backend and frontend.")
paths = []
if not (root/"backend/academic_reads.py").exists():
    paths.append(Path(__file__).with_name("prerequisite.patch"))
paths.append(Path(__file__).with_name("qr-inbox.patch"))
# Patches depend on one another. Apply each atomically and preserve prior user edits.
for path in paths:
    args = ["git","apply","--ignore-space-change"]
    if subprocess.run(args+["--reverse","--check",str(path)],capture_output=True).returncode == 0:
        print(path.name,"already installed")
        continue
    subprocess.run(args+["--check",str(path)],check=True)
    subprocess.run(args+[str(path)],check=True)
    print("Installed",path.name)
