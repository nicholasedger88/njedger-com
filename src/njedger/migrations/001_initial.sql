CREATE TABLE photos (
    id INTEGER PRIMARY KEY,
    file_path TEXT NOT NULL UNIQUE,
    original_filename TEXT NOT NULL,
    checksum TEXT NOT NULL,
    width INTEGER CHECK (width IS NULL OR width > 0),
    height INTEGER CHECK (height IS NULL OR height > 0),
    alt_text TEXT,
    caption TEXT,
    captured_at TEXT,
    camera_make TEXT,
    camera_model TEXT,
    lens TEXT,
    exposure_seconds REAL,
    aperture REAL,
    iso INTEGER,
    focal_length_mm REAL,
    orientation INTEGER,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    source_system TEXT,
    source_id TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_system, source_id)
);

CREATE TABLE entries (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('blog', 'story')),
    slug TEXT NOT NULL,
    title TEXT NOT NULL,
    excerpt TEXT,
    body TEXT NOT NULL,
    body_format TEXT NOT NULL CHECK (body_format IN ('plain', 'html')),
    status TEXT NOT NULL CHECK (status IN ('draft', 'published')),
    published_at TEXT,
    featured_photo_id INTEGER REFERENCES photos(id) ON DELETE SET NULL,
    source_system TEXT,
    source_id TEXT,
    source_path TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (kind, slug),
    UNIQUE (source_system, source_id)
);

CREATE INDEX entries_publication
ON entries (kind, status, published_at DESC);

CREATE TABLE entry_photos (
    entry_id INTEGER NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE RESTRICT,
    position INTEGER NOT NULL CHECK (position >= 0),
    caption_override TEXT,
    PRIMARY KEY (entry_id, photo_id),
    UNIQUE (entry_id, position)
);

CREATE TABLE albums (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT,
    status TEXT NOT NULL CHECK (status IN ('draft', 'published')),
    published_at TEXT,
    cover_photo_id INTEGER REFERENCES photos(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE album_photos (
    album_id INTEGER NOT NULL REFERENCES albums(id) ON DELETE CASCADE,
    photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE RESTRICT,
    position INTEGER NOT NULL CHECK (position >= 0),
    caption_override TEXT,
    PRIMARY KEY (album_id, photo_id),
    UNIQUE (album_id, position)
);

CREATE TABLE collections (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    description TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE collection_albums (
    collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    album_id INTEGER NOT NULL REFERENCES albums(id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    PRIMARY KEY (collection_id, album_id),
    UNIQUE (collection_id, position)
);

CREATE TABLE tags (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE entry_tags (
    entry_id INTEGER NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (entry_id, tag_id)
);

CREATE TABLE photo_tags (
    photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (photo_id, tag_id)
);

CREATE TABLE album_tags (
    album_id INTEGER NOT NULL REFERENCES albums(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (album_id, tag_id)
);

CREATE TABLE redirects (
    old_path TEXT PRIMARY KEY,
    new_path TEXT NOT NULL,
    status_code INTEGER NOT NULL DEFAULT 301
        CHECK (status_code IN (301, 302, 307, 308))
);
