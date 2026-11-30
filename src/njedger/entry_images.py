"""Render photographs attached to a piece of writing."""

import re

from flask import url_for
from markupsafe import Markup, escape

from .db import get_db

IMAGE_MARKER = re.compile(r"\[\[image:(\d+)\]\]")


def entry_photos(entry_id):
    return get_db().execute(
        """
        SELECT p.id, p.file_path, COALESCE(p.thumbnail_path, p.file_path) AS preview_path,
               p.original_filename, p.alt_text,
               COALESCE(ep.caption_override, p.caption) AS caption
        FROM entry_photos AS ep
        JOIN photos AS p ON p.id = ep.photo_id
        WHERE ep.entry_id = ?
        ORDER BY ep.position
        """,
        (entry_id,),
    ).fetchall()


def render_entry_body(entry):
    photos = {str(photo["id"]): photo for photo in entry_photos(entry["id"])}
    output = []
    def add_text(part):
        if entry["body_format"] == "html":
            output.append(Markup(part))  # This format is explicitly trusted in the editor.
        else:
            output.extend(
                Markup("<p>{}</p>").format(escape(paragraph))
                for paragraph in re.split(r"\n\s*\n", part.strip())
                if paragraph.strip()
            )

    previous_end = 0
    for match in IMAGE_MARKER.finditer(entry["body"]):
        add_text(entry["body"][previous_end:match.start()])
        photo = photos.get(match.group(1))
        if photo:
            url = url_for("uploaded_photo", filename=photo["file_path"].rsplit("/", 1)[-1])
            alt = photo["alt_text"] or photo["caption"] or ""
            caption = photo["caption"]
            output.append(
                Markup('<figure class="story-image"><img src="{}" alt="{}" loading="lazy" decoding="async">{}</figure>').format(
                    url,
                    alt,
                    Markup('<figcaption>{}</figcaption>').format(caption) if caption else "",
                )
            )
        else:
            output.append(escape(match.group(0)))
        previous_end = match.end()
    add_text(entry["body"][previous_end:])
    return Markup("\n").join(output)
