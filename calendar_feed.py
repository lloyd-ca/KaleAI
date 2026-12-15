# calendar_feed.py - reads your calendars so Kale can answer "what've I got tomorrow?"
#
# Works with any calendar "subscribe" link (ICS / webcal): the uni timetable,
# Canvas deadlines, a published Outlook calendar, Google Calendar's secret
# address. Put the links in .env:  CALENDAR_URLS=https://...,https://...
# The last copy of each calendar is saved in ~/.kale/calendar, so Kale still
# knows your timetable when the Wi-Fi drops.
import os
import re
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events
import requests

import settings

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_cache = {"time": 0.0, "calendars": []}


def calendar_urls() -> list:
    urls = []
    for url in os.getenv("CALENDAR_URLS", "").split(","):
        url = url.strip()
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://"):]
        if url:
            urls.append(url)
    return urls


def _saved_copy(number):
    return settings.KALE_HOME / "calendar" / f"feed{number}.ics"


def load_calendars(force: bool = False) -> list:
    """Downloads each calendar (at most every CALENDAR_REFRESH_MINUTES)."""
    fresh = time.time() - _cache["time"] < settings.CALENDAR_REFRESH_MINUTES * 60
    if fresh and _cache["calendars"] and not force:
        return _cache["calendars"]
    calendars = []
    for number, url in enumerate(calendar_urls()):
        saved = _saved_copy(number)
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.content
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(data)
        except requests.RequestException:
            if not saved.exists():
                continue
            data = saved.read_bytes()  # offline: use the last copy we saved
        try:
            calendars.append(icalendar.Calendar.from_ical(data))
        except ValueError:
            continue  # not a real calendar file (e.g. a login page)
    _cache.update(time=time.time(), calendars=calendars)
    return calendars


def parse_day(text: str, today: date = None) -> date:
    """Turns 'today', 'tomorrow', 'friday' or '2027-01-14' into a date."""
    today = today or datetime.now(ZoneInfo(settings.TIMEZONE)).date()
    text = text.lower().strip()
    if text in ("", "today", "tonight"):
        return today
    if text == "tomorrow":
        return today + timedelta(days=1)
    if text == "yesterday":
        return today - timedelta(days=1)
    for i, name in enumerate(WEEKDAYS):
        if name in text:
            ahead = (i - today.weekday()) % 7
            if "next" in text and ahead == 0:
                ahead = 7
            return today + timedelta(days=ahead)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return date.fromisoformat(text)
    raise ValueError(f"I don't know which day '{text}' is.")


def events_on(day: date) -> list:
    """Every event on one day, as (start, end, title, place), earliest first."""
    tz = ZoneInfo(settings.TIMEZONE)
    start = datetime.combine(day, datetime.min.time(), tz)
    end = start + timedelta(days=1)
    found = []
    for calendar in load_calendars():
        for event in recurring_ical_events.of(calendar).between(start, end):
            begins = event.get("DTSTART").dt
            finishes = event.get("DTEND").dt if event.get("DTEND") else begins
            if isinstance(begins, datetime):
                begins = begins.astimezone(tz) if begins.tzinfo else begins.replace(tzinfo=tz)
                finishes = finishes.astimezone(tz) if finishes.tzinfo else finishes.replace(tzinfo=tz)
            title = str(event.get("SUMMARY", "Untitled")).strip()
            place = str(event.get("LOCATION", "")).strip()
            found.append((begins, finishes, title, place))

    def sort_key(item):  # all-day events (plain dates) go first
        b = item[0]
        return (1, b) if isinstance(b, datetime) else (0, start)

    return sorted(found, key=sort_key)


def describe_day(day: date) -> str:
    if not calendar_urls():
        return "No calendar connected yet. Add CALENDAR_URLS to the .env file."
    events = events_on(day)
    label = day.strftime("%A %d %B")
    if not events:
        return f"Nothing in the calendar for {label}."
    lines = []
    for begins, finishes, title, place in events:
        when = (f"{begins:%H:%M}-{finishes:%H:%M}" if isinstance(begins, datetime) else "All day")
        lines.append(f"{when} {title}" + (f" ({place})" if place else ""))
    return f"{label}:\n" + "\n".join(lines)
