#!/usr/bin/env python3
"""Build an SRT subtitle track from the narration timing manifest.

Splits each scene's spoken text into caption-sized chunks and times them
proportionally to the scene's real audio duration.
"""
import os, json, re

BASE = "/home/markwilkinsjr/research/iowa_colony/video"
N = json.load(open(f"{BASE}/narration.json"))
OUT = f"{BASE}/iowa-colony-video.srt"

MAX_CHARS = 84
MAX_WORDS = 14


def ts(sec):
    ms = int(round((sec - int(sec)) * 1000))
    s = int(sec)
    if ms == 1000:
        s += 1
        ms = 0
    h, rem = divmod(s, 3600)
    m, ss = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{ss:02d},{ms:03d}"


def chunks(text):
    """Split spoken text into caption chunks on sentence/punctuation boundaries."""
    text = re.sub(r"\s+", " ", text).strip()
    raw = re.split(r"(?<=[.!?;:])\s+", text)
    out = []
    for piece in raw:
        piece = piece.strip()
        if not piece:
            continue
        if len(piece) <= MAX_CHARS and len(piece.split()) <= MAX_WORDS:
            out.append(piece)
            continue
        words = piece.split()
        cur = []
        for w in words:
            trial = " ".join(cur + [w])
            if len(trial) > MAX_CHARS and cur:
                out.append(" ".join(cur))
                cur = [w]
            else:
                cur.append(w)
        if cur:
            out.append(" ".join(cur))
    return out


def main():
    lines = []
    n = 1
    for sc in N["scenes"]:
        cs = chunks(sc["text"])
        if not cs:
            continue
        # distribute time by character count, with a small lead-in
        total_chars = sum(len(c) for c in cs)
        start = sc["start"] + 0.15
        span = sc["dur"] - 0.3
        t = start
        for c in cs:
            dur = max(1.0, span * (len(c) / total_chars))
            end = min(t + dur, sc["start"] + sc["dur"])
            lines.append(f"{n}")
            lines.append(f"{ts(t)} --> {ts(end)}")
            lines.append(c)
            lines.append("")
            n += 1
            t = end
    open(OUT, "w").write("\n".join(lines))
    print(f"wrote {OUT}: {n-1} captions")


if __name__ == "__main__":
    main()
