import unittest

from transcriber.config import Settings
from transcriber.modelstore import local_path, missing_models, repo_of


class ModelStoreTests(unittest.TestCase):
    def test_unknown_model_is_not_cached_and_no_network_error(self):
        self.assertIsNone(local_path("nobody/definitely-not-a-model-xyz"))

    def test_partial_diarization_download_is_not_installed(self):
        import tempfile
        from pathlib import Path
        from transcriber.modelstore import DIARIZATION_FILES, _complete
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "README.md").write_text("x")
            self.assertFalse(_complete(d, DIARIZATION_FILES))  # what a refused 403 download leaves
            for f in DIARIZATION_FILES:
                (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / f).write_bytes(b"x")
            self.assertTrue(_complete(d, DIARIZATION_FILES))

    def test_repo_names(self):
        self.assertEqual(repo_of("ivrit-turbo"), "ivrit-ai/whisper-large-v3-turbo-ct2")
        self.assertEqual(repo_of("org/custom"), "org/custom")

    def test_missing_models_lists_each_repo_once(self):
        s = Settings(general_model="nobody/x-model", hebrew_model="nobody/x-model", diarize=False)
        self.assertEqual(missing_models(s), ["nobody/x-model"])


if __name__ == "__main__":
    unittest.main()
