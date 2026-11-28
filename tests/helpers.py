"""Synthetic engine output for tests (no audio, no models)."""


def seg(start, words, **kw):
    """words: list of (text, duration, prob). Words follow each other with no gap."""
    t = start
    ws = []
    for text, dur, prob in words:
        ws.append({"text": " " + text, "start": round(t, 3), "end": round(t + dur, 3), "prob": prob})
        t += dur
    d = {"start": start, "end": round(t, 3), "text": "".join(w["text"] for w in ws), "words": ws,
         "avg_logprob": -0.2, "compression_ratio": 1.2, "no_speech_prob": 0.01}
    d.update(kw)
    return d


def pass_result(segments, name="hebrew", language="he"):
    return {"pass": name, "model": "test", "repo": "test", "seconds": 0,
            "options": {"language": language}, "segments": segments}
