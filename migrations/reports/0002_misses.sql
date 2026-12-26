-- What visitors looked for in vain: one total a day for each kind and place. Never the typed text, nothing about the visitor.
-- kind: `town` is a municipality that is not on the map. `search` is any other search that found nothing, and `route` two points
-- that no mapped street joins, both by the town that was open.
CREATE TABLE misses (
	day TEXT NOT NULL DEFAULT (date('now')),
	kind TEXT NOT NULL CHECK (kind IN ('town', 'search', 'route')),
	place TEXT NOT NULL,
	count INTEGER NOT NULL DEFAULT 1,
	PRIMARY KEY (day, kind, place)
) WITHOUT ROWID;
