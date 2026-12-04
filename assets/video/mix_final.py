#!/usr/bin/env python3
"""Mix narration + music bed and mux with the assembled video."""
import os, json, subprocess, sys, time, wave, struct
import numpy as np

BASE = "/home/markwilkinsjr/research/iowa_colony/video"
OUT = f"{BASE}/out"
FF = os.path.expanduser("~/.local/bin/ffmpeg")
NARR = json.load(open(f"{BASE}/narration.json"))
SCENES = NARR["scenes"]


def run(cmd, timeout=2400):
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    print(f"  exit={r.returncode} in {time.time()-t0:.0f}s")
    if r.returncode != 0:
        print("  ERR:", (r.stderr or "")[-700:])
    return r.returncode


def music_bed(path, seconds):
    sr = 44100
    n = int(sr * seconds)
    rng = np.random.default_rng(7)
    buf = np.zeros(n, dtype=np.float64)
    roots = [110.0, 130.81, 146.83, 164.81, 196.0, 220.0]
    seg = seconds / len(roots)
    for k, root in enumerate(roots):
        start = int(k * seg * sr)
        length = min(int(sr * seg * 1.35), n - start)
        if length <= 0:
            continue
        i = np.arange(length)
        env = np.exp(-i / (sr * 4.0))
        for harm, amp in ((1, 0.5), (2, 0.22), (3, 0.10), (4, 0.05)):
            f = root * harm
            phase = rng.random() * 6.28
            buf[start:start + length] += amp * env * np.sin(2 * np.pi * f * i / sr + phase)
    t_arr = np.arange(n) / sr
    trem = 0.82 + 0.18 * np.sin(2 * np.pi * t_arr * 0.06)
    fade_in = np.clip(t_arr / 3.0, 0, 1)
    fade_out = np.clip((seconds - t_arr) / 4.0, 0, 1)
    peak = np.max(np.abs(buf)) or 1.0
    buf = (buf / peak) * 0.30 * trem * fade_in * fade_out
    pcm = (np.clip(buf, -1.0, 1.0) * 32000).astype("<i2").tobytes()
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)
    return path


def main():
    total = json.load(open(f"{OUT}/total.json"))["video_total"] if os.path.exists(f"{OUT}/total.json") else 521.0

    # narration concat
    lst = f"{BASE}/concat.txt"
    with open(lst, "w") as f:
        for sc in SCENES:
            f.write(f"file '{sc['file']}'\n")
    nar = f"{OUT}/narration.mp3"
    print("concat narration")
    if run([FF, "-y", "-f", "concat", "-safe", "0", "-i", lst,
            "-c:a", "libmp3lame", "-b:a", "192k", nar]) != 0:
        return

    # music bed
    bed = f"{OUT}/bed.wav"
    if not os.path.exists(bed):
        print("render music bed")
        t0 = time.time()
        music_bed(bed, total)
        print(f"  {time.time()-t0:.0f}s")

    # mix: narration ducked under music, sidechain-ish via static gains
    mix = f"{OUT}/mix.m4a"
    print("mix audio")
    fc = ("[0:a]volume=1.0[n];[1:a]volume=0.26[m];"
          "[n][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[mix]")
    if run([FF, "-y", "-i", nar, "-i", bed, "-filter_complex", fc,
            "-map", "[mix]", "-c:a", "aac", "-b:a", "192k", mix]) != 0:
        return
    print(f"  mix: {os.path.getsize(mix)/1e6:.1f} MB")

    # burn subtitles + mux
    final = f"{BASE}/iowa-colony-video.mp4"
    vid = f"{OUT}/video_only.mp4"
    srt = f"{BASE}/iowa-colony-video.srt"
    print("mux final")
    cmd = [FF, "-y", "-i", vid, "-i", mix]
    if os.path.exists(srt):
        esc = srt.replace(":", "\\:").replace("'", "\\'")
        cmd += ["-vf", f"subtitles='{esc}'"]
    cmd += ["-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "22", "-c:a", "copy", "-movflags", "+faststart", final]
    if run(cmd) != 0:
        return
    print(f"\nFINAL: {final}  {os.path.getsize(final)/1e6:.1f} MB")


if __name__ == "__main__":
    main()
