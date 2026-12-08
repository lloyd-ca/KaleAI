# tools.py - the only actions Kale is allowed to take
import subprocess
import webbrowser
from datetime import datetime

# The approved list: the name Kale hears -> the command that opens it
APPS = {
    "firefox": ["firefox"],
    "files": ["nemo"],
    "terminal": ["gnome-terminal"],
    "text editor": ["xed"],
}


def get_time() -> str:
    """Returns the current time and date."""
    return datetime.now().strftime("%H:%M on %A %d %B")


def open_app(name: str) -> str:
    """Opens an app on the computer. Only works for apps on the approved list.

    Args:
        name: The app to open, e.g. "firefox", "files", "terminal" or "text editor".
    """
    name = name.lower().strip()
    if name not in APPS:
        return "Not allowed. I can only open: " + ", ".join(APPS)
    try:
        subprocess.Popen(APPS[name])
    except FileNotFoundError:
        return name + " isn't installed on this computer."
    return "Opened " + name + "."


def open_website(url: str) -> str:
    """Opens a website in the browser.

    Args:
        url: The full web address, starting with https://
    """
    if not url.startswith("https://"):
        return "Not allowed. I only open https:// addresses."
    webbrowser.open(url)
    return "Opened " + url + "."



