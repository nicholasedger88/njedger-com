"""Public tag pages."""

from flask import Blueprint, abort, render_template

from .db import get_db

tags_blueprint = Blueprint("tags", __name__, url_prefix="/tags")


@tags_blueprint.get("/")
def tag_index():
    tags = get_db().execute(
        """
        WITH public_tags AS (
          SELECT t.slug, t.name,
               (SELECT COUNT(*) FROM entry_tags et JOIN entries e ON e.id = et.entry_id
                WHERE et.tag_id = t.id AND e.status = 'published'
                  AND (e.kind = 'story' OR e.published_at IS NOT NULL)) +
               (SELECT COUNT(*) FROM album_tags at JOIN albums a ON a.id = at.album_id
                WHERE at.tag_id = t.id AND a.status = 'published') +
               (SELECT COUNT(DISTINCT pt.photo_id) FROM photo_tags pt
                WHERE pt.tag_id = t.id AND EXISTS (
                    SELECT 1 FROM album_photos ap JOIN albums pa ON pa.id = ap.album_id
                    WHERE ap.photo_id = pt.photo_id AND pa.status = 'published'
                )) AS item_count
          FROM tags AS t
        )
        SELECT slug, name, item_count FROM public_tags
        WHERE item_count > 0
        ORDER BY name COLLATE NOCASE
        """
    ).fetchall()
    return render_template("tags/index.html", tags=tags, current_section="tags")


@tags_blueprint.get("/<slug>/")
def tag_detail(slug):
    tag = get_db().execute(
        "SELECT id, slug, name FROM tags WHERE slug = ?", (slug,)
    ).fetchone()
    if tag is None:
        abort(404)
    entries = get_db().execute(
        """
        SELECT e.kind, e.slug, e.title, e.published_at
        FROM entries e JOIN entry_tags et ON et.entry_id = e.id
        WHERE et.tag_id = ? AND e.status = 'published'
          AND (e.kind = 'story' OR e.published_at IS NOT NULL)
        ORDER BY e.published_at DESC, e.title COLLATE NOCASE
        """,
        (tag["id"],),
    ).fetchall()
    albums = get_db().execute(
        """
        SELECT a.slug, COALESCE(a.label, a.title) AS label
        FROM albums a JOIN album_tags at ON at.album_id = a.id
        WHERE at.tag_id = ? AND a.status = 'published'
        ORDER BY a.year DESC, a.title COLLATE NOCASE
        """,
        (tag["id"],),
    ).fetchall()
    photos = get_db().execute(
        """
        SELECT p.alt_text,
               COALESCE(
                   p.thumbnail_path,
                   (SELECT pf.file_path FROM photo_files pf
                    WHERE pf.photo_id = p.id AND pf.is_primary = 1 LIMIT 1)
               ) AS preview_path
        FROM photos p JOIN photo_tags pt ON pt.photo_id = p.id
        WHERE pt.tag_id = ? AND EXISTS (
            SELECT 1 FROM album_photos ap JOIN albums a ON a.id = ap.album_id
            WHERE ap.photo_id = p.id AND a.status = 'published'
        )
        ORDER BY p.id DESC
        """,
        (tag["id"],),
    ).fetchall()
    if not entries and not albums and not photos:
        abort(404)
    return render_template(
        "tags/detail.html",
        tag=tag,
        entries=entries,
        albums=albums,
        photos=photos,
        current_section="tags",
    )
