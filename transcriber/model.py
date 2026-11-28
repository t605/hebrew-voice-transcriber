"""Transcript data model, saved as transcript.json next to the Word file."""

from dataclasses import asdict, dataclass, field

PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}

STATUS_CLEAR = "clear"
STATUS_REVIEW = "requires_review"
STATUS_POSSIBLE = "possible_transcription"
STATUS_INAUDIBLE = "inaudible"


@dataclass
class Word:
    text: str          # exactly as the engine produced it (including its leading space)
    start: float
    end: float
    prob: float
    segment: int = -1  # index of the engine segment it came from
    speaker: str | None = None
    overlap: bool = False  # another speaker talks at the same time


@dataclass
class Flag:
    kind: str
    priority: str
    start: float
    end: float
    text: str
    reason: str
    turn: int = -1
    words: list[int] = field(default_factory=list)  # word indices inside the turn
    alternative: str = ""
    speaker: str | None = None
    id: int = 0


@dataclass
class Turn:
    speaker: str | None
    start: float
    end: float
    words: list[Word] = field(default_factory=list)
    inaudible: bool = False
    status: str = STATUS_CLEAR

    @property
    def text(self) -> str:
        return "".join(w.text for w in self.words).strip()


@dataclass
class Transcript:
    meta: dict
    turns: list[Turn]
    flags: list[Flag]
    speaker_names: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Transcript":
        turns = []
        for t in d["turns"]:
            t = dict(t)
            t["words"] = [Word(**w) for w in t["words"]]
            turns.append(Turn(**t))
        return cls(meta=d["meta"], turns=turns, flags=[Flag(**f) for f in d["flags"]],
                   speaker_names=d.get("speaker_names", {}))

    def speakers_in_order(self) -> list[str]:
        seen: list[str] = []
        for t in self.turns:
            if t.speaker and t.speaker not in seen:
                seen.append(t.speaker)
        return seen

    def neutral_name(self, speaker: str) -> str:
        order = self.speakers_in_order()
        return f"דובר {order.index(speaker) + 1}" if speaker in order else speaker

    def display_name(self, speaker: str | None) -> str:
        if speaker is None:
            return "דובר לא מזוהה"
        return self.speaker_names.get(speaker) or self.neutral_name(speaker)
