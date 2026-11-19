"""Public daily blog pages."""

from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, current_app, render_template, url_for

from .db import get_db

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
def blog_entry_url(entry):
    published = published_date(entry["published_at"])
    return url_for(
        "blog.detail",
        year=published.year,
        month=published.month,
        day=published.day,
        slug=entry["slug"],
    )


@blueprint.get("/index.html")
@blueprint.get("/")
def index():
    entries = get_db().execute(
        """
        SELECT slug, title, excerpt, published_at
        FROM entries
        WHERE kind = 'blog' AND status = 'published' AND published_at IS NOT NULL
        ORDER BY published_at DESC, id DESC
        """
    ).fetchall()
    return render_template(
        "blog/index.html",
        entries=entries,
        current_section="blog",
    )


@blueprint.get("/<int:year>/<int:month>/<int:day>/<slug>/")
def detail(year, month, day, slug):
    entry = get_db().execute(
        """
        SELECT slug, title, body, body_format, published_at
        FROM entries
        WHERE kind = 'blog' AND status = 'published'
          AND published_at IS NOT NULL AND slug = ?
        """,
        (slug,),
    ).fetchone()
    try:
        requested_date = datetime(year, month, day).date()
    except ValueError:
        abort(404)
    if entry is None or published_date(entry["published_at"]).date() != requested_date:
        abort(404)
    paragraphs = entry["body"].split("\n\n") if entry["body_format"] == "plain" else None
    return render_template(
        "blog/detail.html",
        entry=entry,
        paragraphs=paragraphs,
        current_section="blog",
        current_label=entry["title"],
    )
