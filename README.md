# njedger.com

The new site application uses Flask and SQLite. The existing static site remains
in place while the database migration is developed and checked.

## Local development

Install `uv`, then run:

```sh
uv sync
uv run flask --app njedger:create_app run --debug
```

Open <http://127.0.0.1:5000>.

The Flask homepage reuses the existing video, overlay, responsive stylesheet,
and interests text. The original static `index.html` remains as rollback
material during development.

The same video treatment is used on the public hub pages for blog, stories,
photographs, and tags. Individual content pages retain the light reading
background.

The database-backed story pages are available at:

```text
http://127.0.0.1:5000/stories/
http://127.0.0.1:5000/stories/thefog.html
```

Run the tests with:

```sh
uv run pytest
```

## Design system

The Flask site uses one token-based stylesheet for its public design. Edit the
foundation tokens in `src/njedger/static/design-system.css` to change colours,
type, spacing, page widths, borders, and motion in one place.

Authenticated editors can inspect the live foundations and components at:

```text
http://127.0.0.1:5000/admin/design/
```

Use the palette controls on that page to compare the current design with the
proposed complementary blue-and-orange palette. Previewing it does not alter
the public site.

See `DESIGN_SYSTEM.md` for the structure and maintenance rules.

## Local database

Create or update the SQLite schema and import the existing stories:

```sh
uv run python scripts/import_stories.py
```

The local database is written to `storage/site.sqlite`. Runtime database files
are ignored by Git. The importer can be run again without creating duplicate
stories or replacing stories edited in the CMS. Use `--overwrite` only when you
intentionally want to restore every story from its legacy source file.

## Content administration

Create the local administrator configuration once:

```sh
uv run flask --app njedger:create_app setup-admin
```

Restart the development server, then open:

```text
http://127.0.0.1:5000/admin/
```

The command stores a password hash and a random session key in the ignored
`instance/config.py` file. It does not store the password itself.

The editor creates both daily blog posts and stories. The selected entry type is
locked after creation because changing it would also change its public URL.
The writing list can be filtered by title or slug, entry type, publication
status, and publication date range.

The album editor is available from the administration page. It manages album
metadata, publication state, cover selection, photograph order, alternative
text, captions, and new uploads.

Create an album with `New album` at `/admin/albums/`. New albums may start as
drafts. After creation, the URL slug is locked and the editor opens immediately
for photograph uploads, cover selection, and ordering.
The album list can be filtered by title or slug, publication status, and year.

Every authenticated administration page uses the same module navigation for
writing, albums, the public site, and sign out.

## Photograph and album import

Import the existing portfolio without moving any image files:

```sh
uv run python scripts/import_portfolio.py
```

The importer calculates SHA-256 checksums, creates one record for each unique
photograph, stores every legacy file path, extracts dimensions and EXIF, and
preserves filename order within each album. Existing database records are left
unchanged by default. Use `--overwrite` only for an intentional metadata and
album refresh.

Database-backed portfolio pages are available at the existing paths:

```text
http://127.0.0.1:5000/portfolio/index.html
http://127.0.0.1:5000/portfolio/photos/abstract/index.html
```

During local development, Flask serves the existing image files in place. The
importer does not move, rename, or modify them.

New uploads are processed immediately. Normal photographs become optimized,
progressive JPEG files at a maximum of 2400 pixels on the longest edge. A
600-pixel thumbnail is also created. Transparent images remain PNG. EXIF is
stored in SQLite and removed from both public files. The original upload is not
retained. Uploads may be up to 128 MB. File extensions are case-insensitive;
`.jpg` and `.JPG` are handled the same way.

Removing a photograph from an album deletes its CMS-managed display and
thumbnail files when no other album uses it. A photograph shared by another
album is removed only from the current album. Legacy source files remain on disk
as rollback material even when their database record is removed.

## Tags

Writing, albums, and individual photographs accept comma-separated tags in the
administration interface. Public tag pages combine related published content:

```text
http://127.0.0.1:5000/tags/
http://127.0.0.1:5000/tags/liverpool/
```

## WSGI

The hosting entry point is `wsgi.py`. It exposes the Flask application as
`application`.
