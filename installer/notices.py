"""Write THIRD-PARTY-NOTICES.txt for the packages that are inside the built program.

Usage: python notices.py <built program folder> <output file>
A package is listed when its metadata or its import folder is inside the build."""

import json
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
(GPL-2.0, GPL-3.0, LGPL-2.1, LGPL-3.0, Apache-2.0, MIT, the two Intel licences, Python) and
the licence files that the packages ship themselves.

Notes
- Python (PSF licence, licenses\\Python.txt) and the Microsoft Visual C++ runtime files are included.
- Qt 6, PySide6 and Shiboken6 {qt} are used under the LGPL v3 (licenses\\LGPL-3.0.txt and GPL-3.0.txt).
  Their libraries are separate files in "_internal\\PySide6" and "_internal\\shiboken6" and may be replaced
  by your own compatible build.
  Source code: https://download.qt.io/official_releases/qt/ and
  https://download.qt.io/official_releases/QtForPython/
  Third-party code inside Qt: https://doc.qt.io/qt-6/licenses-used-in-qt.html
- CTranslate2 (MIT licence, by the OpenNMT authors) runs the speech models.
- Also included inside packages: OpenSSL (Apache-2.0) and the Silero voice-activity model (MIT).
- From Intel, unchanged, in binary form. Copyright (C) 1997-2025, Intel Corporation. All rights reserved.
  These Intel files may not be reverse engineered, decompiled or disassembled.
  * Parts of the oneAPI Math Kernel Library, inside torch and CTranslate2: Intel Simplified Software License,
    licenses\Intel-Simplified-Software-License.txt
  * The OpenMP runtime (libiomp5md.dll), delivered with CTranslate2 and with torch: Intel End User License
    Agreement for Developer Tools, licenses\Intel-EULA-for-Developer-Tools.txt, and the notices in
    licenses\Intel-OpenMP-third-party-programs.txt (both taken from Intel's package intel-openmp 2025.3.0,
    whose file is identical to the one in CTranslate2).
- The program's own code is under the MIT licence (LICENSE.txt).

