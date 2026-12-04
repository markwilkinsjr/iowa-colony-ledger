#!/usr/bin/env python3
"""Assemble the video from the already-rendered clips.

Separated from build_video.py so a slow encode can be re-run without
re-rendering frames or clips.
"""
import os, json, subprocess, sys, time

BASE = "/home/markwilkinsjr/research/iowa_colony/video"
OUT = f"{BASE}/out"
FF = os.path.expanduser("~/.local/bin/ffmpeg")
FPS = 30
PRESET = os.environ.get("ICV_PRESET", "veryfast")
CRF = os.environ.get("ICV_CRF", "21")

NARR = json.load(open(f"{BASE}/narration.json"))
SCENES = NARR["scenes"]


def run(cmd, timeout=3000):
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    print(f"  exit={r.returncode} in {time.time()-t0:.0f}s")
    if r.returncode != 0:
        print("  ERR:", (r.stderr or "")[-800:])
    return r.returncode


def main():
    clips = [f"{OUT}/c{i+1:02d}.mp4" for i in range(len(SCENES))]
    for c in clips:
        if not os.path.exists(c):
            print("MISSING", c)
            return
    inputs = []
    for c in clips:
        inputs += ["-i", c]
    fc = []
    offset = SCENES[0]["dur"] + 0.4 - 0.5
    prev = "0:v"
    for i in range(1, len(clips)):
        label = f"v{i}"
        fc.append(f"[{prev}][{i}:v]xfade=transition=fade:duration=0.5:offset={offset:.3f}[{label}]")
        offset += SCENES[i]["dur"] + 0.4 - 0.5
        prev = label
    total = offset + 0.5
    out = f"{OUT}/video_only.mp4"
    print(f"assembling {len(clips)} clips -> {total:.1f}s (preset={PRESET})")
    cmd = [FF, "-y"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", f"[{prev}]",
        "-c:v", "libx264", "-preset", PRESET, "-crf", CRF,
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-threads", "4", out]
    if run(cmd) != 0:
        return
    print(f"  video: {os.path.getsize(out)/1e6:.1f} MB")
    json.dump({"video_total": total}, open(f"{OUT}/total.json", "w"))


if __name__ == "__main__":
    main()
