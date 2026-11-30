-- Keep the existing kind and URLs: blog entries are now either creative or diary.
ALTER TABLE entries ADD COLUMN writing_type TEXT NOT NULL DEFAULT 'creative'
    CHECK (writing_type IN ('diary', 'creative', 'story'));

UPDATE entries SET writing_type = 'story' WHERE kind = 'story';

CREATE INDEX entries_writing_publication
ON entries (writing_type, status, published_at DESC);
