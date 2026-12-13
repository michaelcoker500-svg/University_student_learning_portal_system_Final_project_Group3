"""Write a password-encrypted PostgreSQL custom archive. Never overwrite or restore a database."""

import argparse, getpass, hashlib, os, shutil, subprocess, tempfile
from datetime import datetime, timezone
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .settings import read_connection

MAGIC = b"USLP23"


def cipher(password, salt):
    return AESGCM(
        hashlib.scrypt(password.encode(), salt=salt, n=2**16, r=8, p=1, dklen=32, maxmem=128 * 1024**2)
    )


def encrypt(source, target, password):
    salt = os.urandom(16)
    key = cipher(password, salt)
    target.write(MAGIC + salt)
    i = 0
    while True:
        chunk = source.read(1024**2)
        block = key.encrypt(i.to_bytes(12, "big"), chunk, MAGIC)
        target.write(len(block).to_bytes(4, "big") + block)
        if not chunk:
            break
        i += 1


def decrypt(source, target, password):
    if source.read(len(MAGIC)) != MAGIC:
        raise ValueError("Unknown format")
    key = cipher(password, source.read(16))
    i = 0
    while True:
        size = int.from_bytes(source.read(4), "big")
        if not 16 <= size <= 1024**2 + 16:
            raise ValueError("Truncated archive")
        chunk = key.decrypt(i.to_bytes(12, "big"), source.read(size), MAGIC)
        if not chunk:
            if source.read(1):
                raise ValueError("Unexpected trailing data")
            return
        target.write(chunk)
        i += 1


def tool(name):
    candidate = shutil.which(name)
    if candidate:
        return candidate
    for p in sorted(
        (Path(os.getenv("ProgramFiles", "C:/Program Files")) / "PostgreSQL").glob(
            "*/bin/" + name + ".exe"
        ),
        reverse=True,
    ):
        return str(p)
    raise ValueError("Install the PostgreSQL command line tools and add them to PATH.")


def backup(cfg, folder, user, password, owner_password=None):
    folder = Path(folder).resolve()
    if folder.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Choose a backup directory outside the project.")
    folder.mkdir(exist_ok=True, parents=True)
    dest = folder / datetime.now(timezone.utc).strftime("USLP-%Y%m%dT%H%M%S%fZ.enc")
    args = [
        tool("pg_dump"),
        "-Fc",
        "-w",
        "-h",
        cfg["host"],
        "-p",
        str(cfg["port"]),
        "-U",
        user,
        "-d",
        cfg["dbname"],
    ]
    env = os.environ.copy()
    if owner_password:
        env["PGPASSWORD"] = owner_password
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        temp = Path(tmp) / "pending"
        with subprocess.Popen(args, stdout=subprocess.PIPE, env=env) as proc:
            with temp.open("xb") as target:
                encrypt(proc.stdout, target, password)
            if proc.wait() != 0:
                raise ValueError("pg_dump failed. No backup published.")
        with (
            temp.open("rb") as f,
            subprocess.Popen(
                [tool("pg_restore"), "--list"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL
            ) as check,
        ):
            # pg_restore --list may exit after the table of contents. Verify the whole file separately.
            with open(os.devnull, "wb") as sink:
                decrypt(f, sink, password)
            f.seek(0)
            try:
                decrypt(f, check.stdin, password)
                check.stdin.close()
            except BrokenPipeError:
                pass
            if check.wait() != 0:
                raise ValueError("Unreadable archive.")
        temp.rename(dest)
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--decrypt", type=Path)
    parser.add_argument("--owner", default="postgres")
    parser.add_argument(
        "--key-file", type=Path, help="Protected external passphrase file for scheduled runs with pgpass"
    )
    args = parser.parse_args()
    if args.destination.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Use an external location.")
    if args.key_file and args.key_file.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep backup keys outside the project.")
    secret = (
        args.key_file.read_text().strip()
        if args.key_file
        else getpass.getpass("Backup passphrase (keep securely): ")
    )
    if args.decrypt:
        with tempfile.TemporaryDirectory(dir=args.destination.parent) as directory:
            file = Path(directory) / "verified.dump"
            with args.decrypt.open("rb") as src, file.open("xb") as dst:
                decrypt(src, dst, secret)
            with args.destination.open("xb") as out, file.open("rb") as src:
                shutil.copyfileobj(src, out)
        print("Decrypted for recovery. Protect the unencrypted dump.")
    else:
        if len(secret) < 16 or (not args.key_file and getpass.getpass("Confirm passphrase: ") != secret):
            raise ValueError("Use matching backup passphrases of 16+ characters.")
        print(
            backup(
                read_connection(),
                args.destination,
                args.owner,
                secret,
                None if args.key_file else getpass.getpass("Database owner password: "),
            )
        )


if __name__ == "__main__":
    from cryptography.exceptions import InvalidTag

    try:
        main()
    except InvalidTag:
        raise SystemExit("Wrong passphrase or damaged file.") from None
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from None
