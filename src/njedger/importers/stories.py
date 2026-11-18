"""Import the legacy plain-text and generated HTML stories."""

from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from njedger import db


@dataclass(frozen=True)
class Story:
    slug: str
    title: str
    paragraphs: tuple[str, ...]
    source_path: Path


@dataclass(frozen=True)
class ImportReport:
    stories: tuple[Story, ...]
    inserted: int
    updated: int
    skipped: int

    def __iter__(self):
        return iter(self.stories)

    def __len__(self):
        return len(self.stories)


class VisibleText(HTMLParser):
    """Collect visible text while removing legacy markup."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


class GeneratedStory(HTMLParser):
    """Read a title and paragraphs from a generated legacy story page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.in_story_text = False
        self.in_paragraph = False
        self.title_parts = []
        self.paragraph_parts = []
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "h2" and attributes.get("id") == "story-title":
            self.in_title = True
        elif tag == "div" and "story-text" in attributes.get("class", "").split():
            self.in_story_text = True
        elif tag == "p" and self.in_story_text:
            self.in_paragraph = True
            self.paragraph_parts = []

    def handle_endtag(self, tag):
        if tag == "h2" and self.in_title:
            self.in_title = False
        elif tag == "p" and self.in_paragraph:
            paragraph = "".join(self.paragraph_parts).strip()
            if paragraph:
                self.paragraphs.append(paragraph)
            self.in_paragraph = False
        elif tag == "div" and self.in_story_text and not self.in_paragraph:
            self.in_story_text = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if self.in_paragraph:
            self.paragraph_parts.append(data)


def read_text_story(source):
    text = source.read_text(encoding="utf-8-sig")
    title, separator, body = text.partition("\n")
    if not separator or not title.strip():
        raise ValueError(f"Story needs a title on its first line: {source}")

    parser = VisibleText()
    parser.feed(body)
    parser.close()
    paragraphs = tuple(
        line for line in "".join(parser.parts).splitlines() if line.strip()
    )
    slug = source.stem if source.suffix.lower() == ".txt" else source.name
    return Story(slug, title.strip(), paragraphs, source)


def read_generated_story(source):
    parser = GeneratedStory()
    parser.feed(source.read_text(encoding="utf-8"))
    parser.close()
    title = "".join(parser.title_parts).strip()
    if not title or not parser.paragraphs:
        raise ValueError(f"Could not read generated story: {source}")
    return Story(source.stem, title, tuple(parser.paragraphs), source)


def discover_stories(project_root=db.PROJECT_ROOT):
    stories_root = Path(project_root) / "stories"
    source_root = stories_root / "stories"
    sources = sorted(
        source
        for source in source_root.iterdir()
        if source.is_file()
        and not source.name.startswith(".")
        and source.suffix.lower() in {"", ".txt"}
    )
    stories = [read_text_story(source) for source in sources]
    source_slugs = {story.slug for story in stories}

    generated_only = sorted(
        page
        for page in stories_root.glob("*.html")
        if page.stem != "index" and page.stem not in source_slugs
    )
    stories.extend(read_generated_story(page) for page in generated_only)
    return sorted(stories, key=lambda story: story.slug)


def import_stories(connection, project_root=db.PROJECT_ROOT, overwrite=False):
    """Import missing stories, optionally replacing existing story content."""
    stories = discover_stories(project_root)
    inserted = 0
    updated = 0
    skipped = 0
    for story in stories:
        source_path = story.source_path.relative_to(project_root).as_posix()
        existing = connection.execute(
            """
            SELECT id FROM entries
            WHERE (kind = 'story' AND slug = ?)
               OR (source_system = 'legacy-stories' AND source_id = ?)
            """,
            (story.slug, story.slug),
        ).fetchone()
        values = (
            story.slug,
            story.title,
            "\n\n".join(story.paragraphs),
            story.slug,
            source_path,
        )
        if existing is None:
            connection.execute(
                """
                INSERT INTO entries (
                    kind, slug, title, body, body_format, status,
                    source_system, source_id, source_path
                )
                VALUES ('story', ?, ?, ?, 'plain', 'published',
                        'legacy-stories', ?, ?)
                """,
                values,
            )
            inserted += 1
        elif overwrite:
            connection.execute(
                """
                UPDATE entries SET
                    slug = ?, title = ?, body = ?, body_format = 'plain',
                    status = 'published', source_system = 'legacy-stories',
                    source_id = ?, source_path = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (*values, existing["id"]),
            )
            updated += 1
        else:
            skipped += 1
    connection.commit()
    return ImportReport(tuple(stories), inserted, updated, skipped)
