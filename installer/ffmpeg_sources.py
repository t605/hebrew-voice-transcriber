"""Maintainer tool, run when the pinned FFmpeg build changes (needs internet, about 1.5 GB of downloads):

    python -I installer/ffmpeg_sources.py <BtbN FFmpeg-Builds "scripts.d" folder> <work folder>

It reads which libraries the build scripts use for this variant (win64, LGPL, FFmpeg 8.1), downloads each at
the exact commit (plus the submodules and Rust packages that get compiled in), writes the licence texts to
vendor/ffmpeg/licences/ (not in git) and the list to installer/ffmpeg_libraries.json, and packs the sources of the
libraries under LGPL / MPL / GPL wording, with the build scripts, into vendor/ffmpeg/. Nothing downloaded is run."""
import concurrent.futures, hashlib, html, io, json, os, re, shutil, subprocess, sys, tarfile, tomllib
import urllib.parse, urllib.request
from pathlib import Path

SCRIPTS, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
ROOT = Path(__file__).resolve().parent.parent
# submodules that a library's build script compiles into it (shaderc names its parts in a DEPS file)
SUBMODULES = {"libplacebo": r".", "mbedtls": r"tf-psa-crypto$", "glib": r"gvdb", "libjxl": r"highway$", "zimg": r"."}
SHADERC_DEPS = {"glslang": "https://github.com/KhronosGroup/glslang",
                "spirv_tools": "https://github.com/KhronosGroup/SPIRV-Tools",
                "spirv_headers": "https://github.com/KhronosGroup/SPIRV-Headers"}
GIT = os.path.expandvars(r"%LOCALAPPDATA%\GitHubDesktop\app-3.6.11\resources\app\git\cmd\git.exe")
# disabled for win64 lgpl 8.1: GPL/nonfree only, Linux only, not for this FFmpeg version, or build helpers
OFF = re.compile(r"^(10-xorg|25-fftw3|45-x11/|45-pulseaudio|50-vaapi/(30|40)|50-avisynth|50-davs2|50-dvd/|50-fdk|50-frei0r|"
                 r"50-libcurl/|50-rubberband|50-vidstab|50-whisper|50-x264|50-x265|50-xavs2|50-xvid)")
LICENCE = re.compile(r"(^|/)(copying|licen[cs]e|notice|copyright|patents|ftl\.txt|gplv2\.txt)[^/]*$", re.I)
SKIP_PATH = re.compile(r"(^|/)(test|tests|testdata|third_party|thirdparty|external|fuzz|doc/examples)/", re.I)


def libraries():
    seen = {}
    for p in sorted(SCRIPTS.rglob("*.sh")):
        rel = p.relative_to(SCRIPTS).as_posix()
        if OFF.match(rel):
            continue
        v = dict(re.findall(r'^SCRIPT_((?:REPO|COMMIT|REV)\d*)="?([^"\n]*)"?', p.read_text(encoding="utf-8"), re.M))
        for n in ("", "2", "3"):
            repo, ref = v.get("REPO" + n), v.get("COMMIT" + n) or v.get("REV" + n)
            if repo and ref:
                name = repo.rstrip("/").split("/")[-1].removesuffix(".git")
                if name in ("code", "lame"):
                    name = re.search(r"/p/([^/]+)/", repo).group(1)
                key = (repo, ref)
                if key not in seen:
                    taken = [x["name"] for x in seen.values()]
                    seen[key] = {"name": name if name not in taken else f"{name}-{ref[:8]}", "repo": repo, "ref": ref}
    return list(seen.values())


def git(*args, cwd):
    return subprocess.run([GIT, "-c", "core.autocrlf=false", *args], cwd=cwd, capture_output=True, text=True,
                          timeout=900)


def svn_tree(repo, rev, target):
    """Subversion over plain HTTP: the server lists a directory of one revision as a simple web page."""
    base = repo.replace("/svn/trunk/", f"/svn/!svn/rvr/{rev}/trunk/") + "/"
    def get(url):
        q = urllib.request.Request(url, headers={"User-Agent": "source-fetch"})
        return urllib.request.urlopen(q, timeout=120).read()
    with tarfile.open(target, "w:gz") as tar:
        todo = [""]
        while todo:
            d = todo.pop()
            for href in re.findall(r'<li><a href="([^"]+)"', get(base + d).decode("utf-8", "replace")):
                if href.startswith(("..", "http")):
                    continue
                if href.endswith("/"):
                    todo.append(d + html.unescape(href))
                else:
                    data = get(base + d + html.unescape(href))
                    info = tarfile.TarInfo("lame/" + urllib.request.unquote(d + href))
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))


