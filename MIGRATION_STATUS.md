# Database migration status

Last updated: 16 November 2026  
Branch: `database-redesign`

## Agreed architecture

- Python and Flask served through WSGI.
- SQLite through Python's built-in `sqlite3` module.
- Jinja templates for shared layout and navigation.
- `uv` for Python versions, dependencies, and local commands.
- Pillow later for photograph dimensions and EXIF extraction.
- Plain SQL migrations. No ORM.
- No Django, JavaScript framework, or separate database service.
- Photograph files stay on disk. Their records and metadata go in SQLite.
- Preserve existing public URLs during migration.
- Keep the static site available until each replacement is verified.

## Completed

- [x] Created the `uv` project and lockfile.
- [x] Added the Flask application factory.
- [x] Added the production WSGI entry point in `wsgi.py`.
- [x] Added a health endpoint.
- [x] Created the initial SQLite schema.
- [x] Added numbered SQL migration support.
- [x] Added tables for entries, photographs, albums, tags, and redirects.
- [x] Imported all 23 story source files.
- [x] Recovered `A Line Between Us` from its generated HTML page.
- [x] Made the story importer safe to run more than once.
- [x] Added database-backed `/stories/` pages.
- [x] Preserved `/stories/<slug>.html` URLs.
- [x] Compared every rendered story title and paragraph with its imported content.
- [x] Added `/blog/` and dated blog entry routes.
- [x] Added draft and published blog states.
- [x] Added a small create/edit administration interface.
- [x] Generalized the editor for both blog posts and stories.
- [x] Locked entry type after creation to protect public URLs.
- [x] Made legacy story imports preserve CMS edits by default.
- [x] Added an explicit `--overwrite` option for deliberate story restoration.
- [x] Added single-user password authentication.
- [x] Added CSRF protection to state-changing forms.
- [x] Added shared navigation and breadcrumbs.
- [x] Added the initial automated test suite.
- [x] Committed the initial CMS checkpoint as `fc49d08`.
- [x] Added Pillow 13 for photograph metadata extraction.
- [x] Added a non-destructive photograph and album importer.
- [x] Imported 223 legacy image paths as 220 unique photographs.
- [x] Stored the three known duplicate pairs as shared photograph records.
- [x] Extracted EXIF and capture dates for 218 image paths.
- [x] Imported all 20 albums and all 223 ordered memberships.
- [x] Validated strict metadata JSON, database integrity, and foreign keys.
- [x] Added photograph importer tests.
- [x] Added database-backed portfolio index and album routes.
- [x] Preserved `/portfolio/index.html` and album `index.html` URLs.
- [x] Preserved all image URLs without moving or modifying image files.
- [x] Compared all 20 albums for image order and dimensions.
- [x] Matched the `abstract` EXIF display field-for-field.
- [x] Added portfolio route tests.
- [x] Added album metadata, status, cover, and ordering controls.
- [x] Added photograph alternative-text and caption editing.
- [x] Added validated JPEG, PNG, and WebP uploads.
- [x] Added automatic orientation correction and resizing.
- [x] Added optimized 2400-pixel display images and 600-pixel thumbnails.
- [x] Stored EXIF in SQLite and stripped it from public derivatives.
- [x] Kept transparent uploads as PNG and converted normal photographs to JPEG.
- [x] Removed temporary originals after successful processing.
- [x] Added upload and album administration tests.
- [x] Added photograph removal with shared-album protection.
- [x] Delete unique CMS display and thumbnail files with their database record.
- [x] Preserve shared photographs when removing one album membership.
- [x] Confirm uppercase `.JPG` uploads work.
- [x] Raised the upload limit from 32 MB to 128 MB.
- [x] Added a clear oversized-upload response.
- [x] Added comma-separated tags for writing, albums, and photographs.
- [x] Added public tag indexes and cross-content tag pages.
- [x] Hide draft writing, albums, and non-public photographs from tag pages.
- [x] Removed photograph collections after deciding that albums and tags are sufficient.
- [x] Added grouping tests.
- [x] Consolidated the Flask site into a token-based design system stylesheet.
- [x] Added an authenticated live design-system reference page.
- [x] Added an isolated complementary-palette preview to the design reference.
- [x] Added writing filters for search, type, status, and publication dates.
- [x] Added album filters for search, status, and year.
- [x] Replaced the temporary Flask homepage with the current video design.
- [x] Reused the existing MP4, overlay, fade behavior, text, and responsive CSS.
- [x] Kept the expanded shared CMS navigation on the homepage.
- [x] Added homepage and video asset tests.
- [x] Added shared administration navigation across all editor modules.
- [x] Added active module states, public-site access, and sign out.
- [x] Added responsive administration navigation tests.
- [x] Extracted the bird-video treatment into a shared hub template.
- [x] Applied it to home, blog, stories, photographs, and tags hubs.
- [x] Kept detail and administration pages on the light reading background.
- [x] Added new-album creation to the administration interface.
- [x] Added automatic slug and label defaults, tags, year, and draft controls.
- [x] Lock album slugs after creation and redirect directly to uploads.
- [x] Added draft, publication, and duplicate-slug tests. The full test suite passes.

