"""Defects found by the release test of 2026-11-30 (engine, audio, record keeping)."""

import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from transcriber import audio, merge, pipeline
from transcriber.config import DIARIZATION_MODEL, Settings
from transcriber.control import Cancelled, RunControl

from helpers import pass_result, seg
from test_audio_reader import RealReader, tone


class Temp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)


def texts(result):
    return [w["text"].strip() for s in result["segments"] for w in s["words"]]


class HebrewWordsAreNeverDroppedTests(unittest.TestCase):
    """H1: a long Hebrew segment around a short Russian passage lost all its words."""

    def merged(self, hebrew, general):
        return merge.merge_by_language(pass_result(hebrew), pass_result(general, "general", None))

    def test_words_outside_the_foreign_passage_stay(self):
        hebrew = [seg(0.0, [(f"מילה{i}", 1.0, .9) for i in range(20)])]
        russian = [seg(9.0, [("Да", .5, .9), ("конечно", .5, .9)])]  # 9.0 - 10.0 s, around the midpoint
        out = self.merged(hebrew, russian)
        found = texts(out)
        for i in [*range(0, 9), *range(10, 20)]:
            self.assertIn(f"מילה{i}", found)
        self.assertNotIn("מילה9", found)  # spoken inside the Russian passage: taken from the general model
        self.assertIn("конечно", found)
        for s in out["segments"]:  # text and words of a cut segment still agree
            self.assertEqual(s["text"], "".join(w["text"] for w in s["words"]))
            self.assertEqual((s["start"], s["end"]), (s["words"][0]["start"], s["words"][-1]["end"]))

    def test_a_long_general_segment_only_covers_where_it_has_words(self):
        hebrew = [seg(0.0, [("שלום", .5, .9)]), seg(10.0, [("תודה", .5, .9)])]
        russian = seg(20.0, [("Привет", .5, .9)])
        russian["start"] = 0.0  # engine segment times reach far beyond the words
        out = self.merged(hebrew, [russian])
        self.assertEqual([w.text.strip() for w in merge.words_from_pass(out)], ["שלום", "תודה", "Привет"])

    def test_a_hebrew_word_between_two_foreign_sentences_stays(self):
        hebrew = [seg(5.2, [("לא", .3, .9)])]
        general = [seg(4.0, [("Ты", .5, .9), ("придёшь", .5, .9)]),          # 4.0 - 5.0
                   seg(5.2, [("לא", .3, .9)]),                                # the general model: Hebrew
                   seg(5.9, [("Почему", .5, .9), ("нет", .5, .9)])]
        self.assertIn("לא", texts(self.merged(hebrew, general)))

    def test_a_hebrew_segment_without_word_times_is_kept(self):
        bare = {"start": 0.0, "end": 20.0, "text": " שלום", "words": []}
        out = self.merged([bare], [seg(9.0, [("Привет", 1.0, .9)])])
        self.assertIn(" שלום", [s["text"] for s in out["segments"]])


class ForeignRuleTests(unittest.TestCase):
    """H2: a short Hebrew sentence with a long English word counted as English."""

    def test_hebrew_with_english_terms_stays_hebrew(self):
        self.assertFalse(merge.is_foreign("זה PowerShell Administrator"))
        self.assertFalse(merge.is_foreign("תפתח את Configuration"))

    def test_one_latin_word_with_a_number_stays_hebrew(self):
        self.assertFalse(merge.is_foreign("4K 100"))

    def test_real_english_and_russian_are_still_foreign(self):
        self.assertTrue(merge.is_foreign("please call me tomorrow"))
        self.assertTrue(merge.is_foreign("Я тебе перезвоню"))


