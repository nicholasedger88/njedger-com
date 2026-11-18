from njedger import create_app


def test_home_page():
    app = create_app({"TESTING": True})
    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"Writing, reading, photography" in response.data
    assert b'class="video-background-page"' in response.data
    assert b"/assets/video/birds-background.mp4" in response.data
    assert b"/blog/" in response.data
    assert b"/portfolio/" in response.data
    assert b"/stories/index.html" in response.data
    assert b"/tags/" in response.data
    assert b'/static/design-system.css' in response.data

    stylesheet = app.test_client().get("/static/design-system.css")
    assert stylesheet.status_code == 200
    assert b"--color-canvas" in stylesheet.data


def test_health_check():
    app = create_app({"TESTING": True})
    response = app.test_client().get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_homepage_video_is_served_from_existing_assets():
    app = create_app({"TESTING": True})
    response = app.test_client().head("/assets/video/birds-background.mp4")

    assert response.status_code == 200
    assert response.content_type == "video/mp4"
