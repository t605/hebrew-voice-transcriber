import unittest

from transcriber.merge import (add_inaudible, assign_speakers, build_turns, merge_by_language, speaker_at,
                               speakers_active, uncovered_speech, words_from_pass)
from transcriber.model import Word

from helpers import pass_result, seg


def W(text, start, end, spk=None):
    return Word(text=" " + text, start=start, end=end, prob=0.9, speaker=spk)


class MergeTests(unittest.TestCase):
    def test_words_from_pass_keeps_engine_text(self):
        p = pass_result([seg(0, [("שלום", 0.5, 0.9), ("לך", 0.5, 0.8)]),
                         {"start": 2, "end": 3, "text": " בלי מילים", "words": []}])
        ws = words_from_pass(p)
        self.assertEqual([w.text for w in ws], [" שלום", " לך", " בלי מילים"])
        self.assertEqual([w.segment for w in ws], [0, 0, 1])
        self.assertEqual(ws[2].prob, 0.0)  # no word timing -> treated as unconfident

    def test_speaker_at(self):
        spans = [(0, 5, "A"), (5, 10, "B")]
        self.assertEqual(speaker_at(4, 6.5, spans), "B")
        self.assertEqual(speaker_at(10.3, 10.4, spans), "B")   # just after the last span
        self.assertIsNone(speaker_at(20, 21, spans))
        self.assertIsNone(speaker_at(1, 2, []))

    def test_speakers_active_zero_length_word(self):
        self.assertEqual(speakers_active(3, 3, [(0, 2, "A"), (4, 5, "B")]), set())
        self.assertEqual(speakers_active(1, 2, [(0, 5, "A"), (1.5, 3, "B")]), {"A", "B"})

    def test_assign_and_overlap(self):
        ws = [W("a", 0, 1), W("b", 1, 2), W("c", 5, 6)]
        full = [(0, 2, "A"), (1.2, 2, "B"), (4, 7, "B")]
        exclusive = [(0, 1.2, "A"), (1.2, 2, "B"), (4, 7, "B")]
        assign_speakers(ws, exclusive, full)
        self.assertEqual([w.speaker for w in ws], ["A", "B", "B"])
        self.assertEqual([w.overlap for w in ws], [False, True, False])

    def test_build_turns(self):
        ws = [W("a", 0, 1, "A"), W("b", 1, 2, "A"), W("c", 2, 3, "B"), W("d", 6, 7, "B")]
        turns = build_turns(ws, gap_s=1.5)
        self.assertEqual([(t.speaker, t.text) for t in turns], [("A", "a b"), ("B", "c"), ("B", "d")])
        self.assertEqual((turns[0].start, turns[0].end), (0, 2))

    def test_build_turns_splits_on_language_change(self):
        ws = [W("Мы", 0, 1), W("договорились", 1, 2), W("לא", 2, 3), W("נכון", 3, 4)]
        for w, s in zip(ws, (0, 0, 1, 2)):
            w.segment = s
        turns = build_turns(ws, gap_s=1.5, seg_scripts=["ru", "he", "he"])
        self.assertEqual([t.text for t in turns], ["Мы договорились", "לא נכון"])
        self.assertEqual(len(build_turns(ws, gap_s=1.5)), 1)  # without scripts: one paragraph

    def test_merge_by_language_takes_russian_from_general(self):
        hebrew = pass_result([seg(0, [("יא", .5, .9), ("פרוס", .5, .9)]), seg(2, [("לא", .5, .9)])])
        general = pass_result([seg(0, [("Я", .5, .9), ("просто", .5, .9)]), seg(2, [("לא", .5, .9)])],
                              "general", None)
        merged = merge_by_language(hebrew, general)
        self.assertEqual([(s["text"].strip(), s["source"]) for s in merged["segments"]],
                         [("Я просто", "general"), ("לא", "hebrew")])
        self.assertEqual(merged["foreign_seconds"], 1.0)

    def test_uncovered_speech(self):
        ws = [W("a", 0, 1), W("b", 5, 6)]
        self.assertEqual(uncovered_speech([(0, 6)], ws, min_s=1.0), [(1.3, 4.7)])
        self.assertEqual(uncovered_speech([(0, 1.5)], ws, min_s=1.0), [])
        self.assertEqual(uncovered_speech([(10, 12)], ws, min_s=1.0), [(10, 12)])

    def test_add_inaudible_sorted(self):
        turns = build_turns([W("a", 0, 1, "A"), W("b", 5, 6, "B")], 1.5)
        merged = add_inaudible(turns, [(2, 4)], [(0, 3, "A"), (3, 6, "B")])
        self.assertEqual([t.inaudible for t in merged], [False, True, False])
        self.assertEqual(merged[1].speaker, "A")


if __name__ == "__main__":
    unittest.main()
