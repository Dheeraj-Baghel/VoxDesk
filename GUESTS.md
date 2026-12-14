# Guest workspaces

The first chat or voice request gives the browser an opaque 24-hour HttpOnly, SameSite=Strict cookie. Tabs in the same browser profile share the workspace. To compare guests use a regular window and a private window. The Next.js proxy forwards only the guest cookie. HTTPS deployment must set Secure at the public proxy before launch.

FastAPI resolves a SHA-256 digest of the cookie. Neither the frontend request body nor the language model can select a guest. A voice call receives a handler bound to the same guest. A different guest cannot consume a pending confirmation, even if it has the token. Confirmations are still in process and expire after five minutes. Use one worker.

The database keeps guest_sessions, guest_orders and guest_tickets separate from the original imported data. Each guest gets fixed fictional samples, never a copy of a previous visitor’s edits. Composite keys join each ticket to the correct guest and order. The backend enforces ownership and PostgreSQL row locks serialize competing writes. RLS is enabled; the server uses the owner role and enforces the guest filter itself.

New chat clears the conversation. Reset demo replaces the cookie, removes the previous guest and cascades through its orders and tickets. Old tabs may still display already-rendered messages until refreshed. Expired records are inaccessible and are purged when a new workspace is created. Expiration is not a scheduled deletion guarantee.

Start the existing FastAPI launcher after applying the business migration. It creates missing guest tables automatically from migrations/002_guests.sql. Run .venv/bin/python -m unittest test_guests test_llm test_api test_latency test_rag for local checks. See POSTGRES.md for the PostgreSQL test socket.

This is anonymous demo separation, not verified identity. Anyone with the same cookie shares the demo. Use only fictional data; public deployment still needs HTTPS, usage limits and restricted database privileges.
