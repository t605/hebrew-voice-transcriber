import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from transcriber.ui import logic
from transcriber.ui.logic import State


class AvailabilityTests(unittest.TestCase):
    def check(self, state, start, pause, stop, download, inputs):
        a = logic.availability(state)
        self.assertEqual((a.start, a.pause, a.stop, a.download, a.inputs),
                         (start, pause, stop, download, inputs), state)

    def test_idle_states(self):
        for s in (State.READY, State.FINISHED, State.FINISHED_ERRORS, State.STOPPED,
                  State.DOWNLOADED, State.DOWNLOAD_FAILED):
            self.check(s, True, False, False, True, True)

    def test_running_states(self):
        self.check(State.TRANSCRIBING, False, True, True, False, False)
        self.check(State.PAUSED, False, True, True, False, False)
        self.check(State.STOPPING, False, False, False, False, False)
        self.check(State.DOWNLOADING, False, False, False, False, False)

    def test_every_state_has_badge_and_footer(self):
        for s in State:
            text, kind = logic.BADGE[s]
            self.assertTrue(text)
            self.assertIn(kind, ("ready", "busy", "warn", "error"))
            self.assertTrue(logic.footer_text(s))
        self.assertEqual(logic.BADGE[State.FINISHED_ERRORS], ("Finished with errors", "error"))


class PrefsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.path = self.dir / "new" / "settings.json"
        self.old = self.dir / "old.json"

    def tearDown(self):
        self.tmp.cleanup()

    def load(self):
        return logic.load_prefs(self.path, self.old)

    def test_defaults_when_nothing_saved(self):
        p = self.load()
        self.assertEqual((p.names, p.mode, p.speakers, p.highlight, p.hostility, p.glossary),
                         ("", "two-pass", "1", "legal", True, ""))
        self.assertTrue(p.output.endswith("Voice Transcripts"))

    def test_the_example_names_saved_by_an_earlier_version_are_cleared(self):
        self.path.parent.mkdir()
        self.path.write_text('{"names": "Jane Doe, John Doe"}', encoding="utf-8")
        self.assertEqual(self.load().names, "")

    def test_names_the_user_typed_are_kept(self):
        self.path.parent.mkdir()
        for typed in ("Jane Doe", "John Doe, Jane Doe", "ג'יין"):
            self.path.write_text(json.dumps({"names": typed}), encoding="utf-8")
            self.assertEqual(self.load().names, typed)

    def test_round_trip_keeps_the_0_5_keys(self):
        p = self.load()
        p.mode, p.speakers, p.hostility, p.names, p.output = "call", "Auto", False, "ג'יין", "D:\\out"
        logic.save_prefs(p, self.path)
        d = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(set(d), {"output", "glossary", "names", "mode", "speakers", "highlight", "hostility"})
        self.assertEqual(self.load(), p)

    def test_corrupt_and_wrong_types_give_defaults(self):
        self.path.parent.mkdir()
        default = self.load()
        for text in ("not json", "[1, 2]", "null",
                     '{"output": 5, "names": ["x"], "mode": ["call"], "speakers": 2, "highlight": {}, "hostility": "no"}'):
            self.path.write_text(text, encoding="utf-8")
            self.assertEqual(self.load(), default, text)

    def test_unknown_codes_fall_back(self):
        self.path.parent.mkdir()
        self.path.write_text('{"mode": "x", "speakers": "9", "highlight": "y"}', encoding="utf-8")
        p = self.load()
        self.assertEqual((p.mode, p.speakers, p.highlight), ("two-pass", "1", "legal"))

    def test_old_folder_settings_are_migrated(self):
        self.old.write_text('{"mode": "hebrew"}', encoding="utf-8")
        self.assertEqual(self.load().mode, "hebrew")
        self.assertTrue(self.path.is_file())

    def test_a_first_start_needs_no_speaker_model_and_so_no_account(self):
        from transcriber.config import DIARIZATION_MODEL, Settings
        from transcriber.modelstore import missing_models
        with mock.patch("transcriber.modelstore.is_cached", return_value=False):
            first = missing_models(logic.make_settings(self.load()))
        self.assertNotIn(DIARIZATION_MODEL, first)
        self.assertTrue(first)
        self.assertEqual(Settings().num_speakers, 1)

    def test_a_saved_choice_of_speakers_is_kept(self):
        self.path.parent.mkdir()
        self.path.write_text('{"speakers": "2"}', encoding="utf-8")
        self.assertEqual(logic.make_settings(self.load()).num_speakers, 2)

    def test_make_settings(self):
        p = self.load()
        p.speakers, p.names, p.glossary = "Auto", " A , ,B ", ""
        s = logic.make_settings(p)
        self.assertIsNone(s.num_speakers)
        self.assertEqual(s.speaker_names, ["A", "B"])
        self.assertIsNone(s.glossary_path)


class HelperTests(unittest.TestCase):
    def test_quoted_path_from_explorer(self):
        self.assertEqual(logic.clean_path('  "D:\\a b\\x.ogg" '), "D:\\a b\\x.ogg")
        self.assertEqual(logic.clean_path("D:\\it's.ogg"), "D:\\it's.ogg")

    def test_progress_text(self):
        self.assertEqual(logic.progress_text(2, 3, "hebrew: 31/74s", .14),
                         "File 2 of 3  ·  hebrew: 31/74s  ·  14%")
        self.assertEqual(logic.progress_text(1, 1, "", 0), "File 1 of 1  ·  0%")

    def test_open_target(self):
        with tempfile.TemporaryDirectory() as t:
            root, last = Path(t), Path(t) / "r"
            self.assertEqual(logic.open_target(last, t), root)      # last result does not exist
            last.mkdir()
            self.assertEqual(logic.open_target(last, t), last)
            self.assertIsNone(logic.open_target(None, str(root / "missing")))
            self.assertIsNone(logic.open_target(None, ""))          # never the current folder

    def test_list_output_files(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "b.docx").write_bytes(b"12")
            (Path(t) / "a.json").write_bytes(b"1")
            (Path(t) / "a.tmp").write_bytes(b"1")
            (Path(t) / "sub").mkdir()
            self.assertEqual([(p.name, size) for p, size, _ in logic.list_output_files(Path(t))],
                             [("b.docx", 2), ("a.json", 1)])  # the Word file comes first
        self.assertEqual(logic.list_output_files(None), [])
        self.assertEqual(logic.list_output_files(Path("Z:/does/not/exist")), [])

    def test_output_inside_source(self):
        files = [Path("D:/rec/a.ogg")]
        self.assertTrue(logic.output_inside_source(files, "D:/rec"))
        self.assertTrue(logic.output_inside_source(files, "D:/rec/out"))
        self.assertFalse(logic.output_inside_source(files, "D:/out"))


if __name__ == "__main__":
    unittest.main()
