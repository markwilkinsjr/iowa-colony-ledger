#!/usr/bin/env python3
"""Assemble the Iowa Colony video.

Renders a still per scene, animates each with a slow Ken Burns move, crossfades
between scenes, and mixes the gTTS narration with a procedurally generated
ambient music bed.
"""
import os, re, json, subprocess, math, shutil, wave, struct, random
from PIL import Image

BASE = "/home/markwilkinsjr/research/iowa_colony/video"
IMGDIR = "/home/markwilkinsjr/research/iowa_colony/images"
FRAMES = f"{BASE}/frames"
OUTDIR = f"{BASE}/out"
FF = os.path.expanduser("~/.local/bin/ffmpeg")
W, H = 1920, 1080
FPS = 30

os.makedirs(FRAMES, exist_ok=True)
os.makedirs(OUTDIR, exist_ok=True)

import render_frames as R

NARR = json.load(open(f"{BASE}/narration.json"))
SCENES = NARR["scenes"]


def sh(cmd, timeout=600):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        print("  FF ERR:", (r.stderr or "")[-700:])
    return r.returncode


def ken_burns(src, dst, dur, direction="in"):
    """Slow zoom/pan on a still -> mp4 clip."""
    if direction == "in":
        z = "min(1.0001+0.0009*on,1.12)"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    else:
        z = "max(1.12-0.0009*on,1.0001)"
        x = "iw/2-(iw/zoom/2)+sin(on/12)*8"
        y = "ih/2-(ih/zoom/2)-on*0.12"
    vf = (f"scale=2400:-2:flags=lanczos,"
          f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={W}x{H}:fps={FPS},"
          f"fade=t=in:st=0:d=0.6,fade=t=out:st={max(0,dur-0.6):.2f}:d=0.6,format=yuv420p")
    return sh([FF, "-y", "-loop", "1", "-i", src, "-t", f"{dur:.3f}",
               "-vf", vf, "-r", str(FPS), "-c:v", "libx264", "-preset", "medium",
               "-crf", "20", "-pix_fmt", "yuv420p", dst])


def music_bed(path, seconds):
    """Procedural ambient bed: soft pad chords + gentle fade. numpy-vectorized."""
    import numpy as np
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
            buf[start:start + length] += amp * env * np.sin(
                2 * np.pi * f * i / sr + phase)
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


# ---------------------------------------------------------------- scene text
PHOTO_BODY = {
    1: ("It was founded in 1908 by the Emigration Land Company of Des Moines, Iowa. "
        "Iowans naming a Texas settlement after the state they left. A post office opened "
        "in 1919. Rice farming came in 1920. Then almost nothing happened — the population "
        "grew to twenty-seven and stayed there until the mid-1960s."),
    2: ("In the 1960s the settlement began to grow vigorously as part of the greater Houston "
        "area. It incorporated in 1972. Then in 2020, voters approved the Home Rule Charter "
        "— the city sets its own tax rate, budget and ordinances. City hall, community center "
        "and municipal court share one building, next door to the fire department."),
    4: ("The school system was built, and rebuilt, and built again. An elementary school in "
        "1911. A previous Iowa Colony High School in 1912. Alvin High served every resident "
        "until Manvel High opened in 2006. Manvel Junior High took over in 2015. Iowa Colony "
        "High opened in 2022."),
    6: ("The town's 2026-27 materials show what it's doing with those home rule powers: a "
        "proposed budget, tax rate ordinance 2026-18, public hearings on a tax increase, and "
        "the 2026 Road Improvement Project on County Road 48. The school system built twice "
        "is being built again."),
}
CREDITS = {
    1: "Climax-Molybdenum drill collar, Nov. 2, 1938 · Robert Yarnall Richie · DeGolyer Library, SMU",
    2: "Iowa Colony entrance sign, Highway 6",
    4: "Iowa Colony High School · Photo: Djmaschek, CC BY 4.0, via Wikimedia Commons",
    6: "Iowa Colony Junior High School under construction, June 2024 · Photo: Djmaschek, CC BY 4.0",
}