def fetch(lib):
    target = OUT / "src" / f"{lib['name']}-{lib['ref'][:12]}.tar.gz"
    try:
        if not target.exists():
            part = target.with_suffix(".part")
            if "svn" in lib["repo"]:
                svn_tree(lib["repo"], lib["ref"], part)
            else:
                work = OUT / "git" / lib["name"]
                work.mkdir(parents=True, exist_ok=True)
                git("init", "-q", "--bare", ".", cwd=work)
                spec = lib["ref"] if re.fullmatch(r"[0-9a-f]{40}", lib["ref"]) else f"refs/tags/{lib['ref']}"
                r = git("fetch", "-q", "--depth", "1", "--no-tags", lib["repo"], spec, cwd=work)
                head = "FETCH_HEAD"
                if r.returncode:  # a server that refuses a single commit: take the whole history
                    r = git("fetch", "-q", lib["repo"], "+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*",
                            cwd=work)
                    head = lib["ref"]
                if r.returncode:
                    raise RuntimeError(r.stderr.strip()[-200:])
                a = git("archive", "--format=tar.gz", f"--prefix={lib['name']}/", "-o", str(part), head, cwd=work)
                if a.returncode:
                    raise RuntimeError(a.stderr.strip()[-200:])
            os.replace(part, target)
        lib["archive"], lib["bytes"] = target.name, target.stat().st_size
        found, copyleft = [], set()
        with tarfile.open(target) as tar:
            for m in tar:
                inner = m.name.split("/", 1)[-1]
                if (m.isfile() and inner.count("/") <= 1 and LICENCE.search(inner) and not SKIP_PATH.search(inner)
                        and m.size < 200_000 and not inner.endswith((".py", ".c", ".h", ".cmake", ".sh", ".json"))):
                    data = tar.extractfile(m).read()
                    safe = re.sub(r"[^A-Za-z0-9._-]", "_", inner)
                    dest = OUT / "licences" / lib["name"] / safe
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(data)
                    found.append(safe)
                    t = data.decode("utf-8", "replace").upper()
                    for word, tag in (("GNU LESSER GENERAL PUBLIC", "LGPL"), ("GNU LIBRARY GENERAL PUBLIC", "LGPL"),
                                      ("MOZILLA PUBLIC LICENSE", "MPL"), ("GNU GENERAL PUBLIC", "GPL")):
                        if word in t:
                            copyleft.add(tag)
        lib["licences"], lib["copyleft"] = sorted(found), sorted(copyleft)
    except Exception as e:  # report, go on with the others
        lib["error"] = f"{type(e).__name__}: {e}"[:220]
    return lib


def submodules(lib):
    """The extra repositories a library's build script pulls in, at the commits the library names."""
    work = OUT / "git" / lib["name"]
    if lib["name"] == "shaderc":
        deps = git("show", "FETCH_HEAD:DEPS", cwd=work).stdout
        return [{"name": f"shaderc-{k}", "repo": url,
                 "ref": re.search(rf"'{k}_revision':\s*'([0-9a-f]{{40}})'", deps).group(1)}
                for k, url in SHADERC_DEPS.items()]
    wanted = SUBMODULES.get(lib["name"])
    if not wanted:
        return []
    found = []
    for block in re.split(r"(?m)^\[submodule ", git("show", "FETCH_HEAD:.gitmodules", cwd=work).stdout):
        path, url = (re.search(rf"(?m)^\s*{k}\s*=\s*(\S+)", block) for k in ("path", "url"))
        if path and url and re.search(wanted, path.group(1)):
            address = url.group(1)
            if address.startswith("."):
                address = urllib.parse.urljoin(lib["repo"].rstrip("/") + "/", address)
            ref = git("ls-tree", "FETCH_HEAD", path.group(1), cwd=work).stdout.split()[2]
            found.append({"name": f"{lib['name']}-{path.group(1).split('/')[-1]}", "repo": address, "ref": ref})
    return found


def crates(lib):
    """The Rust packages named in a library's Cargo.lock."""
    with tarfile.open(OUT / "src" / lib["archive"]) as tar:
        member = next((m for m in tar if m.name.split("/", 1)[-1] == "Cargo.lock"), None)
        if member is None:
            raise SystemExit(f"{lib['name']}: no Cargo.lock")
        lock = tomllib.loads(tar.extractfile(member).read().decode("utf-8"))
    return {(p["name"], p["version"]) for p in lock["package"] if str(p.get("source", "")).startswith("registry")}


def crate(item):
    name, version = item
    target = OUT / "crates" / f"{name}-{version}.crate"
    if not target.exists():
        q = urllib.request.Request(f"https://static.crates.io/crates/{name}/{name}-{version}.crate",
                                   headers={"User-Agent": "source-fetch"})
        target.write_bytes(urllib.request.urlopen(q, timeout=120).read())
    texts, declared = [], ""
    with tarfile.open(target, "r:gz") as tar:
        for m in tar:
            inner = m.name.split("/", 1)[-1]
            if m.isfile() and inner == "Cargo.toml":
                data = tomllib.loads(tar.extractfile(m).read().decode("utf-8"))
                declared = data.get("package", {}).get("license", "")
            if m.isfile() and "/" not in inner and LICENCE.search(inner) and m.size < 200_000:
                texts.append(tar.extractfile(m).read().decode("utf-8", "replace").replace("\r\n", "\n"))
    return {"name": name, "version": version, "licence": declared, "texts": texts, "file": target.name}


