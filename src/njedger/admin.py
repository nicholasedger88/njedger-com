"""Administration pages for writing and photographs."""

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.utils import secure_filename

from .auth import admin_required, validate_csrf
from .blog import dated_entry_url
from .db import get_db
from .image_processing import process_upload, remove_created_files
from .entry_images import entry_photos
from .taxonomy import slugify, sync_tags, tags_for

blueprint = Blueprint("admin", __name__, url_prefix="/admin")


def query_text(name):
    return request.args.get(name, "").strip()[:100]


def query_choice(name, choices):
    value = request.args.get(name, "")
    return value if value in choices else ""


def query_date(name):
    value = request.args.get(name, "")
    try:
        date.fromisoformat(value)
    except ValueError:
        return ""
    return value


def like_pattern(value):
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def parse_publication(value, status, writing_type):
    if not value and status != "published":
        return None
    timezone = ZoneInfo(current_app.config["SITE_TIMEZONE"])
    if not value:
        if writing_type in {"diary", "creative"}:
            return datetime.now(timezone).replace(microsecond=0).isoformat()
        return None
    return datetime.fromisoformat(value).replace(tzinfo=timezone).isoformat()


def form_values(entry=None):
    requested_type = (
        request.form.get("writing_type")
        if request.method == "POST"
        else request.args.get("writing_type")
    )
    values = {
        "writing_type": requested_type or (
            "story" if request.form.get("kind") == "story" else "creative"
        ),
        "title": request.form.get("title", ""),
        "slug": request.form.get("slug", ""),
        "excerpt": request.form.get("excerpt", ""),
        "body": request.form.get("body", ""),
        "body_format": request.form.get("body_format", "plain"),
        "status": request.form.get("status", "draft"),
        "published_at": request.form.get("published_at", ""),
        "tags": request.form.get("tags", ""),
    }
    if request.method == "GET" and entry is not None:
        values = dict(entry)
        if values.get("published_at"):
            values["published_at"] = values["published_at"][:16]
    elif request.method == "GET" and values["writing_type"] == "diary":
        now = datetime.now(ZoneInfo(current_app.config["SITE_TIMEZONE"]))
        values["title"] = f"{now.day} {now.strftime('%B %Y')}"
        values["published_at"] = now.strftime("%Y-%m-%dT%H:%M")
    return values


def validate_entry(values, entry_id=None):
    errors = []
    values["title"] = values["title"].strip()
    values["slug"] = slugify(values["slug"] or values["title"])
    values["excerpt"] = (
        None if values["writing_type"] == "diary" else values["excerpt"].strip() or None
    )
    if not values["title"]:
        errors.append("A title is required.")
    if not values["slug"]:
        errors.append("A URL slug is required.")
    if not values["body"].strip():
        errors.append("The entry body is required.")
    if values["writing_type"] not in {"diary", "creative", "story"}:
        errors.append("The entry type is invalid.")
    if values["body_format"] not in {"plain", "html"}:
        errors.append("The body format is invalid.")
    if values["status"] not in {"draft", "published"}:
        errors.append("The publication status is invalid.")
    try:
        values["published_at"] = parse_publication(
            values["published_at"], values["status"], values["writing_type"]
        )
    except ValueError:
        errors.append("The publication date is invalid.")
    existing = get_db().execute(
        "SELECT id FROM entries WHERE kind = ? AND slug = ? AND id != ?",
        ("story" if values["writing_type"] == "story" else "blog", values["slug"], entry_id or 0),
    ).fetchone()
    if existing:
        errors.append("That URL slug is already in use.")
    return errors


@blueprint.get("/")
@admin_required
def index():
    filters = {
        "q": query_text("q"),
        "writing_type": query_choice("writing_type", {"diary", "creative", "story"}),
        "status": query_choice("status", {"draft", "published"}),
        "date_from": query_date("date_from"),
        "date_to": query_date("date_to"),
    }
    conditions = []
    parameters = []
    if filters["q"]:
        conditions.append("(title LIKE ? ESCAPE '\\' OR slug LIKE ? ESCAPE '\\')")
        pattern = like_pattern(filters["q"])
        parameters.extend((pattern, pattern))
    if filters["writing_type"]:
        conditions.append("writing_type = ?")
        parameters.append(filters["writing_type"])
    if filters["status"]:
        conditions.append("status = ?")
        parameters.append(filters["status"])
    if filters["date_from"]:
        conditions.append("substr(published_at, 1, 10) >= ?")
        parameters.append(filters["date_from"])
    if filters["date_to"]:
        conditions.append("substr(published_at, 1, 10) <= ?")
        parameters.append(filters["date_to"])

    entries = get_db().execute(
        f"""
        SELECT id, writing_type, title, slug, status, published_at, updated_at
        FROM entries
        {"WHERE " + " AND ".join(conditions) if conditions else ""}
        ORDER BY updated_at DESC, id DESC
        """,
        parameters,
    ).fetchall()
    return render_template(
        "admin/index.html",
        entries=entries,
        filters=filters,
        filters_active=any(filters.values()),
        current_section=None,
    )


