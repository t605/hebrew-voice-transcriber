"""Finish and verify the PyInstaller folder: remove duplicated libraries, then make sure every DLL the
program imports is either inside it or part of Windows itself (so a clean PC needs nothing installed).

Usage (with the build environment, which has pefile): python finish_folder.py <built program folder>"""

import hashlib
import os
import re
import sys
from pathlib import Path

import pefile

# Folders whose own package code loads these libraries: a second identical copy at the top is not needed.
OWNERS = ("torch/lib", "ctranslate2", "av.libs", "numpy.libs", "scipy.libs", "scikit_learn.libs", "sklearn/.libs")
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


def missing_imports(app: Path) -> dict[str, set[str]]:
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
    return 1 if missing or absent else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