class MergeSecondRoundTests(unittest.TestCase):
    """Second release test, 2026-11-30: N-H2, N-H3, N-H4, N-M1, N-M2, N-M3."""

    def test_a_long_russian_word_does_not_take_over_a_hebrew_sentence(self):
        self.assertFalse(merge.is_foreign("לא זה לא Здравствуйте"))
        self.assertTrue(merge.is_foreign("Я тебе перезвоню ב"))

    def test_one_hebrew_letter_does_not_hide_an_english_sentence(self):
        self.assertTrue(merge.is_foreign("please call me tomorrow ב"))
        self.assertFalse(merge.is_foreign("זה PowerShell Administrator Configuration"))

    def test_left_out_hebrew_words_are_shown_beside_the_flag_never_in_the_text(self):
        hebrew = pass_result([seg(5.0, [("אאא", .4, .9), ("בבב", .4, .9)])])
        general = pass_result([seg(5.0, [("Ты", .4, .9), ("придёшь", .4, .9)])], "general", None)
        diar = None
        tr = pipeline.build_transcript({"source_file": "a.ogg", "sha256": "0" * 64}, [hebrew, general], diar,
                                       [(5.0, 5.8)], Settings(), merge_glossary())
        self.assertEqual(" ".join(t.text for t in tr.turns), "Ты придёшь")
        flag = next(f for f in tr.flags if f.kind == "foreign")
        self.assertIn("אאא", flag.alternative)
        self.assertIn("בבב", flag.alternative)

    def test_a_number_written_in_two_pieces_is_kept_whole(self):
        def number(start):
            s = seg(start, [("3", .3, .9), ("x", .3, .9)])
            s["words"][1]["text"] = ",000"
            s["text"] = " 3,000"
            return s
        hebrew = pass_result([number(4.8)])                                   # ",000" lies in the Russian words
        general = pass_result([seg(5.1, [("Да", .5, .9)])], "general", None)
        out = merge.merge_by_language(hebrew, general)
        self.assertIn(" 3,000", [s["text"] for s in out["segments"]])
        main = pass_result([seg(4.0, [("כן", .4, .9)])])
        backup = pass_result([seg(4.0, [("כן", .4, .9)]), number(5.2)], "backup")
        filled = merge.fill_from_backup(main, backup, min_words=2, near_s=1.0)
        text = "".join(s["text"] for s in filled["segments"])
        self.assertNotIn("כן,000", text.replace(" ", ""))

    def test_one_written_number_has_one_speaker(self):
        words = merge.words_from_pass(pass_result([seg(0.0, [("3", .5, .9), ("x", .5, .9)])]))
        words[1].text = ",000"
        merge.assign_speakers(words, [(0.0, 0.5, "A"), (0.5, 1.0, "B")], [(0.0, 0.5, "A"), (0.5, 1.0, "B")])
        self.assertEqual([w.speaker for w in words], ["A", "A"])
        self.assertTrue(words[1].overlap)


def merge_glossary():
    from transcriber.lexicon import Glossary
    return Glossary()


class ReaderCommandTests(Temp):
    def command(self, name):
        command = audio.ffmpeg_command(Path("ffmpeg.exe"), self.dir / name, 16000)
        return command[:command.index("-i")], command[command.index("-i"):]

    def test_only_real_audio_containers_are_accepted(self):
        """H9: a DASH text file named like a recording made FFmpeg read another file."""
        before, _ = self.command("call.m4a")
        allowed = before[before.index("-format_whitelist") + 1].split(",")
        self.assertTrue({"mov", "ogg", "mp3", "wav", "aac", "flac", "amr"} <= set(allowed))
        self.assertFalse({"dash", "hls", "concat", "image2"} & set(allowed))
        self.assertEqual(before[before.index("-err_detect") + 1], "crccheck")

    def test_gaps_in_the_time_stamps_are_filled_with_silence(self):
        """H3."""
        _, after = self.command("call.m4a")
        chain = after[after.index("-af") + 1]
        self.assertTrue(chain.startswith("asetpts=") and chain.endswith(",aresample=async=1"))  # no first_pts
        _, after = self.command("old.amr")
        self.assertNotIn("-af", after)


def ogg_page(serial, number, payload=b"x" * 10, flags=0):
    return (b"OggS\x00" + bytes([flags]) + bytes(8) + serial.to_bytes(4, "little")
            + number.to_bytes(4, "little") + bytes(4) + bytes([1, len(payload)]) + payload)


