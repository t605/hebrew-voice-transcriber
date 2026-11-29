"""Command line: python -m transcriber <file-or-folder> [--mode two-pass|call|hebrew|general] [--speakers 1|2|3|4|auto]
                                   [--names "John Doe"] [--highlight legal|clean] [--no-diarize]"""

import argparse
import sys

from .config import Settings
from .control import RunControl
from .util import list_audio


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="transcriber")
    ap.add_argument("source")
    ap.add_argument("--mode", default="two-pass", choices=["two-pass", "call", "hebrew", "general"],
                    help="two-pass = voice message; call = phone call (3 models, slow)")
    ap.add_argument("--general-model", default=Settings.general_model)
    ap.add_argument("--hebrew-model", default=Settings.hebrew_model)
    ap.add_argument("--no-diarize", action="store_true", help="2+ speakers but skip speaker separation")
    ap.add_argument("--speakers", default="1", choices=["1", "2", "3", "4", "auto"],
                    help="speakers in the recording; 1 = no separation, the single name labels the text")
    ap.add_argument("--names", default="", help="comma-separated speaker names")
    ap.add_argument("--highlight", default="legal", choices=["legal", "clean"])
    ap.add_argument("--glossary")
    ap.add_argument("--no-hostility", action="store_true", help="skip the separate hostility Excel file")
    ap.add_argument("--out", default=Settings().output_root)
    a = ap.parse_args(argv)

    from .pipeline import process_file
    s = Settings(mode=a.mode, general_model=a.general_model,
                 hebrew_model=a.hebrew_model, diarize=not a.no_diarize, glossary_path=a.glossary,
                 hostility=not a.no_hostility, highlight=a.highlight,
                 num_speakers=None if a.speakers == "auto" else int(a.speakers),
                 speaker_names=[n.strip() for n in a.names.split(",") if n.strip()],
                 output_root=a.out)
    files = list_audio(a.source)
    if not files:
        print("no audio files found", file=sys.stderr)
        return 1
    last = -1

    def progress(frac, label):
        nonlocal last
        pct = int(frac * 100)
        if pct // 5 != last // 5:
            print(f"  {pct:3d}%  {label}", flush=True)
            last = pct

    control = RunControl(on_progress=progress, on_log=lambda m: print(m, flush=True))
    for f in files:
        process_file(f, s, control)
    return 0


if __name__ == "__main__":
    sys.exit(main())