@blueprint.get("/design/")
@admin_required
def design_system():
    palette = query_choice("palette", {"complementary"})
    return render_template(
        "admin/design.html", palette=palette, current_section=None
    )


@blueprint.get("/database/")
@admin_required
def database_schema():
    """Show the application data model without exposing database contents."""
    return render_template("admin/database.html", current_section=None)


@blueprint.route("/entries/new", methods=("GET", "POST"))
@admin_required
def create_entry():
    values = form_values()
    if request.method == "POST":
        validate_csrf()
        errors = validate_entry(values)
        if not errors:
            connection = get_db()
            cursor = connection.execute(
                """
                INSERT INTO entries (
                    kind, writing_type, slug, title, excerpt, body, body_format, status, published_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "story" if values["writing_type"] == "story" else "blog",
                    values["writing_type"], values["slug"], values["title"], values["excerpt"],
                    values["body"], values["body_format"], values["status"],
                    values["published_at"],
                ),
            )
            sync_tags(connection, "entry", cursor.lastrowid, values["tags"])
            connection.commit()
            flash("Entry created.", "success")
            return redirect(url_for("admin.edit_entry", entry_id=cursor.lastrowid))
        for error in errors:
            flash(error, "error")
    return render_template(
        "admin/entry_form.html", entry=None, values=values, photos=[], current_section=None
    )


@blueprint.route("/entries/<int:entry_id>/edit", methods=("GET", "POST"))
@admin_required
def edit_entry(entry_id):
    entry = get_db().execute(
        "SELECT * FROM entries WHERE id = ?", (entry_id,)
    ).fetchone()
    if entry is None:
        return ("Entry not found", 404)
    values = form_values(entry)
    if request.method == "GET":
        values["tags"] = tags_for(get_db(), "entry", entry_id)
    if request.method == "POST":
        validate_csrf()
        values["writing_type"] = entry["writing_type"]
        errors = validate_entry(values, entry_id)
        if not errors:
            connection = get_db()
            connection.execute(
                """
                UPDATE entries SET
                    slug = ?, title = ?, excerpt = ?, body = ?, body_format = ?,
                    status = ?, published_at = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND kind = ?
                """,
                (
                    values["slug"], values["title"], values["excerpt"],
                    values["body"], values["body_format"], values["status"],
                    values["published_at"], entry_id, entry["kind"],
                ),
            )
            sync_tags(connection, "entry", entry_id, values["tags"])
            for photo in entry_photos(entry_id):
                field = f"caption_{photo['id']}"
                if field in request.form:
                    connection.execute(
                        "UPDATE entry_photos SET caption_override = ? WHERE entry_id = ? AND photo_id = ?",
                        (request.form[field].strip()[:500], entry_id, photo["id"]),
                    )
            connection.commit()
            flash("Entry saved.", "success")
            return redirect(url_for("admin.edit_entry", entry_id=entry_id))
        for error in errors:
            flash(error, "error")
    return render_template(
        "admin/entry_form.html", entry=entry, values=values,
        photos=entry_photos(entry_id), current_section=None
    )


@blueprint.post("/entries/<int:entry_id>/images")
@admin_required
def upload_entry_image(entry_id):
    validate_csrf()
    entry = get_db().execute(
        "SELECT id FROM entries WHERE id = ?", (entry_id,)
    ).fetchone()
    if entry is None:
        return ("Entry not found", 404)
    uploaded = request.files.get("photograph")
    if uploaded is None or not uploaded.filename:
        return jsonify(error="Choose a photograph to upload."), 400

    processed = None
    try:
        processed = process_upload(
            uploaded,
            current_app.config["UPLOAD_FOLDER"],
            min(current_app.config["DISPLAY_MAX_SIZE"], 1600),
            min(current_app.config["THUMBNAIL_MAX_SIZE"], 400),
            min(current_app.config["JPEG_QUALITY"], 78),
        )
        connection = get_db()
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT id FROM photos WHERE source_checksum = ? OR checksum = ?",
            (processed.source_checksum, processed.display_checksum),
        ).fetchone()
        caption = request.form.get("caption", "").strip()[:500] or None
        alt_text = request.form.get("alt_text", "").strip()[:500] or None
        if existing:
            photo_id = existing["id"]
            remove_created_files(processed)
        else:
            cursor = connection.execute(
                """
                INSERT INTO photos (
                    file_path, original_filename, checksum, width, height,
                    original_width, original_height, alt_text, caption, thumbnail_path,
                    source_checksum, managed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    f"uploads/photos/{processed.display_path.name}",
                    secure_filename(uploaded.filename) or "upload",
                    processed.display_checksum, processed.width, processed.height,
                    processed.original_width, processed.original_height, alt_text,
                    caption, f"uploads/photos/{processed.thumbnail_path.name}",
                    processed.source_checksum,
                ),
            )
            photo_id = cursor.lastrowid

        membership = connection.execute(
            "SELECT 1 FROM entry_photos WHERE entry_id = ? AND photo_id = ?",
            (entry_id, photo_id),
        ).fetchone()
        if membership is None:
            position = connection.execute(
                "SELECT COALESCE(MAX(position), 0) + 1 FROM entry_photos WHERE entry_id = ?",
                (entry_id,),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO entry_photos (entry_id, photo_id, position, caption_override) VALUES (?, ?, ?, ?)",
                (entry_id, photo_id, position, caption),
            )
        elif caption:
            connection.execute(
                "UPDATE entry_photos SET caption_override = ? WHERE entry_id = ? AND photo_id = ?",
                (caption, entry_id, photo_id),
            )
        connection.commit()
    except ValueError as error:
        if processed is not None:
            remove_created_files(processed)
        return jsonify(error=str(error)), 400
    except Exception:
        get_db().rollback()
        if processed is not None:
            remove_created_files(processed)
        raise

    photo = next(photo for photo in entry_photos(entry_id) if photo["id"] == photo_id)
    return jsonify(
        id=photo_id,
        marker=f"[[image:{photo_id}]]",
        thumbnail_url=url_for("uploaded_photo", filename=photo["preview_path"].rsplit("/", 1)[-1]),
        filename=photo["original_filename"],
        caption=photo["caption"] or "",
    )


