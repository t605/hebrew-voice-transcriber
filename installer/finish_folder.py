"""Finish and verify the PyInstaller folder: remove duplicated libraries, then make sure every DLL the
program imports is either inside it or part of Windows itself (so a clean PC needs nothing installed).

Usage (with the build environment, which has pefile): python finish_folder.py <built program folder>"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

# Parts under the GNU GPL: the program is published under MIT and must not contain them.
GPL_FILES = re.compile(r"(x264|x265|xvid)|^av\.libs$", re.IGNORECASE)
GPL_FLAGS = ("--enable-gpl", "--enable-nonfree", "--enable-libx264", "--enable-libx265", "--enable-libxvid")

# Folders whose own package code loads these libraries: a second identical copy at the top is not needed.
OWNERS = ("torch/lib", "ctranslate2", "numpy.libs", "scipy.libs", "scikit_learn.libs", "sklearn/.libs")
# Present in System32 on a developer PC, but not part of a clean Windows.
NOT_WINDOWS = re.compile(r"^(msvcp|vcruntime|vcomp|concrt|vccorlib|mfc|msvcr1|libomp|libiomp|cuda|cudart|nv|"
                         r"python|ffmpeg|avcodec|avformat|avutil|swresample|swscale|libssl|libcrypto|tbb|mkl_)")
BINARY = (".dll", ".pyd", ".exe")
# must sit at the top of _internal: any library may need them, whichever folder it is in
RUNTIME = ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_atomic_wait.dll",
           "msvcp140_codecvt_ids.dll", "vcruntime140.dll", "vcruntime140_1.dll", "vcruntime140_threads.dll",
           "vcomp140.dll", "concrt140.dll")


# shipped by a library, never used by this CPU-only program, and not ours to pass on
UNUSED = ("ctranslate2/cudnn64_9.dll",)


def remove_unused(internal: Path) -> None:
    for name in UNUSED:
        if (internal / name).is_file():
            (internal / name).unlink()
            print(f"      removed unused library: {name}")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def remove_duplicates(internal: Path) -> int:
    saved = 0
    for top in sorted(internal.glob("*.dll")):
        if top.name.lower() in RUNTIME:
            continue
        for owner in OWNERS:
            other = internal / owner / top.name
            if other.is_file() and other.stat().st_size == top.stat().st_size and digest(other) == digest(top):
                saved += top.stat().st_size
                top.unlink()
                break
    return saved


def gpl_files(app: Path) -> list[str]:
    return sorted(str(p.relative_to(app)) for p in app.rglob("*") if GPL_FILES.search(p.name))


def ffmpeg_config_problems(version_text: str) -> list[str]:
    """version_text is the output of "ffmpeg -version" of the bundled audio reader."""
    words = [w for line in version_text.splitlines() if line.startswith("configuration:") for w in line.split()]
    if not words:
        return ["ffmpeg -version shows no configuration"]
    return [f"the bundled FFmpeg is built with {flag}" for flag in GPL_FLAGS if flag in words]


def gpl_builds(app: Path) -> list[str]:
    """Every program and library of the audio reader carries the options it was built with: none may be
    a GPL or nonfree one."""
    found = []
    for path in sorted((app / "_internal" / "ffmpeg").glob("*")):
        if path.suffix.lower() not in BINARY:
            continue
        data = path.read_bytes()
        for flag in GPL_FLAGS:
            if re.search(rb"(?<![\w-])" + re.escape(flag.encode()) + rb"(?![\w-])", data):
                found.append(f"{path.name} was built with {flag}")
    return found


def check_audio_reader(app: Path) -> list[str]:
    exe = app / "_internal" / "ffmpeg" / "ffmpeg.exe"
    if not exe.is_file():
        return ["the audio reader _internal\\ffmpeg\\ffmpeg.exe is missing"]
    done = subprocess.run([str(exe), "-version"], capture_output=True, text=True, errors="replace")
    return ffmpeg_config_problems(done.stdout)


def missing_imports(app: Path) -> dict[str, set[str]]:
    import pefile  # only the build environment has it

    files = [p for p in app.rglob("*") if p.suffix.lower() in BINARY]
    bundled = {p.name.lower() for p in files}
    system = Path(os.environ["SystemRoot"]) / "System32"
    missing: dict[str, set[str]] = {}
    for path in files:
        try:
            pe = pefile.PE(str(path), fast_load=True)
            pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
        except pefile.PEFormatError:
            continue
        for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
            name = entry.dll.decode().lower()
            if name in bundled or name.startswith(("api-ms-win-", "ext-ms-")):
                continue
            if (system / name).is_file() and not NOT_WINDOWS.match(name):
                continue
            missing.setdefault(name, set()).add(str(path.relative_to(app)))
    return missing


def main(app: str) -> int:
    folder = Path(app)
    remove_unused(folder / "_internal")
    saved = remove_duplicates(folder / "_internal")
    print(f"      removed duplicated libraries: {saved / 1048576:.0f} MB")
    missing = missing_imports(folder)
    for name, users in sorted(missing.items()):
        print(f"      NOT PROVIDED: {name} (needed by {sorted(users)[0]})")
    absent = [name for name in RUNTIME if not (folder / "_internal" / name).is_file()]
    for name in absent:
        print(f"      MISSING at the top of _internal: {name}")
    problems = check_audio_reader(folder) + gpl_builds(folder) + \
        [f"part under the GPL: {name}" for name in gpl_files(folder)]
    for problem in problems:
        print(f"      REFUSED: {problem}")
    return 1 if missing or absent or problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
