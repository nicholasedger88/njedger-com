from io import BytesIO

import pytest
from PIL import Image
from werkzeug.security import generate_password_hash

from njedger import create_app, db


def image_upload(size=(3000, 1500), image_format="JPEG"):
    output = BytesIO()
    image = Image.new("RGB", size, "#34658a")
    exif = Image.Exif()
    exif[271] = "TEST"
    exif[272] = "Upload Camera"
    exif[306] = "2026:11:16 12:30:00"
    image.save(output, format=image_format, exif=exif, quality=95)
    output.seek(0)
    return output


def transparent_png_upload():
    output = BytesIO()
    image = Image.new("RGBA", (1200, 800), (20, 80, 120, 0))
    image.putpixel((600, 400), (20, 80, 120, 255))
    image.save(output, format="PNG")
    output.seek(0)
    return output


@pytest.fixture
def album_app(tmp_path):
    database = tmp_path / "test.sqlite"
    connection = db.connect(database)
    try:
        db.migrate(connection)
        cursor = connection.execute(
            """
            INSERT INTO albums (slug, title, label, status, year)
            VALUES ('upload-test', 'Upload test', 'upload test', 'published', 2026)
            """
        )
        album_id = cursor.lastrowid
        connection.commit()
    finally:
        connection.close()
    app = create_app(
        {
            "TESTING": True,
            "DATABASE": database,
            "SECRET_KEY": "test-secret-key",
            "ADMIN_USERNAME": "editor",
            "ADMIN_PASSWORD_HASH": generate_password_hash("correct horse"),
            "UPLOAD_FOLDER": tmp_path / "uploads" / "photos",
        }
    )
    return app, database, album_id, tmp_path / "uploads" / "photos"


def csrf(client):
    with client.session_transaction() as session:
        return session["csrf_token"]


def login(client):
    client.get("/admin/login")
    return client.post(
        "/admin/login",
        data={
            "csrf_token": csrf(client),
            "username": "editor",
            "password": "correct horse",
        },
    )


