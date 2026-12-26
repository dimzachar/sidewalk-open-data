-- What visitors and the page itself tell us. No names, addresses or IP addresses are stored.
CREATE TABLE reports (
	id INTEGER PRIMARY KEY,
	created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
	segment_id TEXT NOT NULL,
	part TEXT NOT NULL CHECK (part IN ('road', 'left', 'right', 'other')),
	width_m REAL,
	note TEXT NOT NULL DEFAULT '',
	version TEXT NOT NULL,
	status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'fixed', 'declined')),
	answer TEXT NOT NULL DEFAULT ''
);
CREATE INDEX reports_created ON reports (created_at);
-- the same fault on the same day is one row with a count
CREATE TABLE faults (
	id INTEGER PRIMARY KEY,
	day TEXT NOT NULL DEFAULT (date('now')),
	source TEXT NOT NULL CHECK (source IN ('page', 'worker')),
	message TEXT NOT NULL,
	place TEXT NOT NULL DEFAULT '',
	version TEXT NOT NULL,
	count INTEGER NOT NULL DEFAULT 1,
	last_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
	UNIQUE (day, source, message, place, version)
);
-- the last known state of each source and of the backup
CREATE TABLE checks (
	name TEXT PRIMARY KEY,
	value TEXT,
	previous TEXT,
	changed_at TEXT,
	checked_at TEXT NOT NULL,
	failing_since TEXT,
	problem TEXT
);
