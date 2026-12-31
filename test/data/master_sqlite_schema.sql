-- The tables of Serato DJ Pro 4's master.sqlite (schema version 202) that SqliteLibrary reads, as Serato
-- created them (sqlite_master), for the tests to build a library from. Written by test/helpers/sqlite_library.py.

CREATE TABLE location
(
	id						INTEGER PRIMARY KEY,
	path					TEXT,
	uuid					BLOB,
	revision				INT NOT NULL DEFAULT 0,
	show_when_disconnected  INT NOT NULL DEFAULT 0,
	last_sync_time			INTEGER NOT NULL DEFAULT 0,
	last_sync_secret		INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE connection
(
	location_id     INTEGER PRIMARY KEY NOT NULL,
	database_uri    TEXT NOT NULL
);

CREATE TABLE space
(
	id						INTEGER PRIMARY KEY,
	name					TEXT NOT NULL,
	
	UNIQUE(name COLLATE NOCASE)
);

CREATE TABLE asset
(
	id							INTEGER PRIMARY KEY AUTOINCREMENT,
	external_id					INTEGER NOT NULL,
	location_id					INTEGER NOT NULL,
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
	type_specific_data			TEXT,

	-- Normalized searchable columns
	file_name_norm				TEXT,
	name_norm					TEXT,
	artist_norm					TEXT,
	album_norm					TEXT,
	genre_norm					TEXT,
	comments_norm				TEXT,
	label_norm					TEXT,
	remixer_norm				TEXT,
	grouping_norm				TEXT,
	composer_norm				TEXT,
	year_norm					TEXT,
	key_norm					TEXT,

	-- Pre-calculated columns
	key_value					INTEGER NOT NULL DEFAULT -1,

	FOREIGN KEY(location_id) REFERENCES location(id) ON DELETE CASCADE
);

CREATE TABLE container
(
	id						INTEGER PRIMARY KEY AUTOINCREMENT,
	parent_id				INTEGER DEFAULT NULL,
	name					TEXT NOT NULL,
	type					INTEGER CHECK( type IS NOT NULL AND type >= 0 ) DEFAULT 1,
	list_order				INTEGER NOT NULL,
	space_id				INTEGER DEFAULT NULL,
	time_added				INTEGER NOT NULL DEFAULT (strftime('%s', 'now')),
	expanded				INTEGER NOT NULL DEFAULT 0, -- boolean
	portable_id				TEXT NOT NULL DEFAULT '',
	color					INTEGER,
	
	UNIQUE(parent_id, name COLLATE NOCASE, type),
	FOREIGN KEY(parent_id) REFERENCES container(id) ON DELETE CASCADE,
	FOREIGN KEY(space_id) REFERENCES space(id) ON DELETE CASCADE
);

CREATE TABLE location_container
(
	id						INTEGER PRIMARY KEY,
	container_id			INTEGER NOT NULL,
	location_id				INTEGER NOT NULL,
	external_container_id	INTEGER,

	UNIQUE( container_id, location_id ),
	FOREIGN KEY( container_id ) REFERENCES container( id ) ON DELETE CASCADE,
	FOREIGN KEY( location_id ) REFERENCES location( id ) ON DELETE CASCADE
);

CREATE TABLE container_asset
(
	id                          INTEGER PRIMARY KEY AUTOINCREMENT,
	asset_id					INTEGER NOT NULL,
	location_container_id       INTEGER NOT NULL,
	space_asset_id              INTEGER NOT NULL,
	external_container_asset_id INTEGER,
	list_order                  INTEGER NOT NULL,
	time_added                  INTEGER NOT NULL DEFAULT (strftime('%s', 'now')),

	FOREIGN KEY( location_container_id ) REFERENCES location_container( id ) ON DELETE CASCADE,
	FOREIGN KEY( space_asset_id ) REFERENCES space_asset( id ) ON DELETE CASCADE
);

CREATE TABLE smart_crate_rules
(
	container_id				INTEGER NOT NULL PRIMARY KEY,
	version						INTEGER NOT NULL,
	rules						TEXT NOT NULL,

	FOREIGN KEY( container_id ) REFERENCES container( id ) ON DELETE CASCADE
);

CREATE TABLE dj_container_metadata
(
	container_id				INTEGER PRIMARY KEY,
	export_state				INTEGER NOT NULL DEFAULT 0, -- DjContainerExportState
	filename					TEXT,
	
	FOREIGN KEY (container_id) REFERENCES container(id) ON DELETE CASCADE
);