class OggPageTests(Temp):
    """H7: a cut or holed voice message was transcribed partly with no message."""

    def check(self, data):
        p = self.dir / "a.ogg"
        p.write_bytes(data)
        return audio.ogg_problem(p)

    def test_a_whole_file_without_an_end_mark_is_fine(self):
        # WhatsApp voice messages do not set the end-of-stream mark
        self.assertIsNone(self.check(ogg_page(7, 0, flags=2) + ogg_page(7, 1) + ogg_page(7, 2)))

    def test_cut_inside_a_page(self):
        self.assertIn("ends in the middle", self.check(ogg_page(7, 0) + ogg_page(7, 1)[:-3]))

    def test_missing_page(self):
        self.assertIn("missing", self.check(ogg_page(7, 0) + ogg_page(7, 2)))

    def test_damaged_bytes_between_pages(self):
        self.assertIn("damaged", self.check(ogg_page(7, 0) + bytes(50) + ogg_page(7, 1)))

    def test_joined_recordings(self):
        self.assertIn("more than one", self.check(ogg_page(7, 0) + ogg_page(7, 1) + ogg_page(9, 0)))

    def test_empty_padding_after_the_last_page_is_fine(self):
        self.assertIsNone(self.check(ogg_page(7, 0) + ogg_page(7, 1) + bytes(64)))

    def test_another_kind_of_file_is_not_judged(self):
        self.assertIsNone(self.check(b"RIFF" + bytes(100)))


class DamagedAudioTests(RealReader):
    """H3, H7, H8, H9 with the real FFmpeg."""

    def read(self, path):
        found = []
        with mock.patch.object(audio, "ffmpeg_exe", return_value=self.exe):
            samples = audio.decode(path, warnings=found)
        return len(samples) / 16000, [w["code"] for w in found]

    def long(self, name, *options):
        tone(self.dir / "long.wav", rate=48000, seconds=8)
        import subprocess
        subprocess.run([str(self.exe), "-v", "error", "-nostdin", "-i", str(self.dir / "long.wav"), *options,
                        str(self.dir / name)], check=True, capture_output=True)
        return self.dir / name

    def test_healthy_recordings_give_no_warning(self):
        for name, options in {"v.ogg": ("-c:a", "libopus"), "c.m4a": ("-c:a", "aac"), "a.mp3": ("-c:a", "libmp3lame"),
                              "a.flac": (), "a.wav": (), "a.aac": ("-c:a", "aac"),
                              "a.amr": ("-c:a", "libopencore_amrnb", "-ar", "8000", "-ac", "1")}.items():
            with self.subTest(name):
                self.assertEqual(self.read(self.long(name, *options))[1], [])

    def test_a_gap_keeps_later_times_right(self):
        for name, codec in (("gap.m4a", "aac"), ("gap.ogg", "libopus")):
            with self.subTest(name):
                path = self.long(name, "-af", "asetpts='PTS+gt(T,2)*3/TB'", "-c:a", codec)
                self.assertAlmostEqual(self.read(path)[0], 11.0, delta=0.2)

    def test_cut_and_holed_files_are_reported(self):
        for name, options in {"v.ogg": ("-c:a", "libopus"), "c.m4a": ("-c:a", "aac"), "a.mp3": ("-c:a", "libmp3lame"),
                              "a.flac": ()}.items():
            data = self.long(name, *options).read_bytes()
            mid, eighth = len(data) // 2, len(data) // 8
            cases = {"holed": data[:mid] + bytes(eighth) + data[mid + eighth:]}
            if name != "c.m4a":  # a cut m4a cannot be opened at all: that is already an error
                cases["cut"] = data[:mid]
            for case, broken in cases.items():
                with self.subTest(f"{case} {name}"):
                    path = self.dir / f"{case}_{name}"
                    path.write_bytes(broken)
                    self.assertTrue(self.read(path)[1], "no warning")

    def test_a_video_longer_than_its_sound_is_not_called_damaged(self):
        tone(self.dir / "short.wav", rate=48000, seconds=3)
        import subprocess
        subprocess.run([str(self.exe), "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=s=64x64:d=8", "-i",
                        str(self.dir / "short.wav"), "-c:v", "mpeg4", "-c:a", "aac", str(self.dir / "v.mp4")],
                       check=True, capture_output=True)
        self.assertEqual(self.read(self.dir / "v.mp4")[1], [])

    def test_aiff_can_still_be_read(self):
        self.assertEqual(self.read(self.long("a.aiff"))[1], [])

    def test_time_stamps_that_step_back_cut_nothing(self):
        """N-H1: in a joined file the gap filter dropped the sound whose time stamps started again."""
        for name, options in (("a.flac", ()), ("a.mka", ("-c:a", "libopus"))):
            with self.subTest(name):
                part = self.long(name, *options)
                if name.endswith(".flac"):
                    joined = self.dir / "joined.flac"
                    joined.write_bytes(part.read_bytes() * 2)
                else:
                    import subprocess
                    listing = self.dir / "list.txt"
                    listing.write_text(f"file '{part.name}'\nfile '{part.name}'\n", encoding="utf-8")
                    joined = self.dir / "joined.mka"
                    # the second part keeps its own time stamps, which start again at zero
                    subprocess.run([str(self.exe), "-v", "error", "-nostdin", "-i", str(part), "-i", str(part),
                                    "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[a0];"
                                    "[a0]asetpts='if(gte(T,8),PTS-8/TB,PTS)'[a]", "-map", "[a]", "-c:a",
                                    "libopus", str(joined)], check=True, capture_output=True)
                seconds, codes = self.read(joined)
                self.assertGreater(seconds, 15.8)
                if name.endswith(".flac"):
                    self.assertTrue(codes, "no warning for a joined file")

    def test_a_second_sound_track_is_reported(self):
        path = self.long("two.m4a", "-i", str(self.dir / "long.wav"), "-map", "0:a", "-map", "1:a", "-c:a", "aac")
        self.assertIn("streams", self.read(path)[1])

    def test_a_manifest_named_like_a_recording_is_refused(self):
        self.long("other.m4a", "-c:a", "aac")
        (self.dir / "call.m4a").write_text(
            '<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" '
            'mediaPresentationDuration="PT8S" profiles="urn:mpeg:dash:profile:isoff-on-demand:2011"><Period>'
            '<AdaptationSet mimeType="audio/mp4"><Representation id="1" bandwidth="1000"><BaseURL>other.m4a'
            '</BaseURL></Representation></AdaptationSet></Period></MPD>', encoding="utf-8")
        with mock.patch.object(audio, "ffmpeg_exe", return_value=self.exe):
            with self.assertRaisesRegex(RuntimeError, "call.m4a"):
                audio.decode(self.dir / "call.m4a")