(OUT / "src").mkdir(parents=True, exist_ok=True)
(OUT / "crates").mkdir(parents=True, exist_ok=True)
with concurrent.futures.ThreadPoolExecutor(8) as pool:
    result = list(pool.map(fetch, libraries()))
    extra = [s for lib in result if "error" not in lib for s in submodules(lib)]
    result += list(pool.map(fetch, extra))
    failed = [f"{x['name']}: {x['error']}" for x in result if "error" in x]
    if failed:
        raise SystemExit("\n".join(failed))
    wanted = sorted({c for lib in result if lib["name"] in ("rav1e", "librsvg") for c in crates(lib)})
    packages = list(pool.map(crate, wanted))

# ------------------------------------------------------------ licence texts for the program folder
dest = ROOT / "vendor" / "ffmpeg" / "licences"
shutil.rmtree(dest, ignore_errors=True)
for lib in result:
    folder = dest / lib["name"]
    folder.mkdir(parents=True)
    names = []
    for f in lib["licences"]:
        names.append(f if f.endswith(".txt") else f + ".txt")
        shutil.copyfile(OUT / "licences" / lib["name"] / f, folder / names[-1])
    if not names:  # the licence is the comment at the top of the headers
        with tarfile.open(OUT / "src" / lib["archive"]) as tar:
            head = next(m for m in tar if m.name.endswith("nvEncodeAPI.h"))
            text = tar.extractfile(head).read().decode("utf-8", "replace").replace("\r\n", "\n")
        names.append("LICENSE-from-header.txt")
        (folder / names[-1]).write_text(text[:text.index("*/") + 2] + "\n", encoding="utf-8", newline="\n")
    lib["licences"] = names
shared: dict[str, list[str]] = {}
for p in packages:
    for text in p["texts"] or [f"No licence file in the package. Declared licence: {p['licence']}"]:
        shared.setdefault(text.strip(), []).append(f"{p['name']} {p['version']} ({p['licence']})")
parts = sorted(f"{'=' * 78}\nUsed by: {', '.join(sorted(set(users)))}\n{'=' * 78}\n{text}\n"
               for text, users in shared.items())
(dest / "rust-packages.txt").write_text("Rust packages named by rav1e and librsvg, with their licence texts.\n\n"
                                        + "\n".join(parts), encoding="utf-8", newline="\n")

# ------------------------------------------------------------ the source archive for the release page
copyleft = [x for x in result if x["copyleft"]]
rust = [p for p in packages if re.search("MPL|LGPL", p["licence"] or "")]
tag = re.search(r"autobuild-[0-9-]+", (ROOT / "installer" / "ffmpeg_bundle.py").read_text(encoding="utf-8")).group(0)
archive = ROOT / "vendor" / "ffmpeg" / f"ffmpeg-library-sources-{tag}.tar"
builds = io.BytesIO()
with tarfile.open(fileobj=builds, mode="w:gz") as inner:
    inner.add(SCRIPTS.parent, arcname="FFmpeg-Builds-" + tag)
with tarfile.open(archive, "w") as tar:  # the members are compressed already
    for x in copyleft:
        tar.add(OUT / "src" / x["archive"], arcname="libraries/" + x["archive"])
    for p in rust:
        tar.add(OUT / "crates" / p["file"], arcname="rust-packages/" + p["file"])
    info = tarfile.TarInfo(f"FFmpeg-Builds-{tag}.tar.gz")
    info.size = len(builds.getvalue())
    builds.seek(0)
    tar.addfile(info, builds)
manifest = {"build": tag, "source_archive": archive.name,
            "libraries": [{k: x[k] for k in ("name", "repo", "ref", "licences", "copyleft")} for x in result],
            "rust_packages": [[p["name"], p["version"], p["licence"]] for p in packages]}
(ROOT / "installer" / "ffmpeg_libraries.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8",
                                                          newline="\n")
print("libraries", len(result), "| rust packages", len(packages), "| without own licence file:",
      sum(not p["texts"] for p in packages))
print("source archive", archive.name, archive.stat().st_size, "| holds", len(copyleft), "libraries and",
      len(rust), "rust packages")
print("licence folder MB", round(sum(f.stat().st_size for f in dest.rglob("*") if f.is_file()) / 1e6, 2))
print("sha256", hashlib.sha256(archive.read_bytes()).hexdigest().upper())
