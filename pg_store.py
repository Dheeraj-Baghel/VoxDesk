"""PostgreSQL business storage. Credentials never leave the backend."""
from urllib.parse import urlsplit
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

def options(url):
    # Tests use a private Unix socket. Require TLS on every network connection.
    if url.startswith("host=/"):
        return {}
    if not url.startswith(("postgresql://","postgres://")) or not urlsplit(url).hostname:
        raise ValueError("Expected a PostgreSQL URI")
    if "[YOUR-PASSWORD]" in url:
        raise ValueError("Replace the database password placeholder")
    return {"sslmode":"require"}

class Store:
    def __init__(self,url):
        self.pool=ConnectionPool(url,min_size=1,max_size=4,timeout=8,open=False,
            kwargs={**options(url),"row_factory":dict_row,"connect_timeout":6,
                    "prepare_threshold":None},check=ConnectionPool.check_connection)
        try:
            self.pool.open(wait=True,timeout=12)
            with self.pool.connection() as db:
                db.execute("SELECT id FROM voxdesk.orders LIMIT 1")
        except Exception:
            self.pool.close()
            raise RuntimeError("PostgreSQL unavailable. Check DATABASE_URL and run migrate.py first.") from None

    def lookup(self,order_id):
        with self.pool.connection() as db:
            return db.execute("SELECT * FROM voxdesk.orders WHERE id=%s AND customer=1",
                              (order_id,)).fetchone()

    def apply(self,action,order_id,version,detail):
        with self.pool.connection() as db:
            row=db.execute("""SELECT status,version FROM voxdesk.orders
                WHERE id=%s AND customer=1 FOR UPDATE""",(order_id,)).fetchone()
            if not row or row["version"]!=version:
                return None
            if action=="create_ticket" and detail:
                return db.execute("""INSERT INTO voxdesk.tickets(order_id,issue)
                    VALUES(%s,%s) RETURNING id""",(order_id,detail)).fetchone()["id"]
            if row["status"]!="packing":
                return None
            if action=="cancel_order":
                db.execute("UPDATE voxdesk.orders SET status='cancelled', version=version+1 WHERE id=%s",(order_id,))
            elif action=="change_address" and detail:
                db.execute("UPDATE voxdesk.orders SET address=%s, version=version+1 WHERE id=%s",(detail,order_id))
            else:
                return None
            return True
