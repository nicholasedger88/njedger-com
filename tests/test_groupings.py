import pytest
from werkzeug.security import generate_password_hash

from njedger import create_app, db


@pytest.fixture
def grouping_app(tmp_path):
    database = tmp_path / "test.sqlite"
    connection = db.connect(database)
    try:
        db.migrate(connection)
        first = connection.execute(
            """
            INSERT INTO albums (slug, title, label, status, year)
            VALUES ('first-album', 'First album', 'first album', 'published', 2026)
            """
        ).lastrowid
        photo = connection.execute(
            """
            INSERT INTO photos (
                file_path, original_filename, checksum, width, height, metadata_json
            ) VALUES ('uploads/photos/tagged.jpg', 'tagged.jpg', ?, 100, 80, '{}')
            """,
            ("a" * 64,),
        ).lastrowid
        connection.execute(
            """
            INSERT INTO photo_files (file_path, photo_id, original_filename, is_primary)
            VALUES ('uploads/photos/tagged.jpg', ?, 'tagged.jpg', 1)
            """,
            (photo,),
        )
        connection.execute(
            "INSERT INTO album_photos (album_id, photo_id, position) VALUES (?, ?, 1)",
            (first, photo),
        )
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
    return app, first, photo


def csrf(client):
    with client.session_transaction() as session:
        return session["csrf_token"]


def login(client):
    client.get("/admin/login")
    client.post(
        "/admin/login",
        data={
            "csrf_token": csrf(client),
            "username": "editor",
            "password": "correct horse",
        },
    )


def test_tag_page_combines_writing_albums_and_photographs(grouping_app):
    app, first_album, photo_id = grouping_app
    client = app.test_client()
    login(client)
    client.post(
        "/admin/entries/new",
        data={
            "csrf_token": csrf(client),
            "kind": "blog",
            "title": "Tagged writing",
            "slug": "tagged-writing",
            "excerpt": "",
            "body": "Tagged body.",
            "body_format": "plain",
            "status": "published",
            "published_at": "2026-11-16T10:00",
            "tags": "Liverpool, Daily Life",
        },
    )
    response = client.post(
        f"/admin/albums/{first_album}/edit",
        data={
            "csrf_token": csrf(client),
            "title": "First album",
            "label": "first album",
            "description": "",
            "tags": "Liverpool, Photography",
            "year": "2026",
            "status": "published",
            "cover_photo_id": str(photo_id),
            f"position_{photo_id}": "1",
            f"alt_text_{photo_id}": "Tagged photograph",
            f"caption_{photo_id}": "",
            f"tags_{photo_id}": "Liverpool, Blue",
        },
    )
    assert response.status_code == 302

    page = client.get("/tags/liverpool/")
    assert page.status_code == 200
    assert b"Tagged writing" in page.data
    assert b"first album" in page.data
    assert b"Tagged photograph" in page.data
    assert b"/blog/2026/11/16/tagged-writing/" in page.data
    assert b"/portfolio/photos/first-album/index.html" in page.data
    assert client.get("/tags/not-a-tag/").status_code == 404

    index = client.get("/tags/")
    assert index.status_code == 200
    assert b'class="video-background-page"' in index.data
    assert b"/assets/video/birds-background.mp4" in index.data
    assert b"Liverpool" in index.data
    assert b"Daily Life" in index.data

    client.post(
        "/admin/entries/new",
        data={
            "csrf_token": csrf(client),
            "kind": "blog",
            "title": "Private draft",
            "slug": "private-draft",
            "excerpt": "",
            "body": "Not public.",
            "body_format": "plain",
            "status": "draft",
            "published_at": "",
            "tags": "Private Topic",
        },
    )
    assert b"Private Topic" not in client.get("/tags/").data
    assert client.get("/tags/private-topic/").status_code == 404
