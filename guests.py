"""Isolated demo data. Opaque browser cookie, SHA-256 key at rest."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import re
import secrets
import time
import database

COOKIE = "voxdesk_guest"
TTL = 24 * 60 * 60
SEEDS = (("1042","headphones","shipped","10 Demo Lane"),
         ("2085","keyboard","packing","22 Sample Road"))

def initialize():
    sql = (Path(__file__).parent/"migrations/002_guests.sql").read_text()
    if database._store:
        with database._store.pool.connection() as db:
            db.execute("SET LOCAL search_path TO voxdesk")
            db.execute(sql)
            for table in ("guest_sessions","guest_orders","guest_tickets"):
                db.execute(f"ALTER TABLE voxdesk.{table} ENABLE ROW LEVEL SECURITY")
    else:
        with database.connection() as db:
            db.executescript(sql)

@contextmanager
def transaction(write=False):
    pg=database._store
    with (pg.pool.connection() if pg else database.connection()) as db:
        if not pg and write:
            db.execute("BEGIN IMMEDIATE")
        def run(sql,*args):
            if pg:
                sql=sql.replace("guest_","voxdesk.guest_").replace("?","%s")
            else:
                sql=sql.replace(" FOR UPDATE","")
            return db.execute(sql,args)
        yield run

def digest(raw):
    if raw and re.fullmatch(r"[A-Za-z0-9_-]{43}",raw):
        return sha256(raw.encode()).hexdigest()
    return None

def resolve(raw,reset=False):
    guest=digest(raw)
    now=int(time.time())
    with transaction(True) as run:
        if guest and reset:
            run("DELETE FROM guest_sessions WHERE guest=?",guest)
        elif guest and run("SELECT guest FROM guest_sessions WHERE guest=? AND expires>?",guest,now).fetchone():
            return guest,None
        run("DELETE FROM guest_sessions WHERE expires<=?",now)
        raw=secrets.token_urlsafe(32)
        guest=digest(raw)
        run("INSERT INTO guest_sessions(guest,expires) VALUES(?,?)",guest,now+TTL)
        for seed in SEEDS:
            run("INSERT INTO guest_orders(guest,id,item,status,address) VALUES(?,?,?,?,?)",guest,*seed)
        return guest,raw

def lookup(order_id,guest):
    if not order_id:
        return None
    with transaction() as run:
        return run("""SELECT o.id,o.item,o.status,o.address,o.version FROM guest_orders o
            JOIN guest_sessions s ON s.guest=o.guest
            WHERE o.guest=? AND o.id=? AND s.expires>?""",guest,order_id,int(time.time())).fetchone()

def apply(action,order_id,version,detail,guest):
    with transaction(True) as run:
        now=int(time.time())
        if not run("SELECT guest FROM guest_sessions WHERE guest=? AND expires>? FOR UPDATE",guest,now).fetchone():
            return None
        row=run("SELECT status,version FROM guest_orders WHERE guest=? AND id=? FOR UPDATE",guest,order_id).fetchone()
        if not row or row["version"]!=version:
            return None
        if action=="create_ticket" and detail:
            number=run("SELECT COALESCE(MAX(id),0)+1 AS num FROM guest_tickets WHERE guest=?",guest).fetchone()["num"]
            run("INSERT INTO guest_tickets(guest,id,order_id,issue,created) VALUES(?,?,?,?,?)",
                guest,number,order_id,detail,now)
            return number
        if row["status"]!="packing":
            return None
        if action=="cancel_order":
            run("UPDATE guest_orders SET status='cancelled', version=version+1 WHERE guest=? AND id=?",guest,order_id)
        elif action=="change_address" and detail:
            run("UPDATE guest_orders SET address=?,version=version+1 WHERE guest=? AND id=?",detail,guest,order_id)
        else:
            return None
        return True
