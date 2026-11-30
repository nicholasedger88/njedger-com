import sqlite3

import pytest

from njedger import db


def test_initial_migration_creates_content_tables(tmp_path):
    connection = db.connect(tmp_path / "test.sqlite")
    try:
        db.migrate(connection)
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    finally:
        connection.close()

    assert {
        "entries",
        "photos",
        "albums",
        "tags",
        "redirects",
        "schema_migrations",
    } <= tables


def test_writing_migration_classifies_existing_entries(tmp_path):
    previous = tmp_path / "previous-migrations"
    previous.mkdir()
    for migration in sorted(db.MIGRATIONS.glob("*.sql")):
        if migration.name.startswith(("006_", "007_")):
            continue
        (previous / migration.name).write_bytes(migration.read_bytes())

    connection = db.connect(tmp_path / "existing.sqlite")
    try:
        db.migrate(connection, previous)
        connection.executemany(
            """INSERT INTO entries (kind, slug, title, body, body_format, status)
               VALUES (?, ?, ?, 'Body', 'plain', 'published')""",
            (("blog", "piece", "Piece"), ("story", "tale", "Tale")),
        )
        connection.commit()
        db.migrate(connection)
        assert [tuple(row) for row in connection.execute(
            "SELECT kind, writing_type FROM entries ORDER BY id"
        )] == [("blog", "creative"), ("story", "story")]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        connection.close()


def test_writing_type_must_match_legacy_kind(tmp_path):
    connection = db.connect(tmp_path / "test.sqlite")
    try:
        db.migrate(connection)
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """INSERT INTO entries (kind, slug, title, body, body_format, status)
                   VALUES ('story', 'bad-story', 'Bad story', 'Body', 'plain', 'draft')"""
            )
        connection.execute(
            """INSERT INTO entries (kind, writing_type, slug, title, body, body_format, status)
               VALUES ('blog', 'diary', 'diary', 'Diary', 'Body', 'plain', 'draft')"""
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE entries SET writing_type = 'story' WHERE slug = 'diary'")
    finally:
        connection.close()
