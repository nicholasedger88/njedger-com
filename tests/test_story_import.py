from njedger import db
from njedger.importers.stories import import_stories


def test_imports_source_and_generated_only_stories(tmp_path):
    connection = db.connect(tmp_path / "test.sqlite")
    try:
        db.migrate(connection)
        stories = import_stories(connection)
        imported = {
            row["slug"]: row
            for row in connection.execute(
                "SELECT slug, title, body, source_path FROM entries"
            )
        }
    finally:
        connection.close()

    assert len(stories) == 24
    assert len(imported) == 24
    assert imported["thefog"]["title"] == "The Fog"
    assert imported["thefog"]["source_path"] == "stories/stories/thefog"
    assert imported["alinebetweenus"]["title"] == "A Line Between Us"
    assert imported["alinebetweenus"]["source_path"] == "stories/alinebetweenus.html"


def test_story_import_is_repeatable(tmp_path):
    connection = db.connect(tmp_path / "test.sqlite")
    try:
        db.migrate(connection)
        import_stories(connection)
        import_stories(connection)
        count = connection.execute(
            "SELECT COUNT(*) FROM entries WHERE kind = 'story'"
        ).fetchone()[0]
    finally:
        connection.close()

    assert count == 24


def test_story_import_preserves_edits_unless_overwrite_is_requested(tmp_path):
    connection = db.connect(tmp_path / "test.sqlite")
    try:
        db.migrate(connection)
        import_stories(connection)
        connection.execute(
            "UPDATE entries SET title = 'Edited title' WHERE slug = 'thefog'"
        )
        connection.commit()

        report = import_stories(connection)
        preserved = connection.execute(
            "SELECT title FROM entries WHERE slug = 'thefog'"
        ).fetchone()["title"]

        overwrite_report = import_stories(connection, overwrite=True)
        restored = connection.execute(
            "SELECT title FROM entries WHERE slug = 'thefog'"
        ).fetchone()["title"]
    finally:
        connection.close()

    assert report.inserted == 0
    assert report.updated == 0
    assert report.skipped == 24
    assert preserved == "Edited title"
    assert overwrite_report.updated == 24
    assert restored == "The Fog"
