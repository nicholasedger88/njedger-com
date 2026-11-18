"""Tag parsing and relationship helpers."""

import re
import unicodedata

TAG_RELATIONSHIPS = {
    "entry": ("entry_tags", "entry_id"),
    "photo": ("photo_tags", "photo_id"),
    "album": ("album_tags", "album_id"),
}


def slugify(value):
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")


def parse_tags(value):
    tags = []
    seen = set()
    for item in str(value or "").split(","):
        name = " ".join(item.split())
        slug = slugify(name)
        if name and slug and slug not in seen:
            tags.append((slug, name))
            seen.add(slug)
    return tags


def tags_for(connection, target_type, target_id):
    table, column = TAG_RELATIONSHIPS[target_type]
    rows = connection.execute(
        f"""
        SELECT t.name FROM tags AS t
        JOIN {table} AS relationship ON relationship.tag_id = t.id
        WHERE relationship.{column} = ?
        ORDER BY t.name COLLATE NOCASE
        """,
        (target_id,),
    ).fetchall()
    return ", ".join(row["name"] for row in rows)


def sync_tags(connection, target_type, target_id, value):
    table, column = TAG_RELATIONSHIPS[target_type]
    tag_ids = []
    for slug, name in parse_tags(value):
        connection.execute(
            "INSERT INTO tags (slug, name) VALUES (?, ?) ON CONFLICT (slug) DO NOTHING",
            (slug, name),
        )
        tag_id = connection.execute(
            "SELECT id FROM tags WHERE slug = ?", (slug,)
        ).fetchone()["id"]
        tag_ids.append(tag_id)
    connection.execute(f"DELETE FROM {table} WHERE {column} = ?", (target_id,))
    connection.executemany(
        f"INSERT INTO {table} ({column}, tag_id) VALUES (?, ?)",
        ((target_id, tag_id) for tag_id in tag_ids),
    )
    connection.execute(
        """
        DELETE FROM tags
        WHERE NOT EXISTS (SELECT 1 FROM entry_tags WHERE tag_id = tags.id)
          AND NOT EXISTS (SELECT 1 FROM photo_tags WHERE tag_id = tags.id)
          AND NOT EXISTS (SELECT 1 FROM album_tags WHERE tag_id = tags.id)
        """
    )
