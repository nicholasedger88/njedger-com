import pytest
import re
from io import BytesIO
from PIL import Image
from werkzeug.security import generate_password_hash

from njedger import create_app, db


@pytest.fixture
def blog_app(tmp_path):
    database = tmp_path / "test.sqlite"
    connection = db.connect(database)
    try:
        db.migrate(connection)
    finally:
        connection.close()
    return create_app(
        {
            "TESTING": True,
            "DATABASE": database,
            "SECRET_KEY": "test-secret-key",
            "ADMIN_USERNAME": "editor",
            "ADMIN_PASSWORD_HASH": generate_password_hash("correct horse"),
        }
    )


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


def test_administration_requires_login_and_valid_csrf(blog_app):
    client = blog_app.test_client()
    response = client.get("/admin/")
    assert response.status_code == 302
    assert "/admin/login" in response.headers["Location"]

    login(client)
    response = client.post(
        "/admin/entries/new",
        data={"title": "Missing token", "body": "Body"},
    )
    assert response.status_code == 400


def test_draft_can_be_created_then_published(blog_app):
    client = blog_app.test_client()
    assert login(client).status_code == 302

    response = client.post(
        "/admin/entries/new",
        data={
            "csrf_token": csrf(client),
            "title": "My First Entry",
            "slug": "",
            "excerpt": "A short introduction.",
            "body": "First paragraph.\n\nSecond paragraph.",
            "body_format": "plain",
            "status": "draft",
            "published_at": "",
        },
    )
    assert response.status_code == 302
    edit_path = response.headers["Location"]

    assert b"My First Entry" not in client.get("/blog/").data
    assert client.get("/blog/2026/11/15/my-first-entry/").status_code == 404

    response = client.post(
        edit_path,
        data={
            "csrf_token": csrf(client),
            "title": "My First Entry",
            "slug": "my-first-entry",
            "excerpt": "A short introduction.",
            "body": "First paragraph.\n\nSecond paragraph.",
            "body_format": "plain",
            "status": "published",
            "published_at": "2026-11-15T09:30",
        },
    )
    assert response.status_code == 302

    index = client.get("/blog/")
    assert index.status_code == 200
    assert b"My First Entry" in index.data
    assert b"/blog/2026/11/15/my-first-entry/" in index.data

    entry = client.get("/blog/2026/11/15/my-first-entry/")
    assert entry.status_code == 200
    assert b"First paragraph." in entry.data
    assert b"Second paragraph." in entry.data
    assert b'href="/blog/" aria-current="true"' in entry.data
    assert b'<h1 id="entry-title">My First Entry</h1>' in entry.data
    assert client.get("/blog/2026/11/14/my-first-entry/").status_code == 404


def test_diary_has_its_own_editor_type_and_public_pages(blog_app):
    client = blog_app.test_client()
    login(client)

    new_diary = client.get("/admin/entries/new?writing_type=diary")
    assert new_diary.status_code == 200
    assert re.search(rb'name="title" value="\d{1,2} [A-Za-z]+ \d{4}"', new_diary.data)
    assert re.search(rb'name="published_at" value="\d{4}-\d{2}-\d{2}T\d{2}:\d{2}"', new_diary.data)
    assert b'id="entry-excerpt-field" hidden' in new_diary.data
    assert b'/static/writing-form.js' in new_diary.data

    response = client.post(
        "/admin/entries/new",
        data={
            "csrf_token": csrf(client), "writing_type": "diary",
            "title": "A rainy morning", "slug": "", "excerpt": "A short walk.",
            "tags": "weather",
            "body": "Rain on the pavement.", "body_format": "plain",
            "status": "published", "published_at": "2026-11-30T09:00",
        },
    )
    assert response.status_code == 302
    edit_path = response.headers["Location"]
    assert b"Type: Diary" in client.get(edit_path).data
    assert b'id="entry-excerpt-field" hidden' in client.get(edit_path).data
    connection = db.connect(blog_app.config["DATABASE"])
    try:
        assert connection.execute(
            "SELECT excerpt FROM entries WHERE slug = 'a-rainy-morning'"
        ).fetchone()["excerpt"] is None
    finally:
        connection.close()

    diary = client.get("/diary/")
    assert b"A rainy morning" in diary.data
    assert b"/diary/2026/11/30/a-rainy-morning/" in diary.data
    assert b"<time " not in diary.data
    assert b"A rainy morning" not in client.get("/blog/").data
    detail = client.get("/diary/2026/11/30/a-rainy-morning/")
    assert detail.status_code == 200
    assert b"Rain on the pavement." in detail.data
    assert b"<time " not in detail.data
    assert b'href="/diary/" aria-current="true"' in detail.data
    assert b'<h1 id="entry-title">A rainy morning</h1>' in detail.data
    assert client.get("/blog/2026/11/30/a-rainy-morning/").status_code == 404
    assert client.get("/diary/2026/11/29/a-rainy-morning/").status_code == 404
    assert b'href="/diary/2026/11/30/a-rainy-morning/"' in client.get("/tags/weather/").data

    administration = client.get("/admin/?writing_type=diary")
    assert b"A rainy morning" in administration.data
    assert b'href="/diary/2026/11/30/a-rainy-morning/">View</a>' in administration.data