## Current local state

- The local database is `storage/site.sqlite`.
- Runtime SQLite files are ignored by Git.
- The database contains 24 published stories.
- The local database contains one published test blog entry: `001`.
- The local database contains 220 photographs and 223 legacy file paths.
- The local database contains 20 albums and 223 ordered album memberships.
- New managed uploads are stored under ignored `uploads/photos/`.
- Uploaded originals are not retained.
- Local administrator configuration is present in ignored `instance/config.py`.
- The original static HTML remains unchanged.
- The existing static portfolio builder and generated pages remain as rollback copies.
- The Flask homepage now matches the current video-backed design.
- The CMS foundation and photograph/album stages are committed.

## Resume commands

Install or synchronize dependencies:

```sh
uv sync
```

Create or update the database and import stories:

```sh
uv run python scripts/import_stories.py
```

Create local editor credentials if this has not been done:

```sh
uv run flask --app njedger:create_app setup-admin
```

Start the local site:

```sh
uv run flask --app njedger:create_app run --debug
```

Useful local addresses:

- Site: <http://127.0.0.1:5000/>
- Stories: <http://127.0.0.1:5000/stories/>
- Blog: <http://127.0.0.1:5000/blog/>
- Editor: <http://127.0.0.1:5000/admin/>
- Health check: <http://127.0.0.1:5000/health>

Run verification:

```sh
uv run pytest
```

## Important files

- `pyproject.toml`: project and dependency configuration.
- `wsgi.py`: hosting entry point.
- `database/migrations/001_initial.sql`: initial schema.
- `src/njedger/db.py`: SQLite connections and migrations.
- `src/njedger/importers/stories.py`: legacy story importer.
- `src/njedger/stories.py`: public story routes.
- `src/njedger/blog.py`: public blog routes.
- `src/njedger/admin.py`: blog create and edit routes.
- `src/njedger/auth.py`: login, logout, credentials, and CSRF.
- `src/njedger/templates/`: shared, story, blog, and editor templates.
- `tests/`: current automated verification.

## Next session checklist

- [x] Run `setup-admin` and create local credentials.
- [x] Create and publish a test blog entry through the browser.
- [ ] Decide whether to keep or remove the published `001` test entry.
- [ ] Review the blog and editor layout at desktop and mobile widths.
- [x] Commit the Python, SQLite, story, and blog checkpoint.
- [x] Complete and validate the photograph and album importer.
- [x] Render database-backed albums at their existing legacy URLs.
- [x] Commit the verified photograph importer and portfolio routes.
- [x] Add photograph descriptions and alternative-text editing.
- [x] Add album title, description, cover, and ordering controls.
- [x] Add compressed photograph uploads without retaining originals.
- [x] Add tag pages and editing controls.
- [x] Replace the temporary Flask homepage with the current visual homepage.

## Photograph migration outline

- [x] Add Pillow as a project dependency.
- [x] Inventory all album folders and image paths.
- [x] Calculate image checksums.
- [x] Create one database record for each unique photograph.
- [x] Extract dimensions and EXIF once during import.
- [x] Preserve the three known cross-album duplicate photographs as shared records.
- [x] Import album titles and inferred years.
- [x] Preserve existing filename order as the initial album order.
- [x] Render database-backed albums without changing their public URLs.
- [x] Compare all image counts and metadata before switching portfolio routes.

## Later work

- [x] Replace the Flask development home page with the current home design.
- [x] Add photograph and album editing.
- [x] Add tag pages.
- [ ] Add web-sized photograph derivatives and thumbnails.
- [ ] Add SQLite and media backup procedures.
- [ ] Configure the production WSGI host and HTTPS session-cookie settings.
- [ ] Import the WordPress WXR archive and media library.
- [ ] Add redirects for WordPress URLs that cannot be preserved directly.
- [x] Remove the unsafe archived PHP and its tracked server error log.
- [ ] Remove generated HTML only after production verification.

## Known cautions

- Do not delete `stories/alinebetweenus.html` until its recovered database content is backed up and committed.
- Do not commit `instance/config.py`; it contains the administrator password hash and session key.
- Do not commit `storage/site.sqlite`; deployment and backup copies need a separate process.
- Do not commit `uploads/`; it contains runtime media and needs a separate backup process.
- Flask's development server is for local work only. Production must use the host's WSGI service.
