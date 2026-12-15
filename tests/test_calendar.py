# test_calendar.py - reading calendars, with a fake timetable (no internet needed).
from datetime import date

import pytest
import requests

import calendar_feed
import tools

TIMETABLE = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//test//EN
BEGIN:VTIMEZONE
TZID:Europe/London
BEGIN:STANDARD
DTSTART:19701025T020000
TZOFFSETFROM:+0100
TZOFFSETTO:+0000
RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU
END:STANDARD
BEGIN:DAYLIGHT
DTSTART:19700329T010000
TZOFFSETFROM:+0000
TZOFFSETTO:+0100
RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU
END:DAYLIGHT
END:VTIMEZONE
BEGIN:VEVENT
UID:1
SUMMARY:Microeconomics Lecture
LOCATION:Stopford Building
DTSTART;TZID=Europe/London:20261201T110000
DTEND;TZID=Europe/London:20261201T120000
RRULE:FREQ=WEEKLY;COUNT=10
END:VEVENT
BEGIN:VEVENT
UID:2
SUMMARY:Data Analytics Lab
DTSTART:20261215T140000Z
DTEND:20261215T160000Z
END:VEVENT
BEGIN:VEVENT
UID:4
SUMMARY:Summer exam
DTSTART:20270601T100000Z
DTEND:20270601T110000Z
END:VEVENT
BEGIN:VEVENT
UID:3
SUMMARY:Coursework deadline
DTSTART;VALUE=DATE:20261215
DTEND;VALUE=DATE:20261216
END:VEVENT
END:VCALENDAR
"""


class FakeResponse:
    content = TIMETABLE

    def raise_for_status(self):
        pass


@pytest.fixture
def one_calendar(monkeypatch):
    monkeypatch.setenv("CALENDAR_URLS", "webcal://timetables.example.ac.uk/feed.ics")
    calendar_feed._cache.update(time=0.0, calendars=[])
    asked = []
    monkeypatch.setattr(requests, "get", lambda url, timeout: asked.append(url) or FakeResponse())
    return asked


def test_webcal_links_become_https(one_calendar):
    assert calendar_feed.calendar_urls() == ["https://timetables.example.ac.uk/feed.ics"]


def test_a_day_with_everything(one_calendar):
    text = calendar_feed.describe_day(date(2026, 12, 15))  # a Tuesday
    lines = text.splitlines()
    assert lines[0] == "Tuesday 15 December:"
    assert lines[1] == "All day Coursework deadline"
    assert lines[2] == "11:00-12:00 Microeconomics Lecture (Stopford Building)"
    assert lines[3] == "14:00-16:00 Data Analytics Lab"


def test_weekly_lecture_repeats(one_calendar):
    assert "Microeconomics" in calendar_feed.describe_day(date(2026, 12, 22))
    assert "Nothing in the calendar" in calendar_feed.describe_day(date(2026, 12, 23))


def test_summer_time_is_handled(one_calendar):
    # 10:00 UTC in June is 11:00 in the UK (BST)
    assert "11:00-12:00 Summer exam" in calendar_feed.describe_day(date(2027, 6, 1))
    # the 10th weekly lecture (2 Feb) is still at 11:00
    assert "11:00-12:00 Microeconomics" in calendar_feed.describe_day(date(2027, 2, 2))


def test_offline_uses_the_saved_copy(one_calendar, monkeypatch):
    calendar_feed.load_calendars(force=True)  # saves a copy

    def no_wifi(url, timeout):
        raise requests.ConnectionError

    monkeypatch.setattr(requests, "get", no_wifi)
    calendar_feed._cache.update(time=0.0, calendars=[])
    assert "Microeconomics" in calendar_feed.describe_day(date(2026, 12, 15))


def test_day_words():
    today = date(2026, 12, 14)  # Monday
    assert calendar_feed.parse_day("tomorrow", today) == date(2026, 12, 15)
    assert calendar_feed.parse_day("friday", today) == date(2026, 12, 18)
    assert calendar_feed.parse_day("monday", today) == today
    assert calendar_feed.parse_day("next monday", today) == date(2026, 12, 21)
    assert calendar_feed.parse_day("2027-01-14", today) == date(2027, 1, 14)


def test_no_calendar_connected():
    assert "No calendar connected" in tools.get_schedule("tomorrow")


def test_unknown_day_is_explained():
    assert "don't know which day" in tools.get_schedule("the day after the match")
