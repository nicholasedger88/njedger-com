"""Public story index and detail pages."""

from flask import Blueprint, abort, render_template

from .db import get_db

blueprint = Blueprint("stories", __name__, url_prefix="/stories")


@blueprint.get("/")
@blueprint.get("/index.html")
def index():
    stories = get_db().execute(
        """
        SELECT slug, title
        FROM entries
        WHERE kind = 'story' AND status = 'published'
        ORDER BY slug
        """
    ).fetchall()
    return render_template(
        "stories/index.html",
        stories=stories,
        current_section="stories",
    )


@blueprint.get("/<slug>.html")
def detail(slug):
    story = get_db().execute(
        """
        SELECT slug, title, body, body_format
        FROM entries
        WHERE kind = 'story' AND status = 'published' AND slug = ?
        """,
        (slug,),
    ).fetchone()
    if story is None:
        abort(404)

    paragraphs = story["body"].split("\n\n") if story["body_format"] == "plain" else None
    return render_template(
        "stories/detail.html",
        story=story,
        paragraphs=paragraphs,
        current_section="stories",
        current_label=story["title"],
    )
