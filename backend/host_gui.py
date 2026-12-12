"""Start one verified HTTPS service and the host's GUI from VS Code."""

import argparse
from pathlib import Path
import subprocess
import sys
from threading import Thread
from sqlalchemy.exc import SQLAlchemyError
from .portal_service import TeamServer
from .settings import make_engine, read_connection
from .team_tls import server_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8765, type=int)
    args = parser.parse_args()
    engine = make_engine(read_connection())
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT student_id FROM uslp.v_student_directory LIMIT 1")
        context, profile = server_identity(args.host, args.port)
        with TeamServer(args.host, args.port, engine, context) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            print(f"Backend ready. Team connection file: {profile}", flush=True)
            try:
                root = Path(__file__).resolve().parents[1]
                return subprocess.call(
                    [sys.executable, str(root / "main.py"), "--profile", str(profile)], cwd=root
                )
            finally:
                server.shutdown()
                worker.join()
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, SQLAlchemyError) as exc:
        sys.exit(f"Host startup failed: {exc}")
