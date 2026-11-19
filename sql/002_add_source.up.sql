CREATE TABLE source (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    code      TEXT NOT NULL UNIQUE CHECK (code IN ('ddinter', 'manual')),
    license   TEXT,
    version   TEXT,
    loaded_at TEXT DEFAULT CURRENT_TIMESTAMP
);
