from pathlib import Path
from urllib.parse import urlsplit

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(client, monkeypatch):
    def request(method, url, **kwargs):
        kwargs.pop("timeout", None)
        return client.request(method, urlsplit(url).path, **kwargs)

    monkeypatch.setattr("frontend.client.httpx.request", request)
    monkeypatch.setattr("httpx.get", lambda url, **kwargs: request("GET", url, **kwargs))
    return AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=25)


def test_explore_renders_and_filtering_works(app):
    app.run()
    assert not app.exception
    assert any("home base" in heading.value for heading in app.subheader)
    app.text_input[0].set_value("No such neighbourhood")
    next(button for button in app.button if button.label == "Find my place →").click().run()
    assert not app.exception
    assert any("No places match" in item.value for item in app.info)


def test_owner_demo_login_and_dashboard(app):
    app.run().switch_page("frontend/pages/account.py").run()
    assert not app.exception
    next(button for button in app.button if button.label == "Try the owner studio").click().run()
    assert not app.exception
    next(button for button in app.button if button.label == "Open owner studio →").click().run()
    assert not app.exception
    assert any("starts with you" in title.value for title in app.title)


def test_admin_demo_login_and_review_queue(app):
    app.run().switch_page("frontend/pages/account.py").run()
    next(button for button in app.button if button.label == "Try the admin review desk").click().run()
    next(button for button in app.button if button.label == "Open review desk →").click().run()
    assert not app.exception
    assert any("Keep the community" in title.value for title in app.title)


def test_view_listing_and_compare(app):
    app.run()
    next(button for button in app.button if button.label == "View place").click().run()
    assert not app.exception
    assert any("Rooms, costs" in title.value for title in app.subheader)
    next(button for button in app.button if button.label == "Add to comparison").click().run()
    app.switch_page("frontend/pages/compare.py").run()
    assert not app.exception
    assert len(app.table) == 1


def test_owner_can_submit_a_new_listing(app, client):
    app.run().switch_page("frontend/pages/account.py").run()
    next(button for button in app.button if button.label == "Try the owner studio").click().run()
    next(button for button in app.button if button.label == "Open owner studio →").click().run()
    values = {
        "Property name": "UI Test Student Home",
        "Neighbourhood": "Test Colony",
        "Full property address": "12 Sample Road, Test Colony",
        "Public contact phone": "+919876543210",
    }
    for widget in app.text_input:
        if widget.label in values:
            widget.set_value(values[widget.label])
    next(widget for widget in app.text_area if widget.label == "About your property").set_value(
        "A quiet student home with a common study room and shared kitchen."
    )
    next(widget for widget in app.checkbox if "agree to publish" in widget.label).check()
    next(button for button in app.button if button.label == "Save & submit for review →").click().run()
    assert not app.exception
    assert any("Listing submitted" in item.value for item in app.success)
    assert client.get("/api/listings", params={"q": "UI Test"}).json()["total"] == 0


def test_student_can_save_and_revisit_a_place(app):
    app.run().switch_page("frontend/pages/account.py").run()
    next(button for button in app.button if button.label == "Explore as a student").click().run()
    next(button for button in app.button if button.label == "Find my next place →").click().run()
    next(button for button in app.button if button.label == "♡ Save").click().run()
    app.switch_page("frontend/pages/saved.py").run()
    assert not app.exception
    assert any(button.label == "♥ Saved" for button in app.button)


def test_admin_can_publish_from_the_ui(app, client):
    app.run().switch_page("frontend/pages/account.py").run()
    next(button for button in app.button if button.label == "Try the admin review desk").click().run()
    next(button for button in app.button if button.label == "Open review desk →").click().run()
    next(button for button in app.button if button.label == "Approve & publish").click().run()
    assert not app.exception
    assert client.get("/api/listings", params={"q": "Quiet Corner"}).json()["total"] == 1


def test_shortlist_button_navigates_to_comparison(app):
    app.run()
    next(button for button in app.button if button.label == "+ Compare").click().run()
    next(button for button in app.button if button.label == "Compare your 1 selected place(s) →").click().run()
    assert not app.exception
    assert any(title.value == "A clearer choice." for title in app.title)
    assert len(app.table) == 1
