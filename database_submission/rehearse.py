"""Use the real R24 client and service against the synthetic local exam database only."""
import sys, secrets, socket, tempfile, subprocess
from pathlib import Path
from contextlib import contextmanager
from threading import Thread
from getpass import getpass
import psycopg
from psycopg import sql
from argon2 import PasswordHasher
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend import team_tls
from backend.settings import make_engine
from backend.setup_portal import grant_runtime
from backend.upgrade_live import apply
from backend.portal_service import TeamServer

@contextmanager
def practice(port,owner,password,login):
    if not 12<=len(login)<=256 or not login.strip():raise ValueError('Choose a new practice password of 12 to 256 characters.')
    db=dict(host="127.0.0.1",port=int(port),dbname="uslp_group3_exam")
    name="uslp_exam_"+secrets.token_hex(9)
    args=dict(**db,user=name,password=secrets.token_urlsafe(36))
    role=sql.Identifier(name)
    with psycopg.connect(**db,user=owner,password=password,autocommit=True) as c:
        if not c.execute("SELECT pg_try_advisory_lock(hashtext('group3.exam'))").fetchone()[0]:
            raise ValueError("Practice server already open.")
        with c.transaction():
            if not c.execute("""SELECT EXISTS (SELECT 1 FROM uslp.class_lists WHERE source_filename='sample.txt'
             AND class_label='BSEM Year 2') AND EXISTS(SELECT FROM uslp.users WHERE username='exam.admin' AND NOT is_active AND password_hash IS NULL)""").fetchone()[0]:
                raise ValueError("Expected the fresh exam fixture with an inactive exam.admin. Check the database before continuing.")
            grant_runtime(c,args,True)
            apply(c,name)
            from backend.upgrade26 import apply as team_update
            team_update(c,name)
            c.execute("UPDATE uslp.users SET is_active=true,password_hash=%s,failed_login_attempts=0,locked_until=NULL WHERE username='exam.admin'",(PasswordHasher().hash(login),))
        try:
            engine=make_engine(args)
            try:
                with tempfile.TemporaryDirectory() as d:
                    old=team_tls.CONFIG
                    try:
                        team_tls.CONFIG=Path(d)/'connection.json'
                        with socket.socket() as sk:
                            sk.bind(('127.0.0.1',0))
                            api_port=sk.getsockname()[1]
                        ctx,profile=team_tls.server_identity('127.0.0.1',api_port)
                        with TeamServer('127.0.0.1',api_port,engine,ctx) as server:
                            thread=Thread(target=server.serve_forever,daemon=True)
                            thread.start()
                            try:yield profile
                            finally:server.shutdown();thread.join()
                    finally:team_tls.CONFIG=old
            finally:engine.dispose()
        finally:
            c.execute("UPDATE uslp.users SET is_active=false,password_hash=NULL WHERE username='exam.admin'")
            c.execute(sql.SQL("ALTER ROLE {} NOLOGIN").format(role))
            # Revoke only this run's generated grants. No existing role is reused.
            c.execute(sql.SQL("DROP OWNED BY {} RESTRICT").format(role))
            c.execute(sql.SQL("DROP ROLE {}").format(role))

if __name__=='__main__':
    port=input("Local PostgreSQL port [5432] ").strip() or "5432"
    user=input("Exam database owner [postgres] ").strip() or "postgres"
    secret=getpass("PostgreSQL owner password ")
    pw=getpass("Choose a practice password for exam.admin (12+ characters) ")
    if pw!=getpass("Repeat practice password "):raise SystemExit("Passwords differ.")
    with practice(port,user,secret,pw) as profile:
        print("Sign in as exam.admin. Close the GUI normally to finish cleanup.",flush=True)
        subprocess.run([sys.executable,str(ROOT/'main.py'),'--profile',str(profile)],cwd=ROOT,check=True)
