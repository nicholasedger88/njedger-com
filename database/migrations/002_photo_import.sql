CREATE UNIQUE INDEX photos_checksum_unique ON photos (checksum);

CREATE TABLE photo_files (
    file_path TEXT PRIMARY KEY,
    photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    original_filename TEXT NOT NULL,
    is_primary INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0, 1))
);

CREATE UNIQUE INDEX photo_files_one_primary
ON photo_files (photo_id)
WHERE is_primary = 1;

ALTER TABLE albums ADD COLUMN label TEXT;
ALTER TABLE albums ADD COLUMN year INTEGER;
ALTER TABLE albums ADD COLUMN source_system TEXT;
ALTER TABLE albums ADD COLUMN source_id TEXT;

CREATE UNIQUE INDEX albums_source_reference
ON albums (source_system, source_id)
WHERE source_system IS NOT NULL AND source_id IS NOT NULL;