def build_frames():
    """One still per scene."""
    paths = []
    for i, sc in enumerate(SCENES):
        out = f"{FRAMES}/s{i+1:02d}.png"
        img_spec = sc.get("image") or ""
        if i == 0:
            img = R.make_cold_open()
        elif i == 1:
            img = R.make_photo_scene(f"{IMGDIR}/{img_spec}", "I.",
                                     "Twenty-Seven People and a Post Office",
                                     PHOTO_BODY[1], CREDITS[1], side="right")
        elif i == 2:
            img = R.make_photo_scene(f"{IMGDIR}/{img_spec}", "II.",
                                     "The Year That Changed Everything",
                                     PHOTO_BODY[2], CREDITS[2], side="right")
        elif i == 3:
            img = R.make_data_card()
        elif i == 4:
            img = R.make_photo_scene(f"{IMGDIR}/{img_spec}", "IV.",
                                     "The School Map, Rebuilt Twice",
                                     PHOTO_BODY[4], CREDITS[4], side="right")
        elif i == 5:
            img = R.make_map_card()
        elif i == 6:
            img = R.make_photo_scene(f"{IMGDIR}/{img_spec}", "VI.",
                                     "What Comes Next",
                                     PHOTO_BODY[6], CREDITS[6], side="right")
        elif i == 7:
            img = R.make_title_card()
        else:
            img = R.make_end_card()
        img.save(out)
        paths.append(out)
        print(f"  frame {i+1}: {os.path.basename(out)}  {img.size}")
    return paths


def build_clips(paths):
    clips = []
    for i, (p, sc) in enumerate(zip(paths, SCENES)):
        dur = sc["dur"] + 0.4
        out = f"{OUTDIR}/c{i+1:02d}.mp4"
        d = "out" if i % 2 == 0 else "in"
        ken_burns(p, out, dur, d)
        clips.append(out)
        print(f"  clip {i+1}: {dur:.1f}s")
    return clips


def concat_with_xfade(clips, outfile):
    """Chain clips with 0.5s crossfades."""
    n = len(clips)
    inputs = []
    for c in clips:
        inputs += ["-i", c]
    # build xfade chain
    fc = []
    dur = SCENES[0]["dur"] + 0.4
    prev = "0:v"
    offset = dur - 0.5
    for i in range(1, n):
        d = SCENES[i]["dur"] + 0.4
        label = f"v{i}"
        fc.append(f"[{prev}][{i}:v]xfade=transition=fade:duration=0.5:offset={offset:.3f}[{label}]")
        offset += d - 0.5
        prev = label
    total = offset + 0.5
    cmd = [FF, "-y"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", f"[{prev}]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-r", str(FPS), outfile]
    sh(cmd, timeout=900)
    print(f"  video assembled: {total:.1f}s -> {outfile}")
    return total


def mix_audio(total):
    """Concat narration clips, add music bed, mix."""
    # 1. concat narration mp3s
    lst = f"{BASE}/concat.txt"
    with open(lst, "w") as f:
        for sc in SCENES:
            f.write(f"file '{sc['file']}'\n")
    nar = f"{OUTDIR}/narration.mp3"
    sh([FF, "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:a", "libmp3lame", "-b:a", "192k", nar])
    # 2. music bed
    bed = f"{OUTDIR}/bed.wav"
    music_bed(bed, total)
    # 3. mix
    mix = f"{OUTDIR}/mix.m4a"
    sh([FF, "-y", "-i", nar, "-i", bed,
        "-filter_complex", "[0:a]volume=1.0,adelay=0|0[n];[1:a]volume=0.30[m];[n][m]amix=inputs=2:duration=first:dropout_transition=0[mix]",
        "-map", "[mix]", "-c:a", "aac", "-b:a", "192k", mix])
    return mix


def main():
    print("== frames ==")
    paths = build_frames()
    print("== clips ==")
    clips = build_clips(paths)
    print("== assemble ==")
    vout = f"{OUTDIR}/video_only.mp4"
    total = concat_with_xfade(clips, vout)
    print("== audio ==")
    mix = mix_audio(total)
    print("== final ==")
    final = f"{BASE}/iowa-colony-video.mp4"
    sh([FF, "-y", "-i", vout, "-i", mix, "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", final], timeout=600)
    print(f"\nFINAL: {final}  {os.path.getsize(final)/1e6:.1f} MB")


if __name__ == "__main__":
    main()
