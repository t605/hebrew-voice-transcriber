"""One recording in, one output folder out:

    <output_root>/<file name>_<first 8 hex of SHA-256>/
        run_log.json                fingerprint, file facts, settings, models, timings, output fingerprints
                                    (the record of an earlier run is kept as run_log_earlier*.json)
        pass_<name>_<model>.json    raw engine output per pass (checkpoint: reused when re-run)
        diarization_<speakers>.json speaker turns (checkpoint)
        transcript.json             merged transcript + flags (input for Word export; an earlier one is
                                    kept as transcript_with_names*.json or transcript_previous*.json)
        <file name>.docx
"""

import json
import os
import platform
import shutil
import threading
from datetime import datetime
from importlib import metadata
from pathlib import Path

from . import __version__
from .config import SAMPLE_RATE, Settings
from .control import Cancelled, RunControl
from .lexicon import Glossary
from .merge import (add_inaudible, assign_speakers, build_turns, fill_from_backup, merge_by_language,
                    uncovered_speech, words_from_pass)
from .compare import disagreements
from .flags import build_flags
from .model import Transcript
from .audio import READER_REVISION, decode, reader_name
from .util import (call_time_from_filename, fmt_ts, free_path, looks_like_playlist, safe_folder_name,
                   script_of, sha256_file)


def _versions() -> dict:
    out = {"tool": __version__, "python": platform.python_version(), "audio reader": reader_name()}
    for pkg in ("faster-whisper", "ctranslate2", "pyannote.audio", "torch", "python-docx"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            pass
    return out


def _write_json(path: Path, data) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)  # never leaves a half-written checkpoint


def _load_checkpoint(path: Path, sha: str, key: dict) -> dict | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if data.get("sha256") == sha and data.get("key") == key else None


def output_dir_for(src: Path, sha: str, output_root: str) -> Path:
    return Path(output_root) / f"{safe_folder_name(src.stem)}_{sha[:8]}"


def keep_named_transcript(path: Path) -> Path | None:
    """Before a re-run replaces transcript.json: keep a copy if a person had assigned speaker names."""
    try:
        data = path.read_bytes()
        if not json.loads(data.decode("utf-8")).get("speaker_names"):
            return None
    except (OSError, ValueError, AttributeError):
        return None
    kept = free_path(path.with_name("transcript_with_names.json"))
    kept.write_bytes(data)
    return kept


def keep_earlier_records(folder: Path, log) -> bytes | None:
    """Before a new run writes them: the earlier run's record and transcript stay in the folder.
    Returns the content of the earlier transcript, or None."""
    run = folder / "run_log.json"
    if run.is_file():
        shutil.copy2(run, free_path(folder / "run_log_earlier.json"))
    transcript = folder / "transcript.json"
    if not transcript.is_file():
        return None
    kept = keep_named_transcript(transcript)
    if kept:
        log(f"The earlier transcript with speaker names is kept as {kept.name}")
    else:
        shutil.copy2(transcript, free_path(folder / "transcript_previous.json"))
    return transcript.read_bytes()


SINGLE_SPEAKER = "SPEAKER_00"


def build_transcript(meta: dict, passes: list[dict], diar: dict | None, regions, settings: Settings,
                     glossary: Glossary) -> Transcript:
    main = passes[0]
    by_name = {p["pass"]: p for p in passes[1:]}
    backup, general = by_name.get("backup"), by_name.get("general")
    if backup:                                   # phone-call mode: recover speech the main model skipped
        main = fill_from_backup(main, backup, settings.fill_min_words, settings.fill_near_s)
        meta["backup_filled_s"] = main["backup_seconds"]
    if general and main["pass"] == "hebrew":
        main = merge_by_language(main, general)
        meta["foreign_from_general_s"] = main["foreign_seconds"]
    words = words_from_pass(main)
    full = [tuple(t) for t in diar["turns"]] if diar else []
    exclusive = [tuple(t) for t in diar["exclusive"]] if diar else []
    if settings.single_speaker:
        # the user said the recording has one speaker: nothing to separate, nothing to guess
        for w in words:
            w.speaker = SINGLE_SPEAKER
    elif diar:
        assign_speakers(words, exclusive, full)
    turns = build_turns(words, settings.turn_gap_s, [script_of(s["text"]) for s in main["segments"]])
    turns = add_inaudible(turns, uncovered_speech(regions, words, settings.inaudible_min_s), exclusive or full)
    names = {}
    if settings.single_speaker:
        for t in turns:
            t.speaker = SINGLE_SPEAKER
        if len(settings.speaker_names) == 1:
            names = {SINGLE_SPEAKER: settings.speaker_names[0]}
            meta["speaker_names_source"] = "settings"
    dis, check = [], None
    check_pass = backup or (passes[1] if len(passes) > 1 else None)   # calls: compare the two Hebrew models
    if check_pass:
        check = words_from_pass(check_pass)
        dis = disagreements(turns, check, check_pass["options"]["language"])
    flags = build_flags(turns, main, dis, glossary, settings, diarized=diar is not None and not settings.single_speaker,
                        cross_checked=len(passes) > 1, check_words=check, regions=regions)
    return Transcript(meta=meta, turns=turns, flags=flags, speaker_names=names)


