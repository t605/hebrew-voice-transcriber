import unittest

from transcriber.compare import RUSSIAN_HEARD, disagreements, distribute
from transcriber.merge import build_turns, words_from_pass

from helpers import pass_result, seg


def turns_of(p):
    return build_turns(words_from_pass(p), gap_s=1.5)


class CompareTests(unittest.TestCase):
    def test_identical_passes_no_flags(self):
        main = pass_result([seg(0, [("אני", .5, .9), ("לא", .3, .9), ("יודע", .5, .9)])])
        check = pass_result([seg(0, [("אני", .5, .9), ("לא,", .3, .9), ("יודע.", .5, .9)])], "general", None)
        self.assertEqual(disagreements(turns_of(main), words_from_pass(check), None), [])

    def test_lo_disagreement(self):
        main = pass_result([seg(0, [("אמרתי", .5, .9), ("לו", .3, .9), ("כן", .5, .9)])])
        check = pass_result([seg(0, [("אמרתי", .5, .9), ("לא", .3, .9), ("כן", .5, .9)])], "general", None)
        [f] = disagreements(turns_of(main), words_from_pass(check), None)
        self.assertEqual((f.text, f.alternative, f.words), ("לו", "לא", [1]))

    def test_russian_heard_by_general_model(self):
        main = pass_result([seg(0, [("וואטסאפ", .5, .9), ("שלך", .5, .9)])])
        check = pass_result([seg(0, [("Ватсап", .5, .9), ("шлах", .5, .9)])], "general", None)
        [f] = disagreements(turns_of(main), words_from_pass(check), None)
        self.assertEqual(f.reason, RUSSIAN_HEARD)

    def test_hebrew_check_ignores_cyrillic_main(self):
        main = pass_result([seg(0, [("Мы", .5, .9), ("договорились", .5, .9)])], "general", None)
        check = pass_result([seg(0, [("מי", .5, .9), ("דגווריליס", .5, .9)])])
        self.assertEqual(disagreements(turns_of(main), words_from_pass(check), "he"), [])

    def test_extra_words_in_check(self):
        main = pass_result([seg(0, [("כן", .5, .9)])])
        check = pass_result([seg(0, [("כן", .5, .9), ("בטח", .5, .9)])], "general", None)
        [f] = disagreements(turns_of(main), words_from_pass(check), None)
        self.assertEqual((f.text, f.alternative), ("", "בטח"))

    def test_distribute_nearest_turn(self):
        main = pass_result([seg(0, [("a", 1, .9)]), seg(10, [("b", 1, .9)])])
        turns = turns_of(main)
        check = words_from_pass(pass_result([seg(0.2, [("x", .5, .9)]), seg(9, [("y", .5, .9)])]))
        self.assertEqual([[w.text for w in b] for b in distribute(check, turns)], [[" x"], [" y"]])


if __name__ == "__main__":
    unittest.main()
