# njedger.com

A Flask personal website and single-user CMS backed by SQLite. It publishes diary entries, daily creative pieces, stories, photography albums, and tags; the authenticated administration area manages writing, albums, and optimized image uploads.

## Local development

Install `uv`, then run:

```sh
uv sync
uv run flask --app njedger:create_app init-db
uv run flask --app njedger:create_app run --debug
```

Open <http://127.0.0.1:5000>. Run the test suite with `uv run pytest`.

## Administration

Create the local administrator configuration once:

```sh
uv run flask --app njedger:create_app setup-admin
```

The command writes a password hash and session key to ignored `instance/config.py`. Sign in at <http://127.0.0.1:5000/admin/>.

Image uploads accept JPEG, PNG, and WebP up to 128 MB. They are resized, stripped of EXIF, optimized as progressive JPEG or transparent PNG, and supplied with a thumbnail. The original upload is not retained.

The writing editor offers Diary, Creative, and Story. Existing blog entries appear under Creative and keep their `/blog/` URLs. Diary entries use `/diary/`; stories keep their `/stories/` URLs. The editor locks the writing type after creation to preserve public links.

New diary entries start with today's date as their title and the current London date and time as their publication date. Diary entries have no excerpt field.

To add images to a diary entry, creative piece, or story, save it as a draft, then use **Images for this piece** on its edit page. Uploading inserts an `[[image:ID]]` marker at the cursor; save the entry to show it there. You can also insert an earlier upload from the list. Captions are optional and appear beneath the image. Writing images are kept out of photography albums unless you add them to an album separately.

## Design system

Public styles live in `src/njedger/static/design-system.css`. The authenticated design reference is at <http://127.0.0.1:5000/admin/design/>; see `DESIGN_SYSTEM.md` for maintenance guidance.

## Deployment

`wsgi.py` exposes the application for standard WSGI hosts. `passenger_wsgi.py` is provided for cPanel Passenger. `requirements.txt` is retained for hosts that install dependencies with pip.
