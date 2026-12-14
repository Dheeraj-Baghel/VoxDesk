"""Explicit, non-overwriting SQLite -> PostgreSQL import and verification."""
import sqlite3
from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path
import psycopg
from backend.config import Settings, ROOT
from pg_store import options

TABLES={"customers":"id,name","orders":"id,customer,item,status,address,version",
        "tickets":"id,order_id,issue,created"}

def migrate(source:Path,url:str):
    if not url:
        raise ValueError("Missing DATABASE_URL")
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as src:
        src.execute("BEGIN")
        snapshot={t:src.execute(f"SELECT {cols} FROM {t} ORDER BY id").fetchall()
                  for t,cols in TABLES.items()}
        snapshot["tickets"]=[(*r[:3],datetime.fromisoformat(r[3]).replace(tzinfo=timezone.utc))
                             for r in snapshot["tickets"]]
    with psycopg.connect(url,connect_timeout=8,**options(url)) as db:
        db.execute("SET LOCAL lock_timeout='5s'")
        db.execute("SELECT pg_advisory_xact_lock(43956123)")
        db.execute((ROOT/"migrations/001_business.sql").read_text())
        db.execute("LOCK TABLE voxdesk.customers,voxdesk.orders,voxdesk.tickets IN EXCLUSIVE MODE")
        def read():
            return {t:db.execute(f"SELECT {cols} FROM voxdesk.{t} ORDER BY id").fetchall()
                    for t,cols in TABLES.items()}
        existing=read()
        if any(existing.values()) and existing!=snapshot:
            raise FileExistsError("Different data already exists. No changes applied.")
        if not any(existing.values()):
            for table,rows in snapshot.items():
                columns=TABLES[table]
                placeholders=','.join(['%s']*len(columns.split(',')))
                if rows:
                    with db.cursor() as cur:
                        cur.executemany(f"INSERT INTO voxdesk.{table} ({columns}) VALUES ({placeholders})",rows)
            if snapshot["tickets"]:
                next_id=max(1,snapshot["tickets"][-1][0]+1)
                db.execute(f"ALTER TABLE voxdesk.tickets ALTER COLUMN id RESTART WITH {int(next_id)}")
        if read()!=snapshot:
            raise RuntimeError("Row verification failed")
    return {name:len(rows) for name,rows in snapshot.items()}

if __name__=="__main__":
    try:
        print("Verified:",migrate(ROOT/"voxdesk.sqlite3",Settings.load().database_url))
    except FileExistsError:
        raise SystemExit("Target contains different data. No records overwritten.") from None
    except Exception as exc:
        raise SystemExit(f"Import stopped ({type(exc).__name__}). Check DATABASE_URL, access and source database.") from None