def hostility_path(transcript: Transcript, folder: Path) -> Path:
    return Path(folder) / f"{safe_folder_name(Path(transcript.meta['source_file']).stem)}_hostility.xlsx"


def export_hostility(transcript: Transcript, folder: Path, lexicon_path: str | None, log=print) -> dict | None:
    """Separate hostility Excel file. A problem here is reported but never fails the transcription."""
    from .hostility import DEFAULT_LEXICON, LexiconError, analyse, load_lexicon
    from .hostility_xlsx import HostilityFileError, write
    lex_file = Path(lexicon_path) if lexicon_path else DEFAULT_LEXICON
    try:
        lexicon = load_lexicon(lex_file)
        info = {"lexicon_file": lex_file.name, "lexicon_sha256": sha256_file(lex_file)}
        path = hostility_path(transcript, folder)
        counts = write(path, transcript, analyse(transcript, lexicon), info)
    except (LexiconError, HostilityFileError, OSError) as e:
        log(f"Hostility analysis not written: {e}")
        return None
    log(f"Hostility analysis: {path.name} (threat {counts['threat']}, insult {counts['insult']}, "
        f"pressure {counts['pressure']} turns)")
    if counts["previous_unreadable"]:
        log("NOTE: the earlier hostility Excel could not be read, so no manual entries were copied from it. "
            "It is kept in this folder under another name ('unreadable' or 'previous version').")
    if counts["not_carried"]:
        log(f"NOTE: {counts['not_carried']} manual entries belong to lines that changed and were not copied. "
            "They are still in the earlier file whose name includes 'previous version'.")
    return {"file": path.name, **counts, **info}


def process_file(src: str | Path, settings: Settings, control: RunControl) -> Path:
    src = Path(src)
    started = datetime.now()
    control.log(f"File: {src.name}")
    if looks_like_playlist(src):
        raise ValueError(f"{src.name} is a playlist (a list of other files), not a recording.")
    stat = src.stat()
    sha = sha256_file(src)
    control.log(f"SHA-256: {sha}")
    out = output_dir_for(src, sha, settings.output_root)
    out.mkdir(parents=True, exist_ok=True)

    call_time = call_time_from_filename(src)
    meta = {
        "source_file": src.name, "source_path": str(src), "sha256": sha, "size_bytes": stat.st_size,
        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
        "call_time_from_filename": call_time.isoformat(timespec="seconds") if call_time else None,
        "settings": settings.to_dict(), "versions": _versions(), "started": started.isoformat(timespec="seconds"),
    }
    earlier = keep_earlier_records(out, control.log)
    _write_json(out / "run_log.json", {**meta, "status": "running"})
    control.record = out / "run_log.json"
    try:
        _run(src, out, meta, started, settings, control, earlier)
    except BaseException as e:
        # the record never stays at "running" after the run has ended
        ended = {"status": "stopped"} if isinstance(e, Cancelled) else \
            {"status": "failed", "error": f"{type(e).__name__}: {e}"}
        try:
            _write_json(out / "run_log.json",
                        {**meta, **ended, "finished": datetime.now().isoformat(timespec="seconds")})
        except OSError:
            pass
        raise
    return out


def warning_advice(code: str, read: str) -> str:
    if code == "streams":
        return ("Listen to the other tracks in a media player: speech that is only there is missing from the "
                "transcript.")
    return f"Length of the sound that was read: {read}. Compare it with the length your media player shows."


