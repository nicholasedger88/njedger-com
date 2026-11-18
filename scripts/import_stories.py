"""Create the local database and import all legacy stories."""

import argparse
from pathlib import Path

from njedger import db
from njedger.importers.stories import import_stories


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
        help="Replace existing database stories with the legacy source content.",
    )
    arguments = parser.parse_args()

    connection = db.connect(arguments.database)
    try:
        db.migrate(connection)
        report = import_stories(connection, overwrite=arguments.overwrite)
    finally:
        connection.close()

    print(f"Checked {len(report)} stories in {arguments.database}")
    print(
        f"Inserted {report.inserted}; updated {report.updated}; "
        f"left unchanged {report.skipped}."
    )
    print("slug\ttitle\tparagraphs\tsource")
    for story in report:
        source = story.source_path.relative_to(db.PROJECT_ROOT).as_posix()
        print(f"{story.slug}\t{story.title}\t{len(story.paragraphs)}\t{source}")


if __name__ == "__main__":
    main()
