#!/usr/bin/env python3
"""Build a styled ASS subtitle track (smaller, lower, outlined) from narration.json."""
import os, json, re

BASE = "/home/markwilkinsjr/research/iowa_colony/video"
N = json.load(open(f"{BASE}/narration.json"))
OUT = f"{BASE}/iowa-colony-video.ass"

HEADER = """[Script Info]
Title: The Iowa Colony Ledger
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Arial,40,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,2.4,1.4,2,80,80,44,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(sec):
    cs = int(round(sec * 100))
    h, r = divmod(cs, 360000)
    m, r = divmod(r, 6000)
    s, c = divmod(r, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{c:02d}"


def chunks(text, max_chars=72, max_words=13):
    text = re.sub(r"\s+", " ", text).strip()
    raw = re.split(r"(?<=[.!?;:])\s+", text)
    out = []
    for piece in raw:
        piece = piece.strip()
        if not piece:
            continue
        if len(piece) <= max_chars and len(piece.split()) <= max_words:
            out.append(piece)
            continue
        cur = []
        for w in piece.split():
            trial = " ".join(cur + [w])
            if len(trial) > max_chars and cur:
                out.append(" ".join(cur))
                cur = [w]
            else:
                cur.append(w)
        if cur:
            out.append(" ".join(cur))
    return out


def main():
    lines = [HEADER]
    n = 0
    for sc in N["scenes"]:
        cs = chunks(sc["text"])
        if not cs:
            continue
        total = sum(len(c) for c in cs)
        t = sc["start"] + 0.15
        span = sc["dur"] - 0.3
        for c in cs:
            dur = max(1.0, span * (len(c) / total))
            end = min(t + dur, sc["start"] + sc["dur"])
            n += 1
            lines.append(f"Dialogue: 0,{ts(t)},{ts(end)},Main,,0,0,0,,{c}")
            t = end
    open(OUT, "w").write("\n".join(lines) + "\n")
    print(f"wrote {OUT}: {n} captions")


if __name__ == "__main__":
    main()