def _run(src: Path, out: Path, meta: dict, started: datetime, settings: Settings, control: RunControl,
         earlier: bytes | None) -> None:
    from . import asr, diarize

    sha = meta["sha256"]
    warnings: list[dict] = []
    audio = decode(src, SAMPLE_RATE, warnings=warnings)  # decoded copy in memory; original untouched
    meta["duration_s"] = round(len(audio) / SAMPLE_RATE, 2)
    meta["audio_warnings"] = warnings
    for w in warnings:
        control.log(f"WARNING: {w['text']} {warning_advice(w['code'], fmt_ts(meta['duration_s']))}")
    regions = asr.speech_regions(audio)

    specs = settings.passes()
    n_steps = len(specs) + (1 if settings.runs_diarization else 0)
    step = 1.0 / n_steps
    passes, reused = [], []
    for i, spec in enumerate(specs):
        key = {"model": spec.model, "options": asr.transcribe_options(spec, settings), "reader": READER_REVISION}
        # one file per model, so switching the recording type never overwrites a finished pass
        path = out / f"pass_{spec.name}_{safe_folder_name(spec.model)}.json"
        cached = _load_checkpoint(path, sha, key)
        reused.append(bool(cached))
        if cached:
            control.log(f"Pass '{spec.name}': reusing saved result")
            passes.append(cached)
            continue
        control.log(f"Pass '{spec.name}' ({spec.model}, language={spec.language or 'auto'})")
        result = asr.run_pass(audio, spec, settings, control, (i * step, (i + 1) * step))
        result.update(sha256=sha, key=key, versions=meta["versions"])
        _write_json(path, result)
        control.log(f"Pass '{spec.name}' done in {result['seconds']:.0f}s")
        passes.append(result)

    diar, diar_reused = None, False
    if settings.runs_diarization:
        key = {"num_speakers": settings.num_speakers, "reader": READER_REVISION}
        path = out / f"diarization_{settings.num_speakers or 'auto'}.json"
        diar = _load_checkpoint(path, sha, key)
        diar_reused = bool(diar)
        if diar:
            control.log("Speakers: reusing saved result")
        else:
            asr.unload_models()
            diar = diarize.run(audio, settings.num_speakers, control, (1 - step, 1.0))
            diar.update(sha256=sha, key=key, versions=meta["versions"])
            _write_json(path, diar)
            control.log(f"Speakers done in {diar['seconds']:.0f}s")

    # which software and which model version made each part (a reused part may be older than this run)
    meta["passes"] = [{**{k: p[k] for k in ("pass", "model", "repo", "options", "seconds")},
                       "revision": p.get("revision", ""), "versions": p.get("versions"), "reused": old}
                      for p, old in zip(passes, reused)]
    meta["diarization"] = {"model": diar["model"], "seconds": diar["seconds"], "revision": diar.get("revision", ""),
                           "versions": diar.get("versions"), "reused": diar_reused} if diar else None
    meta["num_speakers"] = settings.num_speakers
    glossary = Glossary.load(settings.glossary_path)
    meta["glossary_terms"] = len(glossary)
    transcript = build_transcript(meta, passes, diar, regions, settings, glossary)
    sha_after = sha256_file(src)
    meta["source_changed"] = sha_after != sha
    if meta["source_changed"]:
        control.log("WARNING: the source file changed while it was being processed!")
    target = out / "transcript.json"
    # names given in the export window while this run was working are kept too
    if target.is_file() and target.read_bytes() != earlier and (kept := keep_named_transcript(target)):
        control.log(f"The earlier transcript with speaker names is kept as {kept.name}")
    _write_json(target, transcript.to_dict())

    from .export_docx import export
    docx_path = export(transcript, out / f"{safe_folder_name(src.stem)}.docx", highlight=settings.highlight)
    hostility = None
    if settings.hostility:
        hostility = export_hostility(transcript, out, settings.hostility_lexicon, control.log)
    made = ["transcript.json", docx_path.name] + ([hostility["file"]] if hostility else [])
    finished = datetime.now()
    _write_json(out / "run_log.json", {**meta, "status": "done", "sha256_after": sha_after,
                                       "finished": finished.isoformat(timespec="seconds"),
                                       "wall_seconds": round((finished - started).total_seconds(), 1),
                                       "flags": len(transcript.flags), "docx": docx_path.name,
                                       "hostility": hostility,
                                       "outputs": {name: sha256_file(out / name) for name in made}})
    control.progress(1.0, "done")
    control.log(f"Done: {docx_path}")
