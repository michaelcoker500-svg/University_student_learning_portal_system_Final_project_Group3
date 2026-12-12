"""Test the configured endpoint using exactly the client profile and certificate."""

from pathlib import Path
import http.client, json, ssl, sys, time
from frontend.portal_client import (
    read_profile,
    SAVED_PROFILE,
    DEFAULT_PROFILE,
    PortalError,
)


def check(path):
    stage = "Profile"
    try:
        ep, _ = read_profile(path)
        print("Profile", path, "Endpoint", ep.host, ep.port)
        start = time.monotonic()
        stage = "TCP or TLS handshake"
        conn = http.client.HTTPSConnection(
            ep.host, ep.port, context=ep.context, timeout=7
        )
        try:
            conn.connect()
            print("HTTPS certificate verified.")
            stage = "GET /health"
            conn.request("GET", "/health")
            r = conn.getresponse()
            if r.status == 503:
                raise SystemExit(
                    "Host replied 503. Check PostgreSQL, service grants and host logs."
                )
            if r.status != 200:
                raise SystemExit(f"Unexpected HTTP {r.status}. Check host and port.")
            data = json.loads(r.read(4096))
            if (
                not isinstance(data, dict)
                or data.get("status") != "ok"
                or data.get("api_version") != 1
            ):
                raise SystemExit("Unexpected portal response.")
            print(
                "PASS health and directory read, API v1,",
                round(time.monotonic() - start, 2),
                "seconds",
            )
        finally:
            conn.close()
    except ssl.SSLCertVerificationError:
        raise SystemExit(
            "Certificate mismatch. Check clocks and obtain a current host profile."
        )
    except TimeoutError:
        raise SystemExit(
            stage
            + " timed out. Check host availability, private network and host logs."
        )
    except (PortalError, OSError, ValueError, http.client.HTTPException) as ex:
        raise SystemExit(f"{stage}: {ex}")


def verify_login(path, username, password):
    from frontend.portal_client import Portal

    client = Portal(path)
    client.login(username, password)
    try:
        print("Sign-in and snapshot passed. Roles:", client.user["roles"])
        matched = False
        for action in [
            "team_status",
            "my_classes",
            "list_classes",
            "qr_session_history",
            "access_catalogue",
        ]:
            if action in client.actions:
                client.request(action)
                print("PASS", action)
                matched = True
        if not matched:
            raise SystemExit(
                "No Release 26 read action was offered. Check account permissions and host version."
            )
    finally:
        client.logout()


if __name__ == "__main__":
    import argparse, getpass

    parser = argparse.ArgumentParser()
    parser.add_argument("profile", nargs="?", type=Path)
    parser.add_argument("--login", action="store_true")
    opt = parser.parse_args()
    path = opt.profile or (SAVED_PROFILE if SAVED_PROFILE.exists() else DEFAULT_PROFILE)
    check(path)
    if opt.login:
        try:
            verify_login(
                path,
                input("Portal username: ").strip(),
                getpass.getpass("Portal password: "),
            )
        except PortalError as e:
            raise SystemExit(str(e))
