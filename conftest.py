# conftest.py - shared test setup: every test gets its own empty ~/.kale folder,
# so tests never touch your real memory, activity or calendar files.
import pytest

import settings


@pytest.fixture(autouse=True)
def fresh_kale_home(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "KALE_HOME", tmp_path / "kale_home")
    monkeypatch.delenv("CALENDAR_URLS", raising=False)
    return settings.KALE_HOME
