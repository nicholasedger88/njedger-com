from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

import pytest

from njedger import create_app, db
from njedger.importers.portfolio import import_portfolio


class GalleryPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []
        self.metadata = []
        self.exif_depth = 0
        self.in_time = False
        self.field_parts = []
        self.current_fields = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "img" and "src" in attributes:
            filename = Path(unquote(urlparse(attributes["src"]).path)).name
            self.images.append(
                (filename, attributes.get("width"), attributes.get("height"))
            )
        if tag == "span":
            classes = attributes.get("class", "").split()
            if "photo-exif" in classes:
                self.exif_depth = 1
                self.current_fields = []
            elif self.exif_depth:
                self.exif_depth += 1
                self.field_parts = []
        elif tag == "time" and self.exif_depth:
            self.in_time = True
            self.field_parts = []

    def handle_endtag(self, tag):
        if tag == "span" and self.exif_depth > 1:
            self.current_fields.append("".join(self.field_parts).strip())
            self.field_parts = []
            self.exif_depth -= 1
        elif tag == "span" and self.exif_depth == 1:
            self.metadata.append(tuple(self.current_fields))
            self.current_fields = None
            self.exif_depth = 0
        elif tag == "time" and self.in_time:
            self.current_fields.append("".join(self.field_parts).strip())
            self.field_parts = []
            self.in_time = False

    def handle_data(self, data):
        if self.exif_depth > 1 or self.in_time:
            self.field_parts.append(data)


def parse_gallery(content):
    parser = GalleryPage()
    parser.feed(content)
    parser.close()
    return parser


@pytest.fixture(scope="module")
def portfolio_app(tmp_path_factory):
    database = tmp_path_factory.mktemp("portfolio-routes") / "test.sqlite"
    connection = db.connect(database)
    try:
        db.migrate(connection)
        import_portfolio(connection)
    finally:
        connection.close()
    return create_app({"TESTING": True, "DATABASE": database})


def test_portfolio_index_contains_every_legacy_album(portfolio_app):
    response = portfolio_app.test_client().get("/portfolio/index.html")
    assert response.status_code == 200
    assert b'class="video-background-page"' in response.data
    assert b"/assets/video/birds-background.mp4" in response.data
    for folder in (db.PROJECT_ROOT / "portfolio" / "photos").iterdir():
        if folder.is_dir() and not folder.name.startswith("."):
            path = f"/portfolio/photos/{folder.name}/index.html".encode()
            assert path in response.data


def test_every_album_preserves_image_order_and_dimensions(portfolio_app):
    client = portfolio_app.test_client()
    for generated_page in sorted(
        (db.PROJECT_ROOT / "portfolio" / "photos").glob("*/index.html")
    ):
        slug = generated_page.parent.name
        legacy = parse_gallery(generated_page.read_text(encoding="utf-8"))
        response = client.get(f"/portfolio/photos/{slug}/index.html")
        assert response.status_code == 200
        assert b'class="video-background-page"' not in response.data
        database_page = parse_gallery(response.get_data(as_text=True))
        assert database_page.images == legacy.images


def test_abstract_exif_display_matches_generated_page(portfolio_app):
    generated = db.PROJECT_ROOT / "portfolio" / "photos" / "abstract" / "index.html"
    legacy = parse_gallery(generated.read_text(encoding="utf-8"))
    response = portfolio_app.test_client().get(
        "/portfolio/photos/abstract/index.html"
    )
    database_page = parse_gallery(response.get_data(as_text=True))
    assert database_page.metadata == legacy.metadata


def test_album_images_and_missing_albums(portfolio_app):
    client = portfolio_app.test_client()
    image = client.head("/portfolio/photos/abstract/images/IMG_5436.jpg")
    assert image.status_code == 200
    assert image.content_type == "image/jpeg"
    assert client.get("/portfolio/photos/not-an-album/index.html").status_code == 404
