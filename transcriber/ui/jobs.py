"""The two jobs that run in the worker thread. They never touch widgets: they post tuples that the
window reads from a queue. Every job ends with exactly one ("end", State) message."""

import json
import traceback
from pathlib import Path

from ..control import Cancelled
from .logic import State, friendly_error, is_gated_error, keep_awake


def _load_process():
    from ..pipeline import process_file
    return process_file


def _problems(folder, settings) -> list[str]:
    """Things that went wrong inside a run that still returned a result: never shown as success."""
    try:
        run = json.loads((Path(folder) / "run_log.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    found = []
    if getattr(settings, "hostility", False) and run.get("hostility") is None:
        found.append("the hostility Excel file was not written (see the message above).")
    if run.get("sha256") != run.get("sha256_after"):
        found.append("the recording changed while it was being processed.")
    return found


def transcribe(files: list[Path], settings, control, post, process=None) -> None:
    end = State.FINISHED_ERRORS
    try:
        keep_awake(True)
        process = process or _load_process()
        failed = False
        for n, f in enumerate(files, 1):
            control.checkpoint()  # Stop or Pause pressed between two recordings
            post(("file", n, len(files), f.name))
            control.log(f"===== {n}/{len(files)} =====")
            try:
                out = process(f, settings, control)
                post(("output", out))
                for problem in _problems(out, settings):
                    failed = True
                    control.log(f"ERROR in {f.name}: {problem}")
            except Cancelled:
                raise
            except Exception as e:
                failed = True
                control.log(f"ERROR in {f.name}: {e}")
                control.log(traceback.format_exc())
        end = State.FINISHED_ERRORS if failed else State.FINISHED
    except Cancelled:
        control.log("Stopped by user. Finished passes are saved and will be reused next time.")
        end = State.STOPPED
    except Exception as e:
        control.log(f"ERROR: {e}")
        control.log(traceback.format_exc())
    finally:
        keep_awake(False)
        post(("end", end))


def export_files(transcript, folder: Path, highlight: str, hostility: bool, post) -> None:
    """Writes the Word file with names and the hostility Excel (a long recording takes a minute or more).
    Ends with exactly one ("exported", folder, Word file or None, (title, text) of a problem or None)."""
    out = problem = None

    def log(text: str) -> None:
        post(("log", text))

    try:
        from ..export_docx import export
        from ..pipeline import export_hostility, hostility_path
        from ..util import safe_folder_name
        name = safe_folder_name(Path(transcript.meta["source_file"]).stem)
        out = export(transcript, folder / f"{name}_names.docx", highlight=highlight)
        log(f"Exported: {out}")
        # an Excel file that already exists is written again too, so it never keeps old names
        if hostility or hostility_path(transcript, folder).is_file():
            result = export_hostility(transcript, folder, None, log)
            if result is None:
                problem = ("Hostility file not written", "The Word file was written, but the hostility Excel "
                           "file was not, so an older Excel file may still show the old names.\nThe Activity "
                           "Log says why. Fix that and export again.")
            elif result.get("previous_unreadable"):
                problem = ("Some notes were not copied", "The earlier hostility Excel could not be read, so "
                           "no manual entries were copied from it.\nIt is still in this folder under another "
                           "name ('unreadable' or 'previous version').")
            elif result.get("not_carried"):
                problem = ("Some notes were not copied", f"{result['not_carried']} of your manual entries in "
                           "the hostility Excel belong to lines that changed.\nThey are still in the file "
                           "whose name includes 'previous version'.")
    except Exception as e:
        log(traceback.format_exc())
        if out:
            problem = ("Hostility file not written", "The Word file was written, but the hostility Excel "
                       f"file was not.\n\n{friendly_error(e)}")
        else:
            problem = ("Export failed", friendly_error(e))
    finally:
        post(("exported", folder, out, problem))


def download_models(repos: list[str], token: str | None, log, post, fetch=None) -> None:
    failed = True

    def say(text: str) -> None:  # the token is never written anywhere, even inside an error text
        log(text.replace(token, "<token>") if token else text)

    try:
        keep_awake(True)
        if fetch is None:
            from ..modelstore import download as fetch
        failed = False
        for n, repo in enumerate(repos, 1):
            post(("download", repo, n, len(repos)))
            try:
                fetch(repo, token=token, log=say)
                say(f"OK: {repo}")
            except Exception as e:
                failed = True
                if is_gated_error(e):
                    say(f"Access to {repo} is not granted yet: accept its terms on Hugging Face "
                        f"(https://huggingface.co/{repo}) with the account that made the token, then "
                        "press 'Download Models' again.")
                    post(("gated", repo))
                elif "401" in str(e) or "invalid user token" in str(e).lower():
                    say(f"Hugging Face did not accept the token for {repo}. Copy the whole token again "
                        "(it starts with hf_) and press 'Download Models'.")
                    say(f"Details: {e}")
                else:
                    say(f"Download failed for {repo}: {e}")
    except Exception as e:
        failed = True
        say(f"Download failed: {e}")
    finally:
        keep_awake(False)
        post(("end", State.DOWNLOAD_FAILED if failed else State.DOWNLOADED))
