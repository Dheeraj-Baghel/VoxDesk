# VoxDesk business data migration

Customers, orders and tickets move together. The policy embedding cache is separate and remains local. The code still models a single fictional customer. Do not expose this demo to untrusted users.

## Cutover

1. In the Supabase project, use Connect and copy the Session pooler PostgreSQL URI on port 5432. Replace the password placeholder with the URL-encoded database password. Save it only in the project root .env as DATABASE_URL. Keep it out of the frontend and Git. See https://supabase.com/docs/guides/database/connecting-to-postgres.
2. Stop writes to the old backend. Keep the original voxdesk.sqlite3. Run `.venv/bin/python migrate.py` in the VoxDesk root. Do not start the new server if the import fails.
3. The script reads SQLite in read-only mode, opens a PostgreSQL transaction, creates the private voxdesk schema, copies the rows and compares every field. Existing identical rows are accepted. Different target data aborts the transaction. It does not overwrite records or synchronize later changes.
4. Restart FastAPI. Check http://127.0.0.1:8766/health for database=postgresql. Test a read from the dashboard. In Supabase SQL Editor you can check counts with the following query.

```sql
select 'customers' as table_name, count(*) from voxdesk.customers
union all select 'orders', count(*) from voxdesk.orders
union all select 'tickets', count(*) from voxdesk.tickets;
```

## How it works

The backend reads DATABASE_URL once on startup. If blank, it uses SQLite. A configured but unavailable PostgreSQL database causes startup to fail instead of silently splitting the data. The backend uses psycopg with a pool of one to four connections. Network connections require TLS. Tables have row-level security enabled and are accessed using the server-side database owner. Browser clients never connect to PostgreSQL. Use a dedicated least-privilege role before a public deployment.

An order update locks the target row with SELECT FOR UPDATE. The backend checks the expected version and current eligibility before writing. The second of two competing edits using the same version will be rejected. Confirmation tokens still live in the Python process. Keep one worker until session isolation and persistent confirmation handling are added.

## Recovery

Before accepting new writes you may clear DATABASE_URL and restart to resume the unchanged SQLite file. After PostgreSQL receives writes, the original SQLite file is stale. Reconcile or export the new data before reverting. Never commit database URLs or database dumps.

## Tests

Run `.venv/bin/python -m unittest test_api test_llm test_rag test_latency`. The separate test_postgres integration suite requires VOXDESK_TEST_SOCKET pointing to a disposable local PostgreSQL cluster with a vox admin role. It creates and removes only a randomly named test database. It never uses the Supabase URL.
