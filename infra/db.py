"""Manage a project-only PostgreSQL cluster on Windows."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api"))
from config.settings import LOCAL, DATABASES

cfg = DATABASES["default"]
pgbin = ROOT / "infra/node_modules/@embedded-postgres/windows-x64/native/bin"
cluster = LOCAL / "postgres"
if cfg["HOST"] != "127.0.0.1" or os.getenv("PGPASSWORD") or cfg["USER"] != "clickup":
    sys.exit("External DB settings detected. Manage the database externally.")


def pg(command, *args, check=True):
    return subprocess.run([pgbin / (command + ".exe"), "-D", cluster, *args], check=check)


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        pg("pg_ctl", "stop", "-m", "fast")
        sys.exit()
    if not (cluster / "PG_VERSION").exists():
        pg("initdb", "-U", "postgres", "--pwfile", LOCAL / "PGPASSWORD",
           "-A", "scram-sha-256", "--locale=C", "-E", "UTF8")
    if pg("pg_ctl", "status", check=False).returncode:
        port = int(cfg["PORT"])
        pg("pg_ctl", "start", "-w", "-l", LOCAL / "postgres.log", "-o", f"-p {port} -h 127.0.0.1")
    import psycopg
    from psycopg import sql

    with psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname="postgres",
                         user="postgres", password=cfg["PASSWORD"], autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='clickup'").fetchone():
            db.execute(sql.SQL("CREATE ROLE clickup LOGIN CREATEDB PASSWORD {}").format(sql.Literal(cfg["PASSWORD"])))
        if not db.execute("SELECT 1 FROM pg_database WHERE datname=%s", [cfg["NAME"]]).fetchone():
            db.execute(sql.SQL("CREATE DATABASE {} OWNER clickup").format(sql.Identifier(cfg["NAME"])))
        print(db.execute("SELECT version()").fetchone()[0])
