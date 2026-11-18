from html.parser import HTMLParser

import pytest

from njedger import create_app, db
from njedger.importers.stories import import_stories


class StoryPage(HTMLParser):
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
            self.paragraphs.append("".join(self.paragraph_parts))
            self.in_paragraph = False
        elif tag == "div" and self.in_story_text and not self.in_paragraph:
            self.in_story_text = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if self.in_paragraph:
            self.paragraph_parts.append(data)


@pytest.fixture
def story_app(tmp_path):
    database = tmp_path / "test.sqlite"
    connection = db.connect(database)
    try:
        db.migrate(connection)
        stories = import_stories(connection)
    finally:
        connection.close()
    app = create_app({"TESTING": True, "DATABASE": database})
    return app, stories


def test_story_indexes_use_legacy_paths(story_app):
    app, stories = story_app
    client = app.test_client()

    for path in ("/stories/", "/stories/index.html"):
        response = client.get(path)
        assert response.status_code == 200
        assert b'class="video-background-page"' in response.data
        assert b"/assets/video/birds-background.mp4" in response.data
        for story in stories:
            assert f'/stories/{story.slug}.html'.encode() in response.data


def test_every_imported_story_renders_all_content(story_app):
    app, stories = story_app
    client = app.test_client()

    for story in stories:
        response = client.get(f"/stories/{story.slug}.html")
        assert response.status_code == 200
        assert b'class="video-background-page"' not in response.data
        page = StoryPage()
        page.feed(response.get_data(as_text=True))
        page.close()
        assert "".join(page.title_parts).strip() == story.title
        assert tuple(page.paragraphs) == story.paragraphs


def test_unknown_story_returns_not_found(story_app):
    app, _ = story_app
    response = app.test_client().get("/stories/not-a-story.html")
    assert response.status_code == 404
