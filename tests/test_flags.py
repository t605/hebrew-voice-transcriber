import unittest

from transcriber.config import Settings
from transcriber.flags import build_flags, hallucination_segments, low_confidence_runs
from transcriber.lexicon import Glossary
from transcriber.merge import assign_speakers, build_turns, words_from_pass
from transcriber.model import Flag

from helpers import pass_result, seg


def run(main, diar=None, dis=(), glossary=None):
    words = words_from_pass(main)
    if diar:
        assign_speakers(words, diar, diar)
    turns = build_turns(words, 1.5)
    flags = build_flags(turns, main, list(dis), glossary or Glossary(), Settings(), diarized=diar is not None)
    return turns, flags


class FlagTests(unittest.TestCase):
    def test_every_lo_is_high_priority(self):
        main = pass_result([seg(0, [("אני", .5, .95), ("לא", .3, .99), ("אעביר", .5, .95)])])
        turns, flags = run(main)
        lo = [f for f in flags if f.kind == "homophone"]
        self.assertEqual(len(lo), 1)
        self.assertEqual((lo[0].priority, lo[0].text), ("high", "לא"))
        self.assertEqual(turns[0].status, "requires_review")

    def test_clear_turn(self):
        turns, flags = run(pass_result([seg(0, [("אכפת", .5, .95), ("בוגר", .5, .95)])]))
        self.assertEqual(flags, [])
        self.assertEqual(turns[0].status, "clear")

    def test_low_confidence_merged_and_possible(self):
        main = pass_result([seg(0, [("אכפת", .5, .2), ("בוגר", .5, .1), ("טוב", .5, .95)])])
        turns, flags = run(main)
        low = [f for f in flags if f.kind == "low_confidence"]
        self.assertEqual(len(low), 1)
        self.assertEqual(low[0].words, [0, 1])
        self.assertEqual(turns[0].status, "possible_transcription")

    def test_ids_in_time_order(self):
        main = pass_result([seg(0, [("לא", .3, .9)]), seg(5, [("מחר", .3, .9)])])
        _, flags = run(main)
        self.assertEqual([f.id for f in flags], [1, 2])
        self.assertLess(flags[0].start, flags[1].start)

    def test_language_switch(self):
        main = pass_result([seg(0, [("אני", .5, .95), ("сказал", .5, .95), ("שזה", .5, .95), ("טוב", .5, .95)])])
        _, flags = run(main)
        [f] = [f for f in flags if f.kind == "language"]
        self.assertEqual((f.text, f.priority), ("сказал", "low"))

    def test_speaker_flags(self):
        main = pass_result([seg(0, [("טוב", .4, .95)]), seg(3, [("אכפת", .5, .95), ("בוגר", .5, .95)])])
        _, flags = run(main, diar=[(0, 0.4, "A"), (3, 4, "B")])
        sp = [f for f in flags if f.kind == "speaker"]
        self.assertEqual(len(sp), 1)
        self.assertIn("קצר", sp[0].reason)

    def test_no_speaker_flags_without_diarization(self):
        _, flags = run(pass_result([seg(0, [("טוב", .4, .95)])]))
        self.assertFalse([f for f in flags if f.kind == "speaker"])

    def test_disagreement_on_negation_becomes_high(self):
        main = pass_result([seg(0, [("אמרתי", .5, .95), ("לו", .3, .95)])])
        dis = Flag("disagreement", "medium", .5, .8, "לו", "the two passes heard different words", 0, [1],
                   alternative="לא")
        _, flags = run(main, dis=[dis])
        [d] = [f for f in flags if f.kind == "disagreement"]
        self.assertEqual(d.priority, "high")

    def test_glossary(self):
        g = Glossary([["ג'ון", "Джон"]])
        _, flags = run(pass_result([seg(0, [("אמרתי", .5, .95), ("לג'ון", .5, .95)])]), glossary=g)
        self.assertEqual([f.text for f in flags if f.kind == "glossary"], ["לג'ון"])

    def test_hallucination_detection(self):
        p = pass_result([
            seg(0, [("תודה", .3, .9), ("שצפיתם", .3, .9)]),
            seg(2, [("כן", .2, .9)] * 6),
            seg(5, [("מה", .3, .9)], no_speech_prob=0.9, avg_logprob=-1.5),
            seg(8, [("טוב", .3, .9)]),
        ])
        self.assertEqual(sorted(hallucination_segments(p)), [0, 1, 2])
        turns, flags = run(p)
        self.assertTrue(any(f.kind == "hallucination" and f.priority == "high" for f in flags))

    def test_real_emotional_repetition_is_not_a_loop(self):
        p = pass_result([seg(0, [("לפני", .3, .9)] * 3 + [("אתה", .3, .9)])])
        self.assertEqual(hallucination_segments(p), {})

    def test_repetition_needs_disagreement_when_cross_checked(self):
        p = pass_result([seg(0, [("כן", .2, .9)] * 6)])
        words = words_from_pass(p)
        turns = build_turns(words, 1.5)
        agreed = build_flags(turns, p, [], Glossary(), Settings(), diarized=False, cross_checked=True)
        self.assertFalse([f for f in agreed if f.kind == "hallucination"])  # both models heard it
        turns = build_turns(words_from_pass(p), 1.5)
        dis = Flag("disagreement", "medium", 0, 1.2, "כן כן", "x", 0, [0, 1], alternative="")
        disputed = build_flags(turns, p, [dis], Glossary(), Settings(), diarized=False, cross_checked=True)
        [rep] = [f for f in disputed if f.kind == "repetition"]
        self.assertIn("ייתכן שהדברים נאמרו בפועל", rep.reason)          # neutral: not called invented
        self.assertFalse([f for f in disputed if f.kind == "hallucination"])

    def test_low_confidence_phrases(self):
        # one confident word between unclear ones is absorbed; two are not
        self.assertEqual(low_confidence_runs([.9, .3, .9, .2, .9, .9, .1], .5), [[1, 2, 3], [6]])
        self.assertEqual(low_confidence_runs([.9, .9], .5), [])

    def test_unclear_phrase_is_one_flag(self):
        main = pass_result([seg(0, [("אכפת", .5, .3), ("טוב", .5, .95), ("בוגר", .5, .4), ("יפה", .5, .95)])])
        _, flags = run(main)
        [f] = [f for f in flags if f.kind == "low_confidence"]
        self.assertEqual((f.words, f.text), ([0, 1, 2], "אכפת טוב בוגר"))

    def test_only_lo_homophone_is_high(self):
        main = pass_result([seg(0, [("עם", .3, .95), ("על", .3, .95), ("не", .3, .95), ("לו", .3, .95)])])
        _, flags = run(main)
        self.assertEqual([f.priority for f in flags if f.kind == "homophone"],
                         ["medium", "medium", "medium", "high"])


if __name__ == "__main__":
    unittest.main()
