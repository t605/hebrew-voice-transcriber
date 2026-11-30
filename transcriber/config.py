"""Central settings. Everything that affects the transcript is recorded in the run log."""

from dataclasses import asdict, dataclass, field
from pathlib import Path

AUDIO_EXTENSIONS = (".m4a", ".mp3", ".wav", ".ogg", ".opus", ".aac", ".flac", ".amr", ".3gp")

# Hugging Face repositories. Only model files are ever downloaded; audio never leaves the PC.
MODELS = {
    "large-v3": "Systran/faster-whisper-large-v3",
    "large-v2": "Systran/faster-whisper-large-v2",
    "medium": "Systran/faster-whisper-medium",
    "ivrit-turbo": "ivrit-ai/whisper-large-v3-turbo-ct2",
    "ivrit-large": "ivrit-ai/whisper-large-v3-ct2",
}
DIARIZATION_MODEL = "pyannote/speaker-diarization-community-1"

# The exact model versions this program was tested with: these are downloaded and used, not whatever is
# newest on the website (a changed model changes the transcript, and a speaker model can run code when it is
# loaded). To move to a newer version: change it here, download it, and repeat the real-recording check.
# Checked on huggingface.co on 2026-11-30: each was then also the newest version.
MODEL_REVISIONS = {
    "ivrit-ai/whisper-large-v3-turbo-ct2": "72ad623a37947395efcc3933132353790e5a12f5",
    "ivrit-ai/whisper-large-v3-ct2": "e9ed4a4a98d761b0f617d668303de2c514236c66",
    "Systran/faster-whisper-large-v3": "edaa852ec7e145841d8ffdb056a99866b5f0a478",
    DIARIZATION_MODEL: "3533c8cf8e369892e6b79ff1bf80f7b0286a54ee",
}

SAMPLE_RATE = 16000


@dataclass
class Settings:
    # General multilingual model, language detected automatically per segment.
    general_model: str = "large-v3"
    # Hebrew-tuned model, forced to Hebrew.
    hebrew_model: str = "ivrit-turbo"
    # Phone-call mode: the larger Hebrew model writes the main text.
    call_model: str = "ivrit-large"
    # "two-pass" = voice message (turbo + general); "call" = phone call (call_model main, hebrew_model as
    # backup where the main model skips speech, general for Russian/English); "hebrew" / "general" = single pass.
    mode: str = "two-pass"
    # call mode: a run of at least this many backup words with no main-model word within fill_near_s is
    # inserted (marked). Measured on real calls: recovers a passage the large model skipped.
    fill_min_words: int = 4
    fill_near_s: float = 1.0
    # Release 1 is Hebrew only; "ru" is kept for development and is not offered in the window or command line.
    main_language: str = "he"
    diarize: bool = True
    # Speakers in the recording, as told by the user: 1 = no speaker separation at all;
    # 2+ = exact count for the separation model; None = let the model decide ("Auto").
    num_speakers: int | None = 1
    # Names typed by the user. With exactly one speaker and one name, that name labels the text
    # (the user's statement, not a guess from the voice). Otherwise only offered in the naming dialog.
    speaker_names: list[str] = field(default_factory=list)
    # Word document highlighting: "legal" = every word whose error could change the meaning;
    # "clean" = only real uncertainty in the text (all flags still listed in the report).
    highlight: str = "legal"
    cpu_threads: int = 8
    beam_size: int = 5

    # Flag thresholds
    low_confidence: float = 0.50       # word probability below this -> "requires review"
    very_low_confidence: float = 0.25  # below this -> "possible transcription"
    short_turn_s: float = 1.0          # speaker turns shorter than this -> attribution check
    turn_gap_s: float = 1.5            # silence that starts a new paragraph for the same speaker
    inaudible_min_s: float = 1.0       # detected speech with no words, at least this long
    # "Difficult passage" (two-pass only): a window with speech where one model wrote at least
    # difficult_min_words and the other at most difficult_ratio of that. Chosen on real phone calls
    # (2026-11-28): catches a passage where one model skipped real speech; silent on clear voice messages.
    difficult_window_s: float = 10.0
    difficult_step_s: float = 5.0
    difficult_min_words: int = 12
    difficult_ratio: float = 0.5

    glossary_path: str | None = None
    # Separate hostility analysis (Excel). Interpretation only: never touches the transcript.
    hostility: bool = True
    hostility_lexicon: str | None = None   # None = hostility_keywords.txt next to the program
    output_root: str = str(Path.home() / "Documents" / "Voice Transcripts")

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def single_speaker(self) -> bool:
        return self.num_speakers == 1

    @property
    def runs_diarization(self) -> bool:
        return self.diarize and not self.single_speaker

    def passes(self) -> list["PassSpec"]:
        """Main pass first, then the optional comparison pass.

        Hebrew-main: the Hebrew-tuned model (forced to Hebrew) gives the main text and the general
        model (auto language) checks it; Russian speech then shows up as a disagreement whose
        alternative is the Cyrillic text. Russian-main: the general model leads and the Hebrew
        model only checks Hebrew-script words.
        """
        general = PassSpec("general", self.general_model, None)
        hebrew = PassSpec("hebrew", self.hebrew_model, "he")
        if self.mode == "general":
            return [general]
        if self.mode == "hebrew":
            return [hebrew]
        if self.mode == "call":
            return [PassSpec("hebrew", self.call_model, "he"), PassSpec("backup", self.hebrew_model, "he"), general]
        if self.mode != "two-pass":
            raise ValueError(f"unknown mode: {self.mode}")
        return [hebrew, general] if self.main_language == "he" else [general, hebrew]


@dataclass(frozen=True)
class PassSpec:
    name: str
    model: str
    language: str | None  # None = detect automatically, per segment
