ALTER TABLE photos ADD COLUMN thumbnail_path TEXT;
ALTER TABLE photos ADD COLUMN original_width INTEGER;
ALTER TABLE photos ADD COLUMN original_height INTEGER;
ALTER TABLE photos ADD COLUMN source_checksum TEXT;
ALTER TABLE photos ADD COLUMN managed INTEGER NOT NULL DEFAULT 0
    CHECK (managed IN (0, 1));

CREATE UNIQUE INDEX photos_source_checksum_unique
ON photos (source_checksum)
WHERE source_checksum IS NOT NULL;