def test_published_diary_without_date_defaults_to_now(blog_app):
    client = blog_app.test_client()
    login(client)
    response = client.post(
        "/admin/entries/new",
        data={
            "csrf_token": csrf(client), "writing_type": "diary",
            "title": "Today", "body": "A moment from today.",
            "body_format": "plain", "status": "published", "published_at": "",
        },
    )
    assert response.status_code == 302
    assert b"Today" in client.get("/diary/").data


def test_login_rejects_wrong_password(blog_app):
    client = blog_app.test_client()
    client.get("/admin/login")
    response = client.post(
        "/admin/login",
        data={
            "csrf_token": csrf(client),
            "username": "editor",
            "password": "wrong",
        },
    )
    assert response.status_code == 200
    assert b"not accepted" in response.data


def test_shared_admin_navigation_switches_modules(blog_app):
    client = blog_app.test_client()
    login(client)

    writing = client.get("/admin/")
    assert b'aria-label="Administration navigation"' in writing.data
    assert b'href="/admin/" aria-current="page">writing</a>' in writing.data
    assert b'href="/admin/albums/">albums</a>' in writing.data
    assert b'href="/admin/design/">design</a>' in writing.data
    assert b'href="/admin/database/">database</a>' in writing.data
    assert b"collections" not in writing.data
    assert b'href="/">view site</a>' in writing.data
    assert b'action="/admin/logout"' in writing.data

    albums = client.get("/admin/albums/")
    assert b'href="/admin/albums/" aria-current="page">albums</a>' in albums.data
    design = client.get("/admin/design/")
    assert b'href="/admin/design/" aria-current="page">design</a>' in design.data
    assert b"Design system" in design.data
    assert b"Colours" in design.data
    assert b"Complementary palette" in design.data
    assert b'data-palette="complementary"' not in design.data
    complementary = client.get("/admin/design/?palette=complementary")
    assert b'data-palette="complementary"' in complementary.data
    assert b'href="/admin/design/?palette=complementary" aria-current="true"' in complementary.data
    database = client.get("/admin/database/")
    assert b"Database schema" in database.data
    assert b"entry_photos" in database.data
    assert b"DBML reference" in database.data
    assert client.get("/admin/collections/").status_code == 404
    assert client.get("/collections/").status_code == 404


def test_writing_list_filters_by_search_type_status_and_date(blog_app):
    connection = db.connect(blog_app.config["DATABASE"])
    try:
        connection.executemany(
            """
            INSERT INTO entries (
                kind, writing_type, slug, title, body, body_format, status, published_at
            ) VALUES (?, ?, ?, ?, 'Body', 'plain', ?, ?)
            """,
            (
                ("blog", "creative", "older-note", "Older note", "published", "2025-04-10T09:00:00+01:00"),
                ("blog", "creative", "newer-note", "Newer note", "published", "2026-11-17T10:00:00+00:00"),
                ("story", "story", "quiet-draft", "Quiet draft", "draft", None),
            ),
        )
        connection.commit()
    finally:
        connection.close()

    client = blog_app.test_client()
    login(client)

    by_type = client.get("/admin/?writing_type=story")
    assert b"Quiet draft" in by_type.data
    assert b"Newer note" not in by_type.data

    by_status = client.get("/admin/?status=draft")
    assert b"Quiet draft" in by_status.data
    assert b"Older note" not in by_status.data

    by_date = client.get("/admin/?date_from=2026-01-01&date_to=2026-12-31")
    assert b"Newer note" in by_date.data
    assert b"Older note" not in by_date.data
    assert b"Quiet draft" not in by_date.data

    by_search = client.get("/admin/?q=older")
    assert b"Older note" in by_search.data
    assert b"Newer note" not in by_search.data
    assert b"1 result" in by_search.data
    assert b">Clear</a>" in by_search.data


