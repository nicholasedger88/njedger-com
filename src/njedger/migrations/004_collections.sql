ALTER TABLE collections ADD COLUMN status TEXT NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft', 'published'));
ALTER TABLE collections ADD COLUMN published_at TEXT;

CREATE INDEX collections_publication
ON collections (status, title);