def test_upload_compresses_photo_and_discards_original(album_app):
    app, database, album_id, upload_folder = album_app
    client = app.test_client()
    login(client)

    response = client.post(
        f"/admin/albums/{album_id}/upload",
        data={
            "csrf_token": csrf(client),
            "alt_text": "Blue test photograph",
            "caption": "Compressed during upload.",
            "photograph": (image_upload(), "ORIGINAL-CAMERA-FILE.JPG"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302

    connection = db.connect(database)
    try:
        photo = connection.execute("SELECT * FROM photos").fetchone()
        membership = connection.execute("SELECT * FROM album_photos").fetchone()
    finally:
        connection.close()

    assert photo["managed"] == 1
    assert photo["original_width"] == 3000
    assert photo["original_height"] == 1500
    assert photo["width"] == 2400
    assert photo["height"] == 1200
    assert photo["alt_text"] == "Blue test photograph"
    assert photo["caption"] == "Compressed during upload."
    assert photo["camera_make"] == "TEST"
    assert photo["camera_model"] == "Upload Camera"
    assert photo["captured_at"].startswith("2026-11-16")
    assert membership["album_id"] == album_id
    assert membership["position"] == 1

    files = sorted(path for path in upload_folder.iterdir() if not path.name.startswith("."))
    assert len(files) == 2
    assert all("original-camera-file" not in path.name for path in files)
    display = upload_folder / photo["file_path"].split("/")[-1]
    thumbnail = upload_folder / photo["thumbnail_path"].split("/")[-1]
    with Image.open(display) as image:
        assert image.format == "JPEG"
        assert image.size == (2400, 1200)
        assert not image.getexif()
    with Image.open(thumbnail) as image:
        assert image.size == (600, 300)
        assert not image.getexif()

    public = client.get("/portfolio/photos/upload-test/index.html")
    assert public.status_code == 200
    assert b"Blue test photograph" in public.data
    assert b"Compressed during upload." in public.data
    assert b"/media/photos/" in public.data
    assert client.get(f"/media/photos/{display.name}").status_code == 200

    removed = client.post(
        f"/admin/albums/{album_id}/photos/{photo['id']}/remove",
        data={"csrf_token": csrf(client)},
    )
    assert removed.status_code == 302
    connection = db.connect(database)
    try:
        assert connection.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM album_photos").fetchone()[0] == 0
    finally:
        connection.close()
    assert not display.exists()
    assert not thumbnail.exists()


def test_album_editor_updates_metadata_and_draft_visibility(album_app):
    app, database, album_id, _ = album_app
    client = app.test_client()
    login(client)
    client.post(
        f"/admin/albums/{album_id}/upload",
        data={
            "csrf_token": csrf(client),
            "photograph": (image_upload((800, 600)), "one.jpg"),
        },
        content_type="multipart/form-data",
    )
    connection = db.connect(database)
    try:
        photo_id = connection.execute("SELECT id FROM photos").fetchone()["id"]
    finally:
        connection.close()

    response = client.post(
        f"/admin/albums/{album_id}/edit",
        data={
            "csrf_token": csrf(client),
            "title": "Edited album",
            "label": "edited",
            "description": "An album description.",
            "year": "2025",
            "status": "draft",
            "cover_photo_id": str(photo_id),
            f"position_{photo_id}": "1",
            f"alt_text_{photo_id}": "Edited alternative text",
            f"caption_{photo_id}": "Edited caption",
        },
    )
    assert response.status_code == 302
    assert client.get("/portfolio/photos/upload-test/index.html").status_code == 404

    connection = db.connect(database)
    try:
        album = connection.execute("SELECT * FROM albums").fetchone()
        photo = connection.execute("SELECT * FROM photos").fetchone()
    finally:
        connection.close()
    assert album["title"] == "Edited album"
    assert album["description"] == "An album description."
    assert album["year"] == 2025
    assert album["cover_photo_id"] == photo_id
    assert photo["alt_text"] == "Edited alternative text"
    assert photo["caption"] == "Edited caption"


def test_transparent_png_remains_a_stripped_compressed_png(album_app):
    app, database, album_id, upload_folder = album_app
    client = app.test_client()
    login(client)
    response = client.post(
        f"/admin/albums/{album_id}/upload",
        data={
            "csrf_token": csrf(client),
            "photograph": (transparent_png_upload(), "transparent.png"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    connection = db.connect(database)
    try:
        photo = connection.execute("SELECT * FROM photos").fetchone()
    finally:
        connection.close()
    display = upload_folder / photo["file_path"].split("/")[-1]
    assert display.suffix == ".png"
    with Image.open(display) as image:
        assert image.format == "PNG"
        assert image.mode == "RGBA"
        assert image.size == (1200, 800)
        assert not image.getexif()


def test_invalid_upload_is_rejected_without_files_or_records(album_app):
    app, database, album_id, upload_folder = album_app
    client = app.test_client()
    login(client)
    response = client.post(
        f"/admin/albums/{album_id}/upload",
        data={
            "csrf_token": csrf(client),
            "photograph": (BytesIO(b"not an image"), "not-image.jpg"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Could not read photograph" in response.data
    connection = db.connect(database)
    try:
        assert connection.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 0
    finally:
        connection.close()
    assert not list(upload_folder.glob("*"))


def test_removing_shared_photo_keeps_record_and_files(album_app):
    app, database, album_id, upload_folder = album_app
    client = app.test_client()
    login(client)
    client.post(
        f"/admin/albums/{album_id}/upload",
        data={
            "csrf_token": csrf(client),
            "photograph": (image_upload((900, 600)), "shared.JPG"),
        },
        content_type="multipart/form-data",
    )
    connection = db.connect(database)
    try:
        photo = connection.execute("SELECT * FROM photos").fetchone()
        cursor = connection.execute(
            """
            INSERT INTO albums (slug, title, status)
            VALUES ('second', 'Second', 'published')
            """
        )
        second_album = cursor.lastrowid
        connection.execute(
            "INSERT INTO album_photos (album_id, photo_id, position) VALUES (?, ?, 1)",
            (second_album, photo["id"]),
        )
        connection.commit()
    finally:
        connection.close()

    response = client.post(
        f"/admin/albums/{album_id}/photos/{photo['id']}/remove",
        data={"csrf_token": csrf(client)},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"remains in another album" in response.data
    connection = db.connect(database)
    try:
        assert connection.execute("SELECT COUNT(*) FROM photos").fetchone()[0] == 1
        membership = connection.execute(
            "SELECT album_id FROM album_photos"
        ).fetchone()["album_id"]
    finally:
        connection.close()
    assert membership == second_album
    assert len(list(upload_folder.glob("*"))) == 2


def test_oversized_upload_has_clear_error(album_app):
    app, _, album_id, _ = album_app
    client = app.test_client()
    login(client)
    app.config["MAX_CONTENT_LENGTH"] = 64
    response = client.post(
        f"/admin/albums/{album_id}/upload",
        data={
            "csrf_token": csrf(client),
            "photograph": (image_upload((100, 100)), "large.JPG"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 413
    assert b"exceeds the 1 MB limit" in response.data


def test_new_album_can_be_created_then_published(album_app):
    app, database, _, _ = album_app
    client = app.test_client()
    login(client)

    listing = client.get("/admin/albums/")
    assert b'href="/admin/albums/new">New album</a>' in listing.data

    response = client.post(
        "/admin/albums/new",
        data={
            "csrf_token": csrf(client),
            "title": "November Walks",
            "slug": "",
            "label": "november walks",
            "description": "Photographs from November.",
            "year": "2026",
            "tags": "Walking, November",
            "status": "draft",
        },
    )
    assert response.status_code == 302
    edit_path = response.headers["Location"]
    assert edit_path.startswith("/admin/albums/")
    assert edit_path.endswith("/edit")
    assert client.get("/portfolio/photos/november-walks/index.html").status_code == 404

    connection = db.connect(database)
    try:
        album = connection.execute(
            "SELECT * FROM albums WHERE slug = 'november-walks'"
        ).fetchone()
        tags = [
            row["name"]
            for row in connection.execute(
                """
                SELECT t.name FROM tags t JOIN album_tags at ON at.tag_id = t.id
                WHERE at.album_id = ? ORDER BY t.name
                """,
                (album["id"],),
            )
        ]
    finally:
        connection.close()
    assert album["title"] == "November Walks"
    assert album["label"] == "november walks"
    assert album["year"] == 2026
    assert tags == ["November", "Walking"]

    response = client.post(
        edit_path,
        data={
            "csrf_token": csrf(client),
            "title": "November Walks",
            "label": "november walks",
            "description": "Photographs from November.",
            "year": "2026",
            "tags": "Walking, November",
            "status": "published",
            "cover_photo_id": "",
        },
    )
    assert response.status_code == 302
    public = client.get("/portfolio/photos/november-walks/index.html")
    assert public.status_code == 200
    assert b"Photographs from November." in public.data


def test_album_list_filters_by_search_status_and_year(album_app):
    app, database, _, _ = album_app
    connection = db.connect(database)
    try:
        connection.execute(
            """
            INSERT INTO albums (slug, title, label, status, year)
            VALUES ('winter-draft', 'Winter draft', 'winter draft', 'draft', 2025)
            """
        )
        connection.commit()
    finally:
        connection.close()

    client = app.test_client()
    login(client)

    by_status = client.get("/admin/albums/?status=draft")
    assert b"Winter draft" in by_status.data
    assert b"Upload test" not in by_status.data

    by_year = client.get("/admin/albums/?year=2026")
    assert b"Upload test" in by_year.data
    assert b"Winter draft" not in by_year.data

    by_search = client.get("/admin/albums/?q=winter")
    assert b"Winter draft" in by_search.data
    assert b"Upload test" not in by_search.data
    assert b"1 result" in by_search.data
    assert b">Clear</a>" in by_search.data


def test_new_album_rejects_duplicate_slug(album_app):
    app, database, _, _ = album_app
    client = app.test_client()
    login(client)
    response = client.post(
        "/admin/albums/new",
        data={
            "csrf_token": csrf(client),
            "title": "Upload test",
            "slug": "upload-test",
            "label": "",
            "description": "",
            "year": "",
            "tags": "",
            "status": "draft",
        },
    )
    assert response.status_code == 200
    assert b"already in use" in response.data
    connection = db.connect(database)
    try:
        count = connection.execute("SELECT COUNT(*) FROM albums").fetchone()[0]
    finally:
        connection.close()
    assert count == 1
