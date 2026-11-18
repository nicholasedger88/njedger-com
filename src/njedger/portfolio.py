"""Public photograph album pages."""

from datetime import datetime
from pathlib import PurePosixPath

from flask import Blueprint, abort, render_template, send_from_directory, url_for

from . import db
from .db import get_db

blueprint = Blueprint("portfolio", __name__, url_prefix="/portfolio")


def format_number(value):
    return f"{float(value):g}" if value is not None else None


def format_shutter_speed(value):
    if value is None:
        return None
    seconds = float(value)
    if seconds <= 0:
        return None
    if seconds < 1:
        denominator = round(1 / seconds)
        if denominator and abs(seconds - (1 / denominator)) < 0.000001:
            return f"1/{denominator} s"
    return f"{seconds:g} s"


def format_camera(make, model):
    make = str(make or "").strip()
    model = str(model or "").strip()
    display_make = make.title() if make.isupper() else make
    if display_make and model.casefold().startswith(display_make.casefold()):
        return model
    return " ".join(part for part in (display_make, model) if part) or None


def format_capture_date(value):
    if not value:
        return None, None
    try:
        captured = datetime.fromisoformat(value)
    except ValueError:
        return None, None
    display = f"{captured.day} {captured.strftime('%b %Y')} · {captured.strftime('%H:%M')}"
    return captured.isoformat(), display


def stored_photo_url(file_path, album_slug=None):
    path = PurePosixPath(file_path)
    if path.parts[:2] == ("uploads", "photos"):
        return url_for("uploaded_photo", filename=path.name)
    slug = album_slug or path.parts[2]
    return url_for("portfolio.image_file", slug=slug, filename=path.name)


def photo_view(row, album_title, album_slug):
    position = row["position"]
    datetime_value, capture_date = format_capture_date(row["captured_at"])
    metadata = [
        format_camera(row["camera_make"], row["camera_model"]),
        format_shutter_speed(row["exposure_seconds"]),
        f"f/{format_number(row['aperture'])}" if row["aperture"] is not None else None,
        f"ISO {row['iso']}" if row["iso"] is not None else None,
        f"{format_number(row['focal_length_mm'])} mm"
        if row["focal_length_mm"] is not None
        else None,
    ]
    return {
        "position": position,
        "label": row["alt_text"] or f"{album_title} — photograph {position}",
        "caption": row["caption"],
        "image_url": stored_photo_url(row["file_path"], album_slug),
        "width": row["width"],
        "height": row["height"],
        "loading": "eager" if position <= 2 else "lazy",
        "camera": metadata[0],
        "technical": [item for item in metadata[1:] if item],
        "datetime": datetime_value,
        "capture_date": capture_date,
        "has_metadata": any(metadata) or capture_date,
    }


@blueprint.get("/index.html")
@blueprint.get("/")
def index():
    albums = get_db().execute(
        """
        SELECT slug, COALESCE(label, title) AS label, year
        FROM albums
        WHERE status = 'published'
        ORDER BY year IS NULL, year DESC, slug
        """
    ).fetchall()
    groups = []
    for album in albums:
        year = str(album["year"]) if album["year"] is not None else "undated"
        if not groups or groups[-1]["year"] != year:
            groups.append({"year": year, "albums": []})
        groups[-1]["albums"].append(album)
    return render_template(
        "portfolio/index.html",
        groups=groups,
        current_section="photographs",
    )


@blueprint.get("/photos/<slug>/index.html")
def album(slug):
    album_record = get_db().execute(
        """
        SELECT id, slug, title, COALESCE(label, title) AS label, description, year
        FROM albums
        WHERE slug = ? AND status = 'published'
        """,
        (slug,),
    ).fetchone()
    if album_record is None:
        abort(404)
    prefix = f"portfolio/photos/{slug}/images/"
    rows = get_db().execute(
        """
        SELECT p.*, ap.position,
               COALESCE(
                   (SELECT album_file.file_path
                    FROM photo_files AS album_file
                    WHERE album_file.photo_id = p.id
                      AND album_file.file_path GLOB ?
                    LIMIT 1),
                   (SELECT primary_file.file_path
                    FROM photo_files AS primary_file
                    WHERE primary_file.photo_id = p.id
                      AND primary_file.is_primary = 1
                    LIMIT 1)
               ) AS file_path
        FROM album_photos AS ap
        JOIN photos AS p ON p.id = ap.photo_id
        WHERE ap.album_id = ?
        ORDER BY ap.position
        """,
        (f"{prefix}*", album_record["id"]),
    ).fetchall()
    photographs = [
        photo_view(row, album_record["title"], album_record["slug"]) for row in rows
    ]
    return render_template(
        "portfolio/album.html",
        album=album_record,
        photographs=photographs,
        current_section="photographs",
        current_label=album_record["label"],
    )


@blueprint.get("/photos/<slug>/images/<path:filename>")
def image_file(slug, filename):
    folder = db.PROJECT_ROOT / "portfolio" / "photos" / slug / "images"
    return send_from_directory(folder, filename)


blueprint.add_app_template_global(stored_photo_url)
