DROP TABLE IF EXISTS indicators;
DROP TABLE IF EXISTS observations;
DROP TABLE IF EXISTS completeness;
DROP TABLE IF EXISTS flags;

CREATE TABLE indicators (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    code TEXT,
    programme_area TEXT
);

CREATE TABLE observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    district TEXT NOT NULL,
    indicator_id TEXT NOT NULL,
    period TEXT NOT NULL,
    value REAL,
    UNIQUE(district, indicator_id, period)
);

CREATE TABLE completeness (
    district TEXT NOT NULL,
    period TEXT NOT NULL,
    reported INTEGER,
    expected INTEGER,
    completeness_pct REAL,
    PRIMARY KEY (district, period)
);

CREATE TABLE flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    district TEXT NOT NULL,
    indicator TEXT NOT NULL,
    period TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);