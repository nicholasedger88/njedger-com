import json
import shutil

import pytest
from PIL import Image

from njedger import db
from njedger.importers.portfolio import import_portfolio, json_value


def write_image(path, color, captured_at):
    path.parent.mkdir(parents=True, exist_ok=True)
    exif = Image.Exif()
    exif[271] = "TEST"
    exif[272] = "Test Camera"
    exif[306] = captured_at
    Image.new("RGB", (40, 30), color).save(path, exif=exif)


def test_non_finite_exif_values_become_valid_json_strings():
    assert json_value(float("nan")) == "nan"
    assert json_value(float("inf")) == "inf"


@pytest.fixture
def portfolio_project(tmp_path):
    portfolio = tmp_path / "portfolio"
    first = portfolio / "photos" / "first" / "images" / "a.jpg"
    second = portfolio / "photos" / "first" / "images" / "b.jpg"
    duplicate = portfolio / "photos" / "second" / "images" / "copy-a.jpg"
    write_image(first, "red", "2022:04:03 10:00:00")
    write_image(second, "blue", "2023:05:06 11:30:00")
    duplicate.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(first, duplicate)
    (portfolio / "albums.json").write_text(
        json.dumps(
            [
                {"slug": "first", "title": "First album", "label": "first"},
                {"slug": "second", "title": "Second album", "label": "second"},
            ]
        ),
        encoding="utf-8",
    )
    return tmp_path


def test_imports_unique_photos_metadata_and_album_membership(
    tmp_path, portfolio_project
):
    connection = db.connect(tmp_path / "test.sqlite")
    try:
        db.migrate(connection)
        report = import_portfolio(connection, portfolio_project)
        counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("photos", "photo_files", "albums", "album_photos")
        }
        albums = {
            row["slug"]: row
            for row in connection.execute("SELECT slug, title, year FROM albums")
        }
        first_photo = connection.execute(
            "SELECT * FROM photos ORDER BY file_path LIMIT 1"
        ).fetchone()
    finally:
        connection.close()

    assert report.file_count == 3
    assert report.unique_photo_count == 2
    assert report.duplicate_file_count == 1
    assert report.album_count == 2
    assert report.membership_count == 3
    assert report.exif_count == 3
    assert report.dated_photo_count == 3
    assert counts == {
        "photos": 2,
        "photo_files": 3,
        "albums": 2,
        "album_photos": 3,
    }
    assert albums["first"]["year"] == 2023
    assert albums["second"]["year"] == 2022
    assert first_photo["width"] == 40
    assert first_photo["height"] == 30
    assert first_photo["camera_make"] == "TEST"
    assert first_photo["camera_model"] == "Test Camera"
    assert first_photo["captured_at"].startswith("2022-04-03")


def test_portfolio_import_preserves_database_edits_by_default(
    tmp_path, portfolio_project
):
    connection = db.connect(tmp_path / "test.sqlite")
    try:
        db.migrate(connection)
        import_portfolio(connection, portfolio_project)
        connection.execute(
            "UPDATE albums SET title = 'Edited album' WHERE slug = 'first'"
        )
        connection.commit()

        report = import_portfolio(connection, portfolio_project)
        preserved = connection.execute(
            "SELECT title FROM albums WHERE slug = 'first'"
        ).fetchone()["title"]

        overwrite_report = import_portfolio(
            connection, portfolio_project, overwrite=True
        )
        restored = connection.execute(
            "SELECT title FROM albums WHERE slug = 'first'"
        ).fetchone()["title"]
    finally:
        connection.close()

    assert report.inserted_photos == 0
    assert report.skipped_photos == 2
    assert report.inserted_albums == 0
    assert report.skipped_albums == 2
    assert preserved == "Edited album"
    assert overwrite_report.updated_photos == 2
    assert overwrite_report.updated_albums == 2
    assert restored == "First album"
