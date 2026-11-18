"""Create or update the local photograph and album records."""

import argparse
from pathlib import Path

from njedger import db
from njedger.importers.portfolio import import_portfolio


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=db.DEFAULT_DATABASE,
        help=f"SQLite database path (default: {db.DEFAULT_DATABASE})",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Refresh existing imported photograph metadata and album membership.",
    )
    arguments = parser.parse_args()

    connection = db.connect(arguments.database)
    try:
        db.migrate(connection)
        report = import_portfolio(connection, overwrite=arguments.overwrite)
    finally:
        connection.close()

    print(f"Photograph files: {report.file_count}")
    print(f"Unique photographs: {report.unique_photo_count}")
    print(f"Duplicate files: {report.duplicate_file_count}")
    print(f"Files with EXIF: {report.exif_count}")
    print(f"Files with capture dates: {report.dated_photo_count}")
    print(f"Albums: {report.album_count}")
    print(f"Album memberships: {report.membership_count}")
    print(
        "Photographs — "
        f"inserted {report.inserted_photos}; updated {report.updated_photos}; "
        f"left unchanged {report.skipped_photos}."
    )
    print(
        "Albums — "
        f"inserted {report.inserted_albums}; updated {report.updated_albums}; "
        f"left unchanged {report.skipped_albums}."
    )


if __name__ == "__main__":
    main()
