"""Write THIRD-PARTY-NOTICES.txt for the packages that are inside the built program.

Usage: python notices.py <built program folder> <output file>
A package is listed when its metadata or its import folder is inside the build."""

import re
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import ffmpeg_bundle

# the build tools, and PyAV: the installed program reads audio with its own FFmpeg instead
NOT_SHIPPED = ("pyinstaller", "pip", "av")

HEADER = """THIRD-PARTY COMPONENTS INSIDE HEBREW VOICE TRANSCRIBER
=====================================================
The program contains the components below, each under its own licence. This list is generated
at build time. Licence texts are in the folder "licenses" next to this file: the general texts
(GPL-2.0, GPL-3.0, LGPL-2.1, LGPL-3.0, Apache-2.0, MIT, Python) and, for every package that ships one, its own files.

Notes
- Python (PSF licence, licenses\\Python.txt) and the Microsoft Visual C++ runtime files are included.
- Qt 6 / PySide6 is used under the LGPL v3. The Qt libraries are separate files in
  "_internal\\PySide6" and may be replaced by your own compatible build.
  Source code: https://download.qt.io/official_releases/
- Also included inside packages: OpenSSL (Apache-2.0), Intel OpenMP runtime (Intel Simplified
  Software License) and the Silero voice-activity model (MIT).
- The speech models are NOT part of this program: they are downloaded from huggingface.co by the
  user and have their own licences and terms.
- The program's own code is under the MIT licence (LICENSE.txt).

"""


def ffmpeg_notice(version_text: str) -> str:
    """The paragraph about the audio reader, from the output of its "ffmpeg -version"."""
    lines = version_text.splitlines()
    libraries = sorted({w.removeprefix("--enable-") for line in lines if line.startswith("configuration:")
                        for w in line.split() if w.startswith("--enable-lib")})
    return "\n".join([
        "FFmpeg (the audio reader, a separate program)",
        "---------------------------------------------",
        f"{lines[0] if lines else 'FFmpeg'}",
        "Files: \"_internal\\ffmpeg\" (ffmpeg.exe and its libraries). Licence: GNU LGPL version 3 or later",
        "(_internal\\ffmpeg\\LICENSE.txt; licenses\\LGPL-3.0.txt, GPL-3.0.txt, LGPL-2.1.txt). The build has no",
        "x264, x265 or other GPL-only parts. You may replace these files with your own compatible build.",
        f"Build used, unchanged: {ffmpeg_bundle.URL}",
        f"FFmpeg source code of this build: {ffmpeg_bundle.FFMPEG_SOURCE}",
        f"Build scripts, which name the source of every library below: {ffmpeg_bundle.BUILD_SCRIPTS}",
        "Libraries built into it, each under its own licence (the licence texts of these libraries are not",
        "repeated here; they come with their sources):",
        *[f"    {name}" for name in libraries],
        "", ""])


def licence_of(meta) -> str:
    text = (meta.get("License-Expression") or "").strip()
    if not text:
        classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or []
                       if c.startswith("License ::")]
        text = ", ".join(c for c in classifiers if c != "OSI Approved")
    if not text:
        text = (meta.get("License") or "").strip().split("\n")[0][:80]
    return text or "see the package's own files"


LICENCE_FILE = re.compile(r"^(licen[cs]e|copying|notice|authors|third.?party)", re.IGNORECASE)
TEXT_SUFFIXES = ("", ".txt", ".md", ".rst")


def general_text(licence: str) -> str | None:
    """The general licence text to point at when a package ships none of its own."""
    low = licence.lower()
    return "Apache-2.0.txt" if "apache" in low else "MIT.txt" if "mit" in low.split() or low == "mit" else None


def packed_modules(app: Path) -> set[str]:
    """Top-level names of the pure Python modules packed inside the exe (they have no folder)."""
    from PyInstaller.archive.readers import CArchiveReader
    exe = next(app.glob("*.exe"))
    archive = CArchiveReader(str(exe))
    pyz = next(name for name in archive.toc if name.lower().startswith("pyz"))
    return {name.split(".")[0].lower() for name in archive.open_embedded_archive(pyz).toc}


def copy_licences(dist, folder: Path) -> int:
    copied = 0
    for item in dist.files or []:
        source = Path(dist.locate_file(item))
        if (LICENCE_FILE.match(source.name) and source.suffix.lower() in TEXT_SUFFIXES
                and source.is_file()):
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, folder / f"{copied + 1}-{source.name}"[:80])
            copied += 1
    return copied


def main(app: str, output: str) -> int:
    internal = Path(app) / "_internal"
    texts = Path(output).parent / "licenses"
    texts.mkdir(parents=True, exist_ok=True)
    for general in (Path(__file__).parent / "licenses").glob("*.txt"):
        shutil.copyfile(general, texts / general.name)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", texts / "Python.txt")
    present = {p.name.lower() for p in internal.iterdir()} | packed_modules(Path(app))
    modules: dict[str, list[str]] = {}
    for module, dists in metadata.packages_distributions().items():
        for dist in dists:
            modules.setdefault(dist, []).append(module)
    found = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"]
        if not name or name.lower() in NOT_SHIPPED:
            continue
        folder = f"{name.replace('-', '_').lower()}-{dist.version}.dist-info".lower()
        inside = folder in present or any(m.lower() in present or f"{m.lower()}.pyd" in present
                                          for m in modules.get(name, []))
        if inside:
            licence = licence_of(dist.metadata)
            if not copy_licences(dist, texts / name) and general_text(licence):
                licence += f" (text: licenses\\{general_text(licence)})"
            found[name.lower()] = (name, dist.version, licence,
                                   dist.metadata.get("Home-page") or "")
    lines = [f"{n} {v}\n    licence: {lic}" + (f"\n    {url}" if url else "") for n, v, lic, url in
             (found[k] for k in sorted(found))]
    reader = subprocess.run([str(internal / "ffmpeg" / "ffmpeg.exe"), "-version"], capture_output=True, text=True,
                            errors="replace", check=True).stdout
    Path(output).write_text(HEADER + ffmpeg_notice(reader) + "\n".join(lines) + "\n", encoding="utf-8",
                            newline="\r\n")
    print(f"{len(found)} components listed")
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
