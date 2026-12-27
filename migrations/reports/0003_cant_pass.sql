-- "I can't pass here": how often it was pressed for a street. Nothing about who pressed. A street with a name that others in the town have too has a spot, "lat,lon".
CREATE TABLE cant_pass (
	town TEXT NOT NULL,
	street TEXT NOT NULL,
	spot TEXT NOT NULL,
	count INTEGER NOT NULL DEFAULT 1,
	since TEXT NOT NULL DEFAULT (date('now')),
	PRIMARY KEY (town, street, spot)
) WITHOUT ROWID;
-- the same by day, so that a flood can be seen and taken out again
CREATE TABLE cant_pass_days (
	day TEXT NOT NULL DEFAULT (date('now')),
	town TEXT NOT NULL,
	street TEXT NOT NULL,
	spot TEXT NOT NULL,
	count INTEGER NOT NULL DEFAULT 1,
	PRIMARY KEY (day, town, street, spot)
) WITHOUT ROWID;
-- Which connections pressed today, as a code that only the salt of the day can make again. Both are deleted the following night.
CREATE TABLE cant_pass_seen (
	day TEXT NOT NULL DEFAULT (date('now')),
	who TEXT NOT NULL,
	town TEXT NOT NULL,
	street TEXT NOT NULL,
	spot TEXT NOT NULL,
	PRIMARY KEY (day, who, town, street, spot)
) WITHOUT ROWID;
CREATE TABLE cant_pass_salt (day TEXT PRIMARY KEY DEFAULT (date('now')), salt TEXT NOT NULL) WITHOUT ROWID;