@blueprint.app_template_global()
def public_entry_url(entry):
    if entry["status"] != "published":
        return None
    if entry["writing_type"] == "story":
        return url_for("stories.detail", slug=entry["slug"])
    if entry["published_at"]:
        return dated_entry_url(entry)
    return None


def get_album(album_id):
    return get_db().execute(
        "SELECT * FROM albums WHERE id = ?", (album_id,)
    ).fetchone()


def get_album_photos(album):
    return get_db().execute(
        """
        SELECT p.*, ap.position, COALESCE(p.thumbnail_path, p.file_path) AS preview_path
        FROM album_photos AS ap
        JOIN photos AS p ON p.id = ap.photo_id
        WHERE ap.album_id = ?
        ORDER BY ap.position
        """,
        (album["id"],),
    ).fetchall()


@blueprint.get("/albums/")
@admin_required
def albums():
    years = [
        row["year"]
        for row in get_db().execute(
            "SELECT DISTINCT year FROM albums WHERE year IS NOT NULL ORDER BY year DESC"
        )
    ]
    filters = {
        "q": query_text("q"),
        "status": query_choice("status", {"draft", "published"}),
        "year": query_choice("year", {str(year) for year in years}),
    }
    conditions = ["1 = 1"]
    parameters = []
    if filters["q"]:
        conditions.append(
            "(a.title LIKE ? ESCAPE '\\' OR a.slug LIKE ? ESCAPE '\\' "
            "OR a.label LIKE ? ESCAPE '\\')"
        )
        pattern = like_pattern(filters["q"])
        parameters.extend((pattern, pattern, pattern))
    if filters["status"]:
        conditions.append("a.status = ?")
        parameters.append(filters["status"])
    if filters["year"]:
        conditions.append("a.year = ?")
        parameters.append(int(filters["year"]))

    album_rows = get_db().execute(
        f"""
        SELECT a.id, a.slug, a.title, a.status, a.year, COUNT(ap.photo_id) AS photo_count
        FROM albums AS a
        LEFT JOIN album_photos AS ap ON ap.album_id = a.id
        WHERE {" AND ".join(conditions)}
        GROUP BY a.id
        ORDER BY a.year IS NULL, a.year DESC, a.slug
        """,
        parameters,
    ).fetchall()
    return render_template(
        "admin/albums.html",
        albums=album_rows,
        years=years,
        filters=filters,
        filters_active=any(filters.values()),
        current_section=None,
    )


