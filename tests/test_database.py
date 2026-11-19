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
