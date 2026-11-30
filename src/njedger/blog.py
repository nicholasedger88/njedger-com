"""Public daily creative writing and diary pages."""

from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, current_app, render_template, url_for

from .db import get_db
from .entry_images import render_entry_body

blueprint = Blueprint("blog", __name__, url_prefix="/blog")


def published_date(value):
    published = datetime.fromisoformat(value)
    if published.tzinfo is None:
        published = published.replace(tzinfo=ZoneInfo(current_app.config["SITE_TIMEZONE"]))
    return published.astimezone(ZoneInfo(current_app.config["SITE_TIMEZONE"]))


@blueprint.app_template_filter("display_date")
def display_date(value):
    published = published_date(value)
    return f"{published.day} {published.strftime('%B %Y')}"


@blueprint.app_template_global()
def dated_entry_url(entry):
    published = published_date(entry["published_at"])
    return url_for(
        "diary.detail" if entry["writing_type"] == "diary" else "blog.detail",
        year=published.year,
        month=published.month,
        day=published.day,
        slug=entry["slug"],
    )


@blueprint.get("/index.html")
@blueprint.get("/")
def index():
    return dated_index("creative")


def dated_index(writing_type):
    entries = get_db().execute(
        """
        SELECT slug, title, excerpt, published_at, writing_type
        FROM entries
        WHERE writing_type = ?
          AND status = 'published' AND published_at IS NOT NULL
        ORDER BY published_at DESC, id DESC
        """,
        (writing_type,),
    ).fetchall()
    return render_template(
        "blog/index.html",
        entries=entries,
        current_section=writing_type,
    )


@blueprint.get("/<int:year>/<int:month>/<int:day>/<slug>/")
def detail(year, month, day, slug):
    return dated_detail("creative", year, month, day, slug)


def dated_detail(writing_type, year, month, day, slug):
    entry = get_db().execute(
        """
        SELECT id, slug, title, body, body_format, published_at
        FROM entries
        WHERE writing_type = ? AND status = 'published'
          AND published_at IS NOT NULL AND slug = ?
        """,
        (writing_type, slug),
    ).fetchone()
    try:
        requested_date = datetime(year, month, day).date()
    except ValueError:
        abort(404)
    if entry is None or published_date(entry["published_at"]).date() != requested_date:
        abort(404)
    return render_template(
        "blog/detail.html",
        entry=entry,
        rendered_body=render_entry_body(entry),
        current_section=writing_type,
        current_label=entry["title"],
    )
