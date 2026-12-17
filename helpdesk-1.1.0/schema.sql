CREATE TABLE IF NOT EXISTS queues (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
    password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('agent', 'admin'))
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL, customer_email TEXT NOT NULL, subject TEXT NOT NULL,
    language TEXT NOT NULL, script TEXT NOT NULL, language_confidence REAL NOT NULL,
    category TEXT NOT NULL, category_confidence REAL NOT NULL,
    urgency TEXT NOT NULL, urgency_confidence REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    queue_id INTEGER NOT NULL REFERENCES queues(id),
    first_queue_id INTEGER NOT NULL REFERENCES queues(id),
    created_at TEXT NOT NULL, due_at TEXT NOT NULL, first_reply_at TEXT,
    assigned_to INTEGER REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    sender TEXT NOT NULL CHECK (sender IN ('customer', 'agent', 'note')),
    author TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rules (
    category TEXT PRIMARY KEY, queue_id INTEGER NOT NULL REFERENCES queues(id)
);
CREATE TABLE IF NOT EXISTS options (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS corrections (
    id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    field TEXT NOT NULL, old_value TEXT NOT NULL, new_value TEXT NOT NULL,
    agent TEXT NOT NULL, created_at TEXT NOT NULL
);
INSERT OR IGNORE INTO queues (name) VALUES
    ('security'), ('triage'), ('billing'), ('technical'), ('account'), ('general');
INSERT OR IGNORE INTO rules (category, queue_id)
    SELECT 'billing', id FROM queues WHERE name = 'billing' UNION ALL
    SELECT 'technical', id FROM queues WHERE name = 'technical' UNION ALL
    SELECT 'security', id FROM queues WHERE name = 'security' UNION ALL
    SELECT 'account', id FROM queues WHERE name = 'account' UNION ALL
    SELECT 'other', id FROM queues WHERE name = 'general';
INSERT OR IGNORE INTO options (name, value) VALUES ('threshold', '0.45');
