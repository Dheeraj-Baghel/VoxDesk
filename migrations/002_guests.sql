CREATE TABLE IF NOT EXISTS guest_sessions (
    guest TEXT PRIMARY KEY,
    expires BIGINT NOT NULL
);
CREATE INDEX IF NOT EXISTS guest_expiry ON guest_sessions(expires);
CREATE TABLE IF NOT EXISTS guest_orders (
    guest TEXT NOT NULL REFERENCES guest_sessions(guest) ON DELETE CASCADE,
    id TEXT NOT NULL,
    item TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('packing','shipped','cancelled')),
    address TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (guest,id)
);
CREATE TABLE IF NOT EXISTS guest_tickets (
    guest TEXT NOT NULL,
    id INTEGER NOT NULL,
    order_id TEXT NOT NULL,
    issue TEXT NOT NULL,
    created BIGINT NOT NULL,
    PRIMARY KEY (guest,id),
    FOREIGN KEY (guest,order_id) REFERENCES guest_orders(guest,id) ON DELETE CASCADE
);