Speech models (NOT part of this program: the user downloads them from huggingface.co, in the versions
the program was tested with; licence as shown on each model's page on 2026-11-30)
    https://huggingface.co/ivrit-ai/whisper-large-v3-turbo-ct2        (Apache-2.0, by ivrit-ai)
    https://huggingface.co/ivrit-ai/whisper-large-v3-ct2              (Apache-2.0, by ivrit-ai)
    https://huggingface.co/Systran/faster-whisper-large-v3            (MIT, by Systran)
    https://huggingface.co/pyannote/speaker-diarization-community-1   (CC-BY-4.0, by pyannote)

"""
RELEASES = "https://github.com/t605/hebrew-voice-transcriber/releases"


def header() -> str:
    try:
        qt = metadata.version("PySide6_Essentials")
    except metadata.PackageNotFoundError:
        qt = ""
    return HEADER.format(qt=qt)


# "--enable-<name>" of the FFmpeg build -> its folder in vendor/ffmpeg/licences (made by ffmpeg_sources.py;
# third-party files with their authors' addresses, so they are not kept in git)
FLAG_FOLDERS = {f"lib{n}": n for n in ("aom", "aribb24", "dav1d", "freetype", "fribidi", "harfbuzz", "kvazaar",
                                       "openh264", "openjpeg", "openmpt", "opus", "rav1e", "shaderc", "snappy",
                                       "soxr", "srt", "theora", "twolame", "uavs3d", "vmaf", "vorbis", "vvenc",
                                       "zimg", "zvbi")}
FLAG_FOLDERS |= {n: n for n in ("libaribcaption", "libass", "libbluray", "libjxl", "libplacebo", "librist",
                                "librsvg", "libvpl", "libvpx", "libwebp", "libxml2", "libzmq")}
FLAG_FOLDERS |= {"libgme": "game-music-emu", "liblcevc-dec": "LCEVCdec", "libmp3lame": "lame",
                 "liboapv": "openapv", "libopencore-amrnb": "opencore-amr", "libopencore-amrwb": "opencore-amr",
                 "libssh": "libssh-mirror", "libsvtav1": "SVT-AV1"}
FFMPEG_LICENCES = Path(__file__).resolve().parent.parent / "vendor" / "ffmpeg" / "licences"


def enabled_libraries(version_text: str) -> list[str]:
    return sorted({w.removeprefix("--enable-") for line in version_text.splitlines()
                   if line.startswith("configuration:") for w in line.split() if w.startswith("--enable-lib")})


def missing_library_licences(version_text: str, folder: Path = FFMPEG_LICENCES) -> list[str]:
    return [n for n in enabled_libraries(version_text)
            if n not in FLAG_FOLDERS or not any((folder / FLAG_FOLDERS[n]).glob("*"))]


def copy_ffmpeg_licences(texts: Path) -> None:
    shutil.copytree(FFMPEG_LICENCES, texts / "ffmpeg", dirs_exist_ok=True)


def ffmpeg_notice(version_text: str) -> str:
    """The paragraph about the audio reader, from the output of its "ffmpeg -version"."""
    lines = version_text.splitlines()
    libraries = enabled_libraries(version_text)
    archive = json.loads((Path(__file__).parent / "ffmpeg_libraries.json").read_text(encoding="utf-8"))
    return "\n".join([
        "FFmpeg (the audio reader, a separate program)",
        "---------------------------------------------",
        f"{lines[0] if lines else 'FFmpeg'}",
        "Files: \"_internal\\ffmpeg\" (ffmpeg.exe and its libraries). Licence: GNU LGPL version 3 or later",
        "(_internal\\ffmpeg\\LICENSE.txt; licenses\\LGPL-3.0.txt, GPL-3.0.txt, LGPL-2.1.txt). The build has no",
        "x264, x265 or other GPL-only parts. You may replace these files with your own compatible build.",
        f"Build used, unchanged: {ffmpeg_bundle.URL}",
        f"FFmpeg source code of this build: {ffmpeg_bundle.FFMPEG_SOURCE}",
        f"A copy of that source archive is attached to this program's release: {RELEASES}",
        f"Build scripts, which name the source of every library below: {ffmpeg_bundle.BUILD_SCRIPTS}",
        "Libraries built into it, each under its own licence. Their licence texts, and those of the libraries",
        "they need, are in licenses\ffmpeg (one folder each; Rust packages: rust-packages.txt). The sources of",
        "those under LGPL, MPL or GPL wording, with the build scripts, are attached to the same release as",
        f"{archive['source_archive']}",
        *[f"    {name}" for name in libraries],
        "Options this build was made with (all that are switched on):",
        "    " + " ".join(w for line in lines if line.startswith("configuration:") for w in line.split()
                          if w.startswith("--enable-")),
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
CODE_SUFFIXES = (".py", ".pyc", ".pyi", ".pyd", ".dll", ".exe", ".h", ".so")


def general_text(licence: str) -> str | None:
    """The general licence text to point at when a package ships none of its own."""
    low = licence.lower()
    if "lgpl-3" in low:
        return "LGPL-3.0.txt"
    return "Apache-2.0.txt" if "apache" in low else "MIT.txt" if "mit" in low.split() or low == "mit" else None


# licence files of authors whose package ships none (downloaded from their repositories on 2026-11-30:
# github.com/OpenNMT/CTranslate2 tag v4.8.2, github.com/janaindrajit/primePy branch master)
SUPPLIED = Path(__file__).parent / "licenses" / "packages"


def supplied_licence(name: str, folder: Path) -> int:
    source = SUPPLIED / name.lower() / "LICENSE.txt"
    if not source.is_file():
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, folder / "1-LICENSE.txt")
    return 1


def needs_own_text(licence: str) -> bool:
    """MIT and BSD licences require the authors' own copyright line: a general text is not enough."""
    low = licence.lower()
    return "mit" in low.replace("-", " ").split() or "bsd" in low


def packed_modules(app: Path) -> set[str]:
    """Top-level names of the pure Python modules packed inside the exe (they have no folder)."""
    from PyInstaller.archive.readers import CArchiveReader
    exe = next(app.glob("*.exe"))
    archive = CArchiveReader(str(exe))
    pyz = next(name for name in archive.toc if name.lower().startswith("pyz"))
    return {name.split(".")[0].lower() for name in archive.open_embedded_archive(pyz).toc}


def copy_licences(dist, folder: Path) -> int:
    """Files named like a licence, and everything in a package's own "licenses" folder."""
    copied = 0
    for item in dist.files or []:
        source = Path(dist.locate_file(item))
        parts = [p.lower() for p in Path(str(item)).parts]
        in_folder = any(p.endswith(".dist-info") for p in parts) and "licenses" in parts[:-1]
        named = LICENCE_FILE.match(source.name) and source.suffix.lower() not in CODE_SUFFIXES
        # Qt's commercial licence is not the one it is used under here
        if (in_folder or named) and "commercial" not in source.name.lower() and source.is_file():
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
    copy_ffmpeg_licences(texts)
    present = {p.name.lower() for p in internal.iterdir()} | packed_modules(Path(app))
    modules: dict[str, list[str]] = {}
    for module, dists in metadata.packages_distributions().items():
        for dist in dists:
            modules.setdefault(dist, []).append(module)
    found = {}
    without_text = []
    for dist in metadata.distributions():
        name = dist.metadata["Name"]
        if not name or name.lower() in NOT_SHIPPED:
            continue
        folder = f"{name.replace('-', '_').lower()}-{dist.version}.dist-info".lower()
        inside = folder in present or any(m.lower() in present or f"{m.lower()}.pyd" in present
                                          for m in modules.get(name, []))
        if inside:
            licence = licence_of(dist.metadata)
            if not (copy_licences(dist, texts / name) or supplied_licence(name, texts / name)):
                if needs_own_text(licence):
                    without_text.append(f"{name} {dist.version} ({licence})")
                elif general_text(licence):
                    licence += f" (text: licenses\\{general_text(licence)})"
            found[name.lower()] = (name, dist.version, licence,
                                   dist.metadata.get("Home-page") or "")
    lines = [f"{n} {v}\n    licence: {lic}" + (f"\n    {url}" if url else "") for n, v, lic, url in
             (found[k] for k in sorted(found))]
    reader = subprocess.run([str(internal / "ffmpeg" / "ffmpeg.exe"), "-version"], capture_output=True, text=True,
                            errors="replace", check=True).stdout
    Path(output).write_text(header() + ffmpeg_notice(reader) + "\n".join(lines) + "\n", encoding="utf-8",
                            newline="\r\n")
    print(f"{len(found)} components listed")
    for entry in sorted(without_text):
        print(f"      NO COPYRIGHT TEXT: {entry} - add installer\\licenses\\packages\\<name>\\LICENSE.txt")
    unlisted = missing_library_licences(reader)
    for entry in unlisted:
        print(f"      NO LICENCE TEXT for the FFmpeg library {entry} - run installer\ffmpeg_sources.py")
    return 0 if found and not without_text and not unlisted else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
