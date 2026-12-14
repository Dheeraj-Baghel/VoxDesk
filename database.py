"""Business storage router. SQLite remains available for offline development."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

DB = Path(__file__).with_name("voxdesk.sqlite3")

_store = None

def configure(url):
    global _store
    if url:
        from pg_store import Store
        _store = Store(url)
    else:
        initialize()

def shutdown():
    global _store
    if _store:
        _store.pool.close()
        _store=None

def engine():
    return "postgresql" if _store else "sqlite"

@contextmanager
def connection():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()

def initialize():
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS orders(
          id TEXT PRIMARY KEY, customer INTEGER REFERENCES customers(id),
          item TEXT NOT NULL, status TEXT CHECK(status IN ('packing','shipped','cancelled')),
          address TEXT NOT NULL, version INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tickets(
          id INTEGER PRIMARY KEY, order_id TEXT REFERENCES orders(id),
          issue TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
        INSERT OR IGNORE INTO customers VALUES(1,'Demo customer');
        INSERT OR IGNORE INTO orders(id,customer,item,status,address) VALUES
          ('1042',1,'headphones','shipped','10 Demo Lane'),
          ('2085',1,'keyboard','packing','22 Sample Road');
        """)

def lookup(order_id):
    if _store:
        return _store.lookup(order_id)
    with connection() as db:
        return db.execute("SELECT * FROM orders WHERE id=? AND customer=1",(order_id,)).fetchone()

def apply(action, order_id, version, detail):
    if _store:
        return _store.apply(action,order_id,version,detail)
    # Serialize writes and re-check eligibility inside the transaction.
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM orders WHERE id=? AND customer=1",(order_id,)).fetchone()
        if not row or row["version"] != version:
            return None
        if action == "create_ticket" and detail:
            return db.execute("INSERT INTO tickets(order_id,issue) VALUES(?,?)",
                              (order_id,detail)).lastrowid
        if row["status"] != "packing":
            return None
        if action == "cancel_order":
            db.execute("UPDATE orders SET status='cancelled',version=version+1 WHERE id=?",(order_id,))
        elif action == "change_address" and detail:
            db.execute("UPDATE orders SET address=?,version=version+1 WHERE id=?",(detail,order_id))
        else:
            return None
        return True
