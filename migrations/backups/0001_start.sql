-- A nightly copy of the reports, in a database of its own.
CREATE TABLE backups (
	day TEXT NOT NULL,
	part INTEGER NOT NULL,
	rows INTEGER NOT NULL,
	sha256 TEXT NOT NULL,
	body TEXT NOT NULL,
	PRIMARY KEY (day, part)
);
-- each night the copy is restored here and compared with the original
CREATE TABLE restore_test (
	id INTEGER PRIMARY KEY, created_at TEXT, segment_id TEXT, part TEXT, width_m REAL, note TEXT, version TEXT, status TEXT, answer TEXT
);
