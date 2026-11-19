"""Public photograph album pages."""

from datetime import datetime
from flask import Blueprint, abort, render_template, url_for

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


def stored_photo_url(file_path):
    return url_for("uploaded_photo", filename=file_path.rsplit("/", 1)[-1])


def photo_view(row, album_title):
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
        "image_url": stored_photo_url(row["file_path"]),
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
    rows = get_db().execute(
        """
        SELECT p.*, ap.position
        FROM album_photos AS ap
        JOIN photos AS p ON p.id = ap.photo_id
        WHERE ap.album_id = ? AND p.managed = 1
        ORDER BY ap.position
        """,
        (album_record["id"],),
    ).fetchall()
    photographs = [
        photo_view(row, album_record["title"]) for row in rows
    ]
    return render_template(
        "portfolio/album.html",
        album=album_record,
        photographs=photographs,
        current_section="photographs",
        current_label=album_record["label"],
    )
blueprint.add_app_template_global(stored_photo_url)