@blueprint.route("/albums/new", methods=("GET", "POST"))
@admin_required
def create_album():
    values = {
        "title": request.form.get("title", ""),
        "slug": request.form.get("slug", ""),
        "label": request.form.get("label", ""),
        "description": request.form.get("description", ""),
        "year": request.form.get("year", ""),
        "status": request.form.get("status", "draft"),
        "tags": request.form.get("tags", ""),
    }
    if request.method == "POST":
        validate_csrf()
        values["title"] = values["title"].strip()
        values["slug"] = slugify(values["slug"] or values["title"])
        values["label"] = values["label"].strip() or values["title"]
        values["description"] = values["description"].strip() or None
        errors = []
        if not values["title"]:
            errors.append("An album title is required.")
        if not values["slug"]:
            errors.append("An album URL slug is required.")
        if values["status"] not in {"draft", "published"}:
            errors.append("The album status is invalid.")
        try:
            year = int(values["year"]) if values["year"].strip() else None
        except ValueError:
            year = None
            errors.append("The album year must be a number.")
        duplicate = get_db().execute(
            "SELECT id FROM albums WHERE slug = ?", (values["slug"],)
        ).fetchone()
        if duplicate:
            errors.append("That album URL slug is already in use.")

        if not errors:
            published_at = (
                datetime.now(ZoneInfo(current_app.config["SITE_TIMEZONE"])).isoformat()
                if values["status"] == "published"
                else None
            )
            connection = get_db()
            cursor = connection.execute(
                """
                INSERT INTO albums (
                    slug, title, label, description, year, status, published_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    values["slug"], values["title"], values["label"],
                    values["description"], year, values["status"], published_at,
                ),
            )
            sync_tags(connection, "album", cursor.lastrowid, values["tags"])
            connection.commit()
            flash("Album created. You can now upload photographs.", "success")
            return redirect(url_for("admin.edit_album", album_id=cursor.lastrowid))
        for error in errors:
            flash(error, "error")

    return render_template(
        "admin/album_create.html", values=values, current_section=None
    )


@blueprint.route("/albums/<int:album_id>/edit", methods=("GET", "POST"))
@admin_required
def edit_album(album_id):
    album = get_album(album_id)
    if album is None:
        return ("Album not found", 404)
    photos = get_album_photos(album)
    submitted = None

    if request.method == "POST":
        validate_csrf()
        submitted = request.form
        title = request.form.get("title", "").strip()
        label = request.form.get("label", "").strip() or title
        description = request.form.get("description", "").strip() or None
        status = request.form.get("status", "draft")
        year_value = request.form.get("year", "").strip()
        errors = []
        if not title:
            errors.append("An album title is required.")
        if status not in {"draft", "published"}:
            errors.append("The album status is invalid.")
        try:
            year = int(year_value) if year_value else None
        except ValueError:
            year = None
            errors.append("The album year must be a number.")

        photo_ids = [photo["id"] for photo in photos]
        positions = {}
        for photo_id in photo_ids:
            try:
                position = int(request.form.get(f"position_{photo_id}", ""))
                if position < 1:
                    raise ValueError
                positions[photo_id] = position
            except ValueError:
                errors.append("Every photograph position must be a positive number.")
                break
        if len(set(positions.values())) != len(positions):
            errors.append("Photograph positions must be unique.")

        cover_value = request.form.get("cover_photo_id", "").strip()
        try:
            cover_photo_id = int(cover_value) if cover_value else None
        except ValueError:
            cover_photo_id = None
            errors.append("The cover photograph is invalid.")
        if cover_photo_id is not None and cover_photo_id not in photo_ids:
            errors.append("The cover photograph must belong to this album.")

        if not errors:
            connection = get_db()
            connection.execute(
                """
                UPDATE albums SET title = ?, label = ?, description = ?, status = ?,
                    year = ?, cover_photo_id = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (title, label, description, status, year, cover_photo_id, album_id),
            )
            sync_tags(connection, "album", album_id, request.form.get("tags", ""))
            connection.execute(
                "UPDATE album_photos SET position = position + 1000000 WHERE album_id = ?",
                (album_id,),
            )
            for photo in photos:
                photo_id = photo["id"]
                connection.execute(
                    "UPDATE album_photos SET position = ? WHERE album_id = ? AND photo_id = ?",
                    (positions[photo_id], album_id, photo_id),
                )
                sync_tags(
                    connection,
                    "photo",
                    photo_id,
                    request.form.get(f"tags_{photo_id}", ""),
                )
                connection.execute(
                    """
                    UPDATE photos SET alt_text = ?, caption = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        request.form.get(f"alt_text_{photo_id}", "").strip() or None,
                        request.form.get(f"caption_{photo_id}", "").strip() or None,
                        photo_id,
                    ),
                )
            connection.commit()
            flash("Album saved.", "success")
            return redirect(url_for("admin.edit_album", album_id=album_id))
        for error in errors:
            flash(error, "error")

    album = get_album(album_id)
    photos = get_album_photos(album)
    return render_template(
        "admin/album_form.html",
        album=album,
        submitted=submitted,
        photos=photos,
        album_tags=tags_for(get_db(), "album", album_id),
        photo_tags={
            photo["id"]: tags_for(get_db(), "photo", photo["id"])
            for photo in photos
        },
        current_section=None,
    )


@blueprint.post("/albums/<int:album_id>/upload")
@admin_required
def upload_photo(album_id):
    validate_csrf()
    album = get_album(album_id)
    if album is None:
        return ("Album not found", 404)
    uploaded = request.files.get("photograph")
    if uploaded is None or not uploaded.filename:
        flash("Choose a photograph to upload.", "error")
        return redirect(url_for("admin.edit_album", album_id=album_id))

    processed = None
    try:
        processed = process_upload(
            uploaded,
            current_app.config["UPLOAD_FOLDER"],
            current_app.config["DISPLAY_MAX_SIZE"],
            current_app.config["THUMBNAIL_MAX_SIZE"],
            current_app.config["JPEG_QUALITY"],
        )
        connection = get_db()
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT id, file_path FROM photos WHERE source_checksum = ? OR checksum = ?",
            (processed.source_checksum, processed.display_checksum),
        ).fetchone()
        if existing:
            photo_id = existing["id"]
            expected_path = f"uploads/photos/{processed.display_path.name}"
            if existing["file_path"] != expected_path:
                remove_created_files(processed)
            alt_text = request.form.get("alt_text", "").strip()
            caption = request.form.get("caption", "").strip()
            if alt_text or caption:
                connection.execute(
                    """
                    UPDATE photos SET
                        alt_text = CASE WHEN ? != '' THEN ? ELSE alt_text END,
                        caption = CASE WHEN ? != '' THEN ? ELSE caption END,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (alt_text, alt_text, caption, caption, photo_id),
                )
        else:
            display_path = f"uploads/photos/{processed.display_path.name}"
            thumbnail_path = f"uploads/photos/{processed.thumbnail_path.name}"
            metadata = processed.metadata
            cursor = connection.execute(
                """
                INSERT INTO photos (
                    file_path, original_filename, checksum, width, height,
                    original_width, original_height, alt_text, caption, captured_at,
                    camera_make, camera_model, lens, exposure_seconds, aperture, iso,
                    focal_length_mm, orientation, metadata_json, thumbnail_path,
                    source_checksum, managed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    display_path,
                    secure_filename(uploaded.filename) or "upload",
                    processed.display_checksum,
                    processed.width,
                    processed.height,
                    processed.original_width,
                    processed.original_height,
                    request.form.get("alt_text", "").strip() or None,
                    request.form.get("caption", "").strip() or None,
                    metadata.captured_at,
                    metadata.camera_make,
                    metadata.camera_model,
                    metadata.lens,
                    metadata.exposure_seconds,
                    metadata.aperture,
                    metadata.iso,
                    metadata.focal_length_mm,
                    metadata.orientation,
                    metadata.metadata_json,
                    thumbnail_path,
                    processed.source_checksum,
                ),
            )
            photo_id = cursor.lastrowid

        membership = connection.execute(
            "SELECT 1 FROM album_photos WHERE album_id = ? AND photo_id = ?",
            (album_id, photo_id),
        ).fetchone()
        if membership is None:
            position = connection.execute(
                "SELECT COALESCE(MAX(position), 0) + 1 FROM album_photos WHERE album_id = ?",
                (album_id,),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO album_photos (album_id, photo_id, position) VALUES (?, ?, ?)",
                (album_id, photo_id, position),
            )
            connection.execute(
                "UPDATE albums SET cover_photo_id = COALESCE(cover_photo_id, ?) WHERE id = ?",
                (photo_id, album_id),
            )
            flash("Photograph uploaded and added to the album.", "success")
        else:
            flash("That photograph is already in this album.", "error")
        connection.commit()
    except ValueError as error:
        if processed is not None:
            remove_created_files(processed)
        flash(str(error), "error")
    except Exception:
        if processed is not None:
            existing = get_db().execute(
                "SELECT 1 FROM photos WHERE source_checksum = ? OR checksum = ?",
                (processed.source_checksum, processed.display_checksum),
            ).fetchone()
            if existing is None:
                remove_created_files(processed)
        get_db().rollback()
        raise
    return redirect(url_for("admin.edit_album", album_id=album_id))


@blueprint.post("/albums/<int:album_id>/photos/<int:photo_id>/remove")
@admin_required
def remove_photo(album_id, photo_id):
    validate_csrf()
    album = get_album(album_id)
    if album is None:
        return ("Album not found", 404)
    connection = get_db()
    connection.execute("BEGIN IMMEDIATE")
    photo = connection.execute(
        """
        SELECT p.* FROM photos AS p
        JOIN album_photos AS ap ON ap.photo_id = p.id
        WHERE ap.album_id = ? AND p.id = ?
        """,
        (album_id, photo_id),
    ).fetchone()
    if photo is None:
        return ("Photograph not found in this album", 404)

    connection.execute(
        "DELETE FROM album_photos WHERE album_id = ? AND photo_id = ?",
        (album_id, photo_id),
    )
    remaining = connection.execute(
        "SELECT photo_id FROM album_photos WHERE album_id = ? ORDER BY position",
        (album_id,),
    ).fetchall()
    connection.execute(
        "UPDATE album_photos SET position = position + 1000000 WHERE album_id = ?",
        (album_id,),
    )
    for position, row in enumerate(remaining, 1):
        connection.execute(
            "UPDATE album_photos SET position = ? WHERE album_id = ? AND photo_id = ?",
            (position, album_id, row["photo_id"]),
        )
    connection.execute(
        """
        UPDATE albums SET
            cover_photo_id = CASE
                WHEN cover_photo_id = ? THEN (
                    SELECT photo_id FROM album_photos
                    WHERE album_id = ? ORDER BY position LIMIT 1
                )
                ELSE cover_photo_id
            END,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (photo_id, album_id, album_id),
    )

    other_memberships = connection.execute(
        "SELECT COUNT(*) FROM album_photos WHERE photo_id = ?", (photo_id,)
    ).fetchone()[0]
    writing_references = connection.execute(
        """
        SELECT EXISTS(SELECT 1 FROM entry_photos WHERE photo_id = ?)
            OR EXISTS(SELECT 1 FROM entries WHERE featured_photo_id = ?)
        """,
        (photo_id, photo_id),
    ).fetchone()[0]
    managed_files = []
    if other_memberships == 0 and not writing_references:
        if photo["managed"]:
            managed_files = [photo["file_path"], photo["thumbnail_path"]]
        connection.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
    connection.commit()
    for stored_path in managed_files:
        if stored_path and not connection.execute(
            "SELECT 1 FROM photos WHERE file_path = ? OR thumbnail_path = ? LIMIT 1",
            (stored_path, stored_path),
        ).fetchone():
            (Path(current_app.config["UPLOAD_FOLDER"]) / stored_path.rsplit("/", 1)[-1]).unlink(
                missing_ok=True
            )
    if other_memberships:
        flash("Photograph removed from this album. It remains in another album.", "success")
    elif writing_references:
        flash("Photograph removed from this album. It remains attached to writing.", "success")
    else:
        flash("Photograph deleted. Its managed files will be cleaned up safely.", "success")
    return redirect(url_for("admin.edit_album", album_id=album_id))
