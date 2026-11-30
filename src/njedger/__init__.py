"""Application factory for njedger.com."""

import os
import secrets

from flask import Flask, abort, render_template, send_from_directory, session

from . import admin, auth, db
from .blog import blueprint as blog_blueprint
from .diary import blueprint as diary_blueprint
from .groupings import tags_blueprint
from .portfolio import blueprint as portfolio_blueprint
from .stories import blueprint as stories_blueprint


def create_app(test_config=None):
    """Create and configure the site application."""
    app = Flask(
        __name__,
        instance_path=str(db.PROJECT_ROOT / "instance"),
        instance_relative_config=True,
    )
    app.config.from_mapping(
        ADMIN_PASSWORD_HASH=os.environ.get("NJEDGER_ADMIN_PASSWORD_HASH"),
        ADMIN_USERNAME=os.environ.get("NJEDGER_ADMIN_USERNAME"),
        DATABASE=db.DEFAULT_DATABASE,
        DISPLAY_MAX_SIZE=2400,
        JPEG_QUALITY=85,
        MAX_CONTENT_LENGTH=128 * 1024 * 1024,
        SECRET_KEY=os.environ.get("NJEDGER_SECRET_KEY") or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SITE_TIMEZONE="Europe/London",
        THUMBNAIL_MAX_SIZE=600,
        UPLOAD_FOLDER=db.PROJECT_ROOT / "uploads" / "photos",
    )
    app.config.from_pyfile("config.py", silent=True)

    if test_config is not None:
        app.config.from_mapping(test_config)

    db.init_app(app)
    auth.init_app(app)
    app.register_blueprint(admin.blueprint)
    app.register_blueprint(auth.blueprint)
    app.register_blueprint(blog_blueprint)
    app.register_blueprint(diary_blueprint)
    app.register_blueprint(portfolio_blueprint)
    app.register_blueprint(stories_blueprint)
    app.register_blueprint(tags_blueprint)

    @app.get("/media/photos/<path:filename>")
    def uploaded_photo(filename):
        stored_path = f"uploads/photos/{filename.rsplit('/', 1)[-1]}"
        allowed = db.get_db().execute(
            """
            SELECT 1 FROM photos AS p
            JOIN album_photos AS ap ON ap.photo_id = p.id
            JOIN albums AS a ON a.id = ap.album_id
            WHERE (p.file_path = ? OR p.thumbnail_path = ?)
              AND a.status = 'published'
            LIMIT 1
            """,
            (stored_path, stored_path),
        ).fetchone()
        if allowed is None:
            allowed = db.get_db().execute(
                """
                SELECT 1 FROM photos AS p
                JOIN entry_photos AS ep ON ep.photo_id = p.id
                JOIN entries AS e ON e.id = ep.entry_id
                WHERE (p.file_path = ? OR p.thumbnail_path = ?)
                  AND e.status = 'published'
                LIMIT 1
                """,
                (stored_path, stored_path),
            ).fetchone()
        if allowed is None and not session.get("is_admin"):
            abort(404)
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    @app.errorhandler(413)
    def upload_too_large(_error):
        megabyte = 1024 * 1024
        limit_mb = max(1, (app.config["MAX_CONTENT_LENGTH"] + megabyte - 1) // megabyte)
        message = (
            f"The upload exceeds the {limit_mb} MB limit. Compress the source "
            "file or increase MAX_CONTENT_LENGTH in the private configuration."
        )
        return message, 413

    @app.get("/")
    def home():
        return render_template("home.html", current_section="home")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app