def test_editor_can_create_and_publish_a_story(blog_app):
    client = blog_app.test_client()
    login(client)

    response = client.post(
        "/admin/entries/new",
        data={
            "csrf_token": csrf(client),
            "kind": "story",
            "title": "A New Story",
            "slug": "",
            "excerpt": "",
            "body": "A beginning.\n\nAn ending.",
            "body_format": "plain",
            "status": "draft",
            "published_at": "",
        },
    )
    assert response.status_code == 302
    edit_path = response.headers["Location"]
    assert client.get("/stories/a-new-story.html").status_code == 404

    response = client.post(
        edit_path,
        data={
            "csrf_token": csrf(client),
            "kind": "blog",
            "title": "A New Story",
            "slug": "a-new-story",
            "excerpt": "",
            "body": "A beginning.\n\nAn ending.",
            "body_format": "plain",
            "status": "published",
            "published_at": "",
        },
    )
    assert response.status_code == 302

    story = client.get("/stories/a-new-story.html")
    assert story.status_code == 200
    assert b"A beginning." in story.data
    assert b"An ending." in story.data

    client.post(
        edit_path,
        data={
            "csrf_token": csrf(client),
            "kind": "story",
            "title": "A New Story",
            "slug": "a-new-story",
            "excerpt": "",
            "body": "<p>A <strong>formatted</strong> story.</p>",
            "body_format": "html",
            "status": "published",
            "published_at": "",
            "tags": "",
        },
    )
    formatted = client.get("/stories/a-new-story.html")
    assert b"<strong>formatted</strong>" in formatted.data
    assert b"&lt;strong&gt;" not in formatted.data

    administration = client.get("/admin/")
    assert b"Story" in administration.data
    assert b'href="/stories/a-new-story.html">View</a>' in administration.data


def test_inline_image_upload_stays_out_of_portfolio_and_renders_with_caption(blog_app, tmp_path):
    blog_app.config["UPLOAD_FOLDER"] = tmp_path / "photos"
    client = blog_app.test_client()
    login(client)
    created = client.post(
        "/admin/entries/new",
        data={
            "csrf_token": csrf(client), "kind": "story", "title": "Illustrated story",
            "body": "Before.\n\nAfter.", "body_format": "plain", "status": "draft",
        },
    )
    edit_path = created.headers["Location"]
    entry_id = int(edit_path.split("/")[3])
    image = Image.new("RGB", (3000, 2000), "#4a7189")
    stream = BytesIO()
    image.save(stream, format="JPEG", quality=95)
    stream.seek(0)

    upload = client.post(
        f"/admin/entries/{entry_id}/images",
        data={
            "csrf_token": csrf(client),
            "photograph": (stream, "landscape.jpg"),
            "alt_text": "Blue <landscape>",
            "caption": "A small <caption> line.",
        },
    )
    assert upload.status_code == 200
    marker = upload.json["marker"]
    with db.connect(blog_app.config["DATABASE"]) as connection:
        photo = connection.execute("SELECT * FROM photos").fetchone()
        assert connection.execute("SELECT COUNT(*) FROM album_photos").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM entry_photos").fetchone()[0] == 1
    assert photo["width"] == 1600
    assert photo["height"] == 1067
    assert client.get(upload.json["thumbnail_url"]).status_code == 200
    with client.session_transaction() as session:
        session.pop("is_admin")
    assert client.get(upload.json["thumbnail_url"]).status_code == 404
    assert client.get("/stories/illustrated-story.html").status_code == 404
    assert b"landscape.jpg" not in client.get("/portfolio/").data

    login(client)
    saved = client.post(
        edit_path,
        data={
            "csrf_token": csrf(client), "kind": "story", "title": "Illustrated story",
            "slug": "illustrated-story", "body": f"Before.\n\n{marker}\n\nAfter.",
            "body_format": "plain", "status": "published", "published_at": "",
        },
    )
    assert saved.status_code == 302
    with client.session_transaction() as session:
        session.pop("is_admin")
    public = client.get("/stories/illustrated-story.html")
    assert public.status_code == 200
    assert b'<figure class="story-image">' in public.data
    assert b"A small &lt;caption&gt; line." in public.data
    assert b'alt="Blue &lt;landscape&gt;"' in public.data
    assert public.data.index(b"Before.") < public.data.index(b"<figure") < public.data.index(b"After.")
    assert client.get(upload.json["thumbnail_url"]).status_code == 200
    assert b"landscape.jpg" not in client.get("/portfolio/").data

    login(client)
    client.post(
        edit_path,
        data={
            "csrf_token": csrf(client), "kind": "story", "title": "Illustrated story",
            "slug": "illustrated-story", "body": f"Before.\n\n{marker}\n\nAfter.",
            "body_format": "plain", "status": "published", "published_at": "",
            f"caption_{photo['id']}": "A revised caption.",
        },
    )
    assert b"A revised caption." in client.get("/stories/illustrated-story.html").data
