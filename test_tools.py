# test_tools.py - checks Kale's tools behave
from tools import get_time, open_app, open_website


def test_time_has_hours_and_minutes():
    assert ":" in get_time()


def test_blocks_apps_not_on_the_list():
    assert open_app("spotify").startswith("Not allowed")


def test_blocks_websites_without_https():
    assert open_website("http://dodgy.site").startswith("Not allowed")