class ProcessFileTests(Temp):
    """The whole run of one recording with a stand-in engine (M35): H11, H12, M1, M2, M24, M25, M47."""

    def setUp(self):
        super().setUp()
        self.src = self.dir / "a.ogg"
        self.src.write_bytes(b"not really audio")
        self.ran = []
        self.warnings = []
        self.unloaded = 0
        self.fail = None

        def run_pass(samples, spec, settings, control, span):
            if self.fail:
                raise self.fail
            self.ran.append((spec.name, spec.model))
            out = pass_result([seg(0.0, [("שלום", .5, .9)])], spec.name, spec.language)
            out.update(model=spec.model, revision="abc123")
            return out

        def unload():
            self.unloaded += 1

        asr = types.ModuleType("transcriber.asr")
        asr.run_pass, asr.unload_models = run_pass, unload
        asr.speech_regions = lambda samples: [(0.0, 0.5)]
        asr.transcribe_options = lambda spec, settings: {"language": spec.language}
        diarize = types.ModuleType("transcriber.diarize")

        def separate(samples, n, control, span):
            self.ran.append(("speakers", n))
            return {"model": DIARIZATION_MODEL, "seconds": 0, "turns": [[0, 1, "SPEAKER_00"]],
                    "exclusive": [[0, 1, "SPEAKER_00"]]}
        diarize.run = separate

        def decode(source, rate=16000, warnings=None):
            if warnings is not None:
                warnings.extend(self.warnings)
            return np.zeros(16000, dtype=np.float32)

        import transcriber
        for target, name, value in ((sys.modules, "transcriber.asr", asr), (sys.modules, "transcriber.diarize", diarize)):
            patcher = mock.patch.dict(target, {name: value})
            patcher.start()
            self.addCleanup(patcher.stop)
        for name, value in (("asr", asr), ("diarize", diarize)):
            patcher = mock.patch.object(transcriber, name, value, create=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(pipeline, "decode", decode)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_file(self, **kw):
        settings = Settings(output_root=str(self.dir / "out"), hostility=False, **kw)
        self.log = []
        return pipeline.process_file(self.src, settings, RunControl(on_log=self.log.append))

    def run_log(self, folder):
        return json.loads((folder / "run_log.json").read_text(encoding="utf-8"))

    def test_a_finished_pass_is_not_redone_after_switching_the_recording_type(self):
        self.run_file(mode="two-pass")
        self.run_file(mode="call")
        self.ran.clear()
        self.run_file(mode="two-pass")
        self.assertEqual(self.ran, [])

    def test_each_speaker_count_keeps_its_own_separation(self):
        self.run_file(num_speakers=2)
        self.run_file(num_speakers=3)
        self.ran.clear()
        self.run_file(num_speakers=2)
        self.assertEqual(self.ran, [])

    def test_earlier_records_are_kept(self):
        folder = self.run_file()
        first_log = (folder / "run_log.json").read_bytes()
        first_transcript = (folder / "transcript.json").read_bytes()
        self.run_file(mode="hebrew")
        self.assertIn(first_log, [p.read_bytes() for p in folder.glob("run_log_earlier*.json")])
        self.assertIn(first_transcript, [p.read_bytes() for p in folder.glob("transcript_previous*.json")])

    def test_a_stopped_or_failed_run_says_so(self):
        folder = self.run_file()
        for error, status in ((Cancelled(), "stopped"), (ValueError("boom"), "failed")):
            for p in folder.glob("pass_*.json"):
                p.unlink()
            self.fail = error
            with self.assertRaises(type(error)):
                self.run_file()
            self.assertEqual(self.run_log(folder)["status"], status)
        self.assertIn("boom", self.run_log(folder)["error"])

    def test_the_record_names_versions_revision_and_output_fingerprints(self):
        folder = self.run_file()
        first = self.run_log(folder)
        self.assertEqual(first["passes"][0]["revision"], "abc123")
        self.assertFalse(first["passes"][0]["reused"])
        docx = first["docx"]
        from transcriber.util import sha256_file
        self.assertEqual(first["outputs"][docx], sha256_file(folder / docx))
        self.assertIn("transcript.json", first["outputs"])
        checkpoint = next(folder.glob("pass_hebrew*.json"))
        data = json.loads(checkpoint.read_text(encoding="utf-8"))
        data["versions"] = {"tool": "older"}
        checkpoint.write_text(json.dumps(data), encoding="utf-8")
        second = self.run_log(self.run_file())
        self.assertTrue(second["passes"][0]["reused"])
        self.assertEqual(second["passes"][0]["versions"], {"tool": "older"})

    def test_audio_warnings_reach_the_log_the_record_and_the_word_file(self):
        self.warnings = [{"code": "damaged", "text": "The audio reader reported errors."}]
        folder = self.run_file()
        run = self.run_log(folder)
        self.assertEqual(run["audio_warnings"], self.warnings)
        self.assertTrue(any("WARNING" in line and "reported errors" in line for line in self.log))
        from docx import Document
        from transcriber.export_docx import WARNING_HE
        text = "\n".join(p.text for p in Document(str(folder / run["docx"])).paragraphs)
        self.assertIn(WARNING_HE["damaged"], text)
        from transcriber.ui.jobs import _problems
        self.assertTrue(any("damaged" in p for p in _problems(folder, Settings(hostility=False))))

    def test_a_source_that_changed_is_said_in_the_word_file(self):
        from transcriber.util import sha256_file
        answers = [sha256_file(self.src), "0" * 64]

        def fingerprint(path, *a):
            return answers.pop(0) if Path(path) == self.src else sha256_file(path)
        with mock.patch.object(pipeline, "sha256_file", fingerprint):
            folder = self.run_file()
        from docx import Document
        from transcriber.export_docx import WARNING_HE
        run = self.run_log(folder)
        text = "\n".join(p.text for p in Document(str(folder / run["docx"])).paragraphs)
        self.assertIn(WARNING_HE["source_changed"], text)
        self.assertNotEqual(run["sha256"], run["sha256_after"])

    def test_names_added_while_a_new_run_was_working_are_kept(self):
        folder = self.run_file()
        import transcriber
        engine = transcriber.asr.run_pass

        def named_meanwhile(samples, spec, settings, control, span):
            data = json.loads((folder / "transcript.json").read_text(encoding="utf-8"))
            data["speaker_names"] = {"SPEAKER_00": "Jane Doe"}  # "Export Word with Names" during the run
            (folder / "transcript.json").write_text(json.dumps(data), encoding="utf-8")
            return engine(samples, spec, settings, control, span)
        with mock.patch.object(transcriber.asr, "run_pass", named_meanwhile):
            self.ran.clear()
            self.run_file(mode="call")  # a model that has no saved pass yet, so the engine is called
            self.assertTrue(self.ran)
        kept = [p for p in folder.glob("transcript*.json") if "Jane Doe" in p.read_text(encoding="utf-8")]
        self.assertTrue(kept)

    def test_speech_models_are_released_before_speaker_separation(self):
        self.run_file(num_speakers=2)
        self.assertEqual(self.unloaded, 1)


class TokenOnlyForTheGatedModelTests(unittest.TestCase):
    """H13: the token went to Hugging Face with every model download."""

    def test_other_models_are_downloaded_without_a_token(self):
        from transcriber import modelstore
        seen = []
        with mock.patch("faster_whisper.utils.download_model",
                        lambda repo, use_auth_token=None, **kw: seen.append((repo, use_auth_token))), \
                mock.patch.object(modelstore, "hf_token", return_value="hf_saved"):
            modelstore.download("ivrit-ai/whisper-large-v3-turbo-ct2", token="hf_typed", log=lambda m: None)
        self.assertEqual(seen, [("ivrit-ai/whisper-large-v3-turbo-ct2", False)])

    def test_the_speaker_model_gets_the_token(self):
        from transcriber import modelstore
        seen = []
        with mock.patch("huggingface_hub.snapshot_download",
                        lambda repo, token=None, **kw: seen.append((repo, token)) or "x"), \
                mock.patch.object(modelstore, "_complete", return_value=True):
            modelstore.download(DIARIZATION_MODEL, token="hf_typed", log=lambda m: None)
        self.assertEqual(seen, [(DIARIZATION_MODEL, "hf_typed")])


class PinnedModelVersionTests(unittest.TestCase):
    """M2: every PC gets the model versions the program was tested with, not whatever is newest."""

    def used(self):
        from transcriber.modelstore import repo_of
        specs = [p for mode in ("two-pass", "call", "hebrew", "general") for p in Settings(mode=mode).passes()]
        return {repo_of(p.model) for p in specs} | {DIARIZATION_MODEL}

    def test_every_offered_model_has_a_full_commit_id(self):
        from transcriber.config import MODEL_REVISIONS
        self.assertLessEqual(self.used(), set(MODEL_REVISIONS))
        for revision in MODEL_REVISIONS.values():
            self.assertRegex(revision, r"^[0-9a-f]{40}$")

    def test_downloading_and_looking_up_ask_for_that_version(self):
        from transcriber import modelstore
        from transcriber.config import MODEL_REVISIONS
        seen = []
        with mock.patch("faster_whisper.utils.download_model",
                        lambda repo, revision=None, **kw: seen.append((repo, revision)) or "x"), \
                mock.patch("huggingface_hub.snapshot_download",
                           lambda repo, revision=None, **kw: seen.append((repo, revision)) or "x"), \
                mock.patch.object(modelstore, "_complete", return_value=True):
            for repo in sorted(self.used()):
                modelstore.download(repo, token="hf_x", log=lambda m: None)
                modelstore.local_path(repo)
        self.assertEqual(len(seen), 2 * len(self.used()))
        for repo, revision in seen:
            self.assertEqual(revision, MODEL_REVISIONS[repo], repo)


if __name__ == "__main__":
    unittest.main()
