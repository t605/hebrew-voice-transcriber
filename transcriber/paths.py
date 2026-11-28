"""Where the program's own files are, both from source and as an installed .exe (PyInstaller)."""

import sys
from pathlib import Path


def resource_dir() -> Path:
    """Files bundled with the code (assets). In the installed program this is the "_internal" folder."""
    return Path(__file__).resolve().parent.parent


def app_dir() -> Path:
    """The folder with the files a user may open or edit: README.txt and the word lists."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return resource_dir()
