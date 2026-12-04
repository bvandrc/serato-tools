-- The tables of Serato DJ Pro 4.0.10's root.sqlite (schema version 202) that serato-tools writes a track's rating
-- to, as Serato created them (sqlite_master), for the tests to build one from.

CREATE TABLE serato
(
	database_name			TEXT DEFAULT '',
	time_created			INTEGER NOT NULL,
	time_last_connected		INTEGER DEFAULT NULL,
	last_master_uuid		BLOB DEFAULT NULL,
	revision				INT DEFAULT 0
);

CREATE TRIGGER serato__singlerow
BEFORE INSERT ON serato
	WHEN (SELECT COUNT(*) FROM serato) >= 1
	BEGIN
		SELECT RAISE(FAIL, 'no way');
	END;

CREATE TABLE asset
(
	id							INTEGER PRIMARY KEY AUTOINCREMENT,
	revision					INTEGER NOT NULL,
	portable_id					TEXT NOT NULL DEFAULT '',
	file_name					TEXT DEFAULT NULL,
	file_size					INTEGER,
	file_bit_rate				REAL,
	file_sample_rate			REAL,
	type						TEXT NOT NULL DEFAULT '',
	format						TEXT NOT NULL DEFAULT '',
	artist						TEXT NOT NULL DEFAULT '',
	color						INTEGER,
	comments					TEXT NOT NULL DEFAULT '',
	comment_language			TEXT NOT NULL DEFAULT '',
	comment_descriptor			TEXT NOT NULL DEFAULT '',
	grouping					TEXT NOT NULL DEFAULT '',
	remixer						TEXT NOT NULL DEFAULT '',
	name						TEXT NOT NULL DEFAULT '',
	album						TEXT NOT NULL DEFAULT '',
	composer					TEXT NOT NULL DEFAULT '',
	year						TEXT NOT NULL DEFAULT '',
	genre						TEXT NOT NULL DEFAULT '',
	key							TEXT NOT NULL DEFAULT '',
	label						TEXT NOT NULL DEFAULT '',
	rating						REAL CHECK (rating IS NULL OR (rating BETWEEN 0 AND 1)),
	emoji						TEXT NOT NULL DEFAULT '',
	bpm							REAL,
	length_sec					INTEGER,
	length_ms					INTEGER,
	time_added					INTEGER NOT NULL DEFAULT (strftime('%s', 'now')),
	time_modified				INTEGER NOT NULL DEFAULT (strftime('%s', 'now')),
	part_of_set					TEXT NOT NULL DEFAULT '',
	track_number				TEXT NOT NULL DEFAULT '',
	video_portable_id			TEXT,
	is_corrupt					INTEGER NOT NULL DEFAULT 0, -- boolean
	corrupt_description			TEXT,
	is_missing					INTEGER NOT NULL DEFAULT 0, -- boolean
	is_readonly					INTEGER NOT NULL DEFAULT 0, -- boolean
	is_beatgrid_locked			INTEGER NOT NULL DEFAULT 0, -- boolean
	third_party_type			INTEGER CHECK( third_party_type IS NOT NULL AND third_party_type >= 0 ) DEFAULT 0,
	is_stale					INTEGER NOT NULL DEFAULT 0, -- boolean
	is_whitelabel				INTEGER NOT NULL DEFAULT 0, -- boolean
	is_karaoke					INTEGER NOT NULL DEFAULT 0, -- boolean
	dj_play_count				INTEGER,
	dj_recently_played			INTEGER NOT NULL DEFAULT 0, -- boolean
	analysis_flags				INTEGER NOT NULL DEFAULT 0, -- bitmap
	architectures				INTEGER NOT NULL DEFAULT 0, -- bitmap
	stems_analyze_state			INTEGER NOT NULL DEFAULT 0, -- bitmap
    type_specific_data			TEXT
);

CREATE UNIQUE INDEX asset__unique_portable_id ON asset ( portable_id COLLATE NOCASE );
