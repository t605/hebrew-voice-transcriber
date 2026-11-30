import unittest

from transcriber.ui.logic import HIGHLIGHTS, MODES, _label_for, is_gated_error


class GatedRepoError(Exception):
    pass


class GuiHelperTests(unittest.TestCase):
    def test_gated_error_detection(self):
        msg = ("403 Client Error. Cannot access gated repo for url https://huggingface.co/pyannote/x. "
               "Access to model pyannote/x is restricted and you are not in the authorized list.")
        self.assertTrue(is_gated_error(Exception(msg)))
        self.assertTrue(is_gated_error(GatedRepoError("whatever")))
        self.assertFalse(is_gated_error(Exception("Connection timed out")))

    def test_labels_from_saved_codes(self):
        self.assertEqual(_label_for(MODES, "hebrew"), "Hebrew model only")
        self.assertEqual(_label_for(HIGHLIGHTS, "clean"), "Clean reading (uncertain only)")
        self.assertEqual(_label_for(MODES, "unknown"), "Voice message (faster)")


if __name__ == "__main__":
    unittest.main()
