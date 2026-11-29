"""The audio reader of the installed program: one pinned FFmpeg build under the LGPL (BtbN/FFmpeg-Builds,
variant "lgpl-shared": no x264, x265 or other GPL parts). The build script puts it into the program folder.

Usage: python ffmpeg_bundle.py <destination folder>
The build is taken from vendor\\ffmpeg\\ (not in git); if it is not there it is downloaded once. A file
with another SHA-256 is refused. To change the build, change all the constants below together."""

import hashlib
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

TAG = "autobuild-2026-10-31-12-59"
ARCHIVE = "ffmpeg-n8.1.3-27-g8dca1586f4-win64-lgpl-shared-8.1.zip"
SHA256 = "5cef7bc48e513f3cee7c881e8b2999d835541edb1846c3e89443a67f8f8556ab"
URL = f"https://github.com/BtbN/FFmpeg-Builds/releases/download/{TAG}/{ARCHIVE}"
FFMPEG_SOURCE = "https://github.com/FFmpeg/FFmpeg/archive/8dca1586f468bfcbb78ae3ed618af1361d9f140a.tar.gz"
BUILD_SCRIPTS = f"https://github.com/BtbN/FFmpeg-Builds/tree/{TAG}"
FILES = ("ffmpeg.exe", "avcodec-62.dll", "avdevice-62.dll", "avfilter-11.dll", "avformat-62.dll",
         "avutil-60.dll", "swresample-6.dll", "swscale-9.dll", "LICENSE.txt")
VENDOR = Path(__file__).resolve().parent.parent / "vendor" / "ffmpeg"


def extract(archive: Path, destination: Path) -> None:
    """Take exactly FILES out of the build (programs and DLLs from bin, the licence from the top)."""
    with zipfile.ZipFile(archive) as z:
        inside = {}
        for name in z.namelist():
            parts = name.split("/")[1:]  # without the build's own top folder
            if parts == ["LICENSE.txt"] or (len(parts) == 2 and parts[0] == "bin"):
                inside[parts[-1]] = name
        missing = [f for f in FILES if f not in inside]
        if missing:
            raise RuntimeError(f"not in the FFmpeg build: {', '.join(missing)}")
        destination.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            with z.open(inside[f]) as source, open(destination / f, "wb") as target:
                shutil.copyfileobj(source, target)


def prepare(destination: Path, fetch=urllib.request.urlretrieve) -> None:
    archive = VENDOR / ARCHIVE
    if not archive.is_file():
        VENDOR.mkdir(parents=True, exist_ok=True)
        print(f"      downloading {URL}")
        part = archive.with_name(archive.name + ".part")
        fetch(URL, part)
        part.replace(archive)
    found = hashlib.sha256(archive.read_bytes()).hexdigest()
    if found != SHA256:
        raise RuntimeError(f"{archive} has another checksum than the pinned build ({found}). Delete it and "
                           "build again; if it happens again, do not use the file.")
    extract(archive, destination)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
    print(f"      audio reader: {ARCHIVE}")
