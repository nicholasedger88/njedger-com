"""SQLite connections and schema migrations."""

import sqlite3
from pathlib import Path

import click
from flask import current_app, g

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE = PROJECT_ROOT / "storage" / "site.sqlite"
MIGRATIONS = Path(__file__).with_name("migrations")


def connect(database):
    """Open a configured SQLite connection."""
    path = Path(database)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def get_db():
    """Return one SQLite connection for the current request."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_error=None):
    """Close the request SQLite connection, if one was opened."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def migrate(connection, migrations=MIGRATIONS):
    """Apply each numbered SQL migration once."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    applied = {
        row["version"]
        for row in connection.execute("SELECT version FROM schema_migrations")
    }

    migration_files = sorted(Path(migrations).glob("*.sql"))
    if not migration_files:
        raise RuntimeError(f"No SQL migrations found in {migrations}")
    for migration in migration_files:
        if migration.name in applied:
            continue
        try:
            connection.executescript(
                "BEGIN IMMEDIATE;\n"
                + migration.read_text(encoding="utf-8")
                + "\nINSERT INTO schema_migrations (version) VALUES ("
                + repr(migration.name)
                + ");\nCOMMIT;"
            )
        except sqlite3.Error:
            connection.rollback()
            raise


@click.command("init-db")
def init_db_command():
    """Create or update the local database schema."""
    migrate(get_db())
    click.echo(f"Database ready: {current_app.config['DATABASE']}")


def init_app(app):
    """Register database lifecycle and command handlers."""
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
