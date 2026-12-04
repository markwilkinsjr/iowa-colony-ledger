#!/usr/bin/env python3
"""Generate the narration audio track for the Iowa Colony video.

Uses the Piper neural voice (en_US-hfc_female) instead of gTTS - noticeably
faster and more natural. Synthesizes sentence by sentence so pacing stays
consistent, then writes a timing manifest the renderer and subtitle builder use.
"""
import os, re, json, subprocess, time, wave

BASE = "/home/markwilkinsjr/research/iowa_colony/video"
NARR = f"{BASE}/NARRATION.md"
CLIPS = f"{BASE}/clips"
OUT = f"{BASE}/narration.json"
FF = os.path.expanduser("~/.local/bin/ffmpeg")
PIPER = "/home/markwilkinsjr/.hermes/hermes-agent/venv/bin/piper"
VD = "/home/markwilkinsjr/.hermes/hermes-agent/venv/lib/python3.11/site-packages/piper/voices"
VOICE = f"{VD}/en_US-hfc_female-medium.onnx"

# pace: 0.90 -> ~162 wpm, a brisk documentary read
LENGTH_SCALE = 0.90
SENTENCE_SILENCE = 0.25
# per-scene overrides: dense-number scenes read slower, short closing lines slower
SCENE_SCALE = {3: 0.88, 7: 1.18}   # 0-indexed: scene04 (stat-heavy), scene08 (closing)

os.makedirs(CLIPS, exist_ok=True)


def parse_scenes():
    raw = open(NARR).read()
    parts = re.split(r"^## (SCENE \d+ — .+)$", raw, flags=re.M)
    scenes = []
    for i in range(1, len(parts), 2):
        title = parts[i].strip()
        body = parts[i + 1].strip()
        img = None
        m = re.search(r"\*\*IMG:\s*(.+?)\*\*", body)
        if m:
            img = m.group(1).strip()
        spoken = re.sub(r"\*\*IMG:\s*.+?\*\*", "", body)
        spoken = re.sub(r"\[PHOTO\]", "", spoken)
        spoken = re.sub(r"\[END CARD\]", "", spoken)
        spoken = re.sub(r"^#.*$", "", spoken, flags=re.M)
        spoken = re.sub(r"[*_`>]", "", spoken)
        spoken = re.sub(r"\n{2,}", "\n", spoken).strip()
        scenes.append({"title": title, "image": img, "text": spoken})
    return scenes


def duration(path):
    r = subprocess.run([FF, "-i", path], capture_output=True, text=True, timeout=40)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def synth_sentence(text, wav_path, length_scale=None):
    """Synthesize one sentence with Piper -> wav."""
    ls = LENGTH_SCALE if length_scale is None else length_scale
    r = subprocess.run(
        [PIPER, "-m", VOICE, "--length-scale", str(ls),
         "--sentence-silence", str(SENTENCE_SILENCE), "-f", wav_path],
        input=text, capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not os.path.exists(wav_path):
        raise RuntimeError(f"piper failed: {r.stderr[-200:]}")


def join_wavs(paths, out_path):
    """Concatenate wav files with a small gap between sentences.

    Piper outputs 22050 Hz mono 16-bit; resample to 44100 via ffmpeg if the
    sample rate differs, and handle stereo defensively.
    """
    import numpy as np
    import tempfile
    chunks = []
    sr = None
    for i, p in enumerate(paths):
        with wave.open(p, "rb") as w:
            rate, nch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
            data = w.readframes(w.getnframes())
        if sr is None:
            sr = rate
        if rate != sr or nch != 1 or sw != 2:
            # normalize to 44100 mono s16
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
            subprocess.run([FF, "-y", "-i", p, "-ar", "44100", "-ac", "1",
                            "-sample_fmt", "s16", tmp], capture_output=True, timeout=120)
            with wave.open(tmp, "rb") as w:
                sr = w.getframerate()
                data = w.readframes(w.getnframes())
            os.unlink(tmp)
        a = np.frombuffer(data, dtype=np.int16)
        chunks.append(a)
        if i < len(paths) - 1:
            chunks.append(np.zeros(int(sr * 0.12), dtype=np.int16))
    out = np.concatenate(chunks)
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(out.tobytes())
    return out_path


def main():
    scenes = parse_scenes()
    print(f"parsed {len(scenes)} scenes | voice: hfc_female | length_scale={LENGTH_SCALE}")
    manifest = []
    t_cursor = 0.0
    for idx, sc in enumerate(scenes):
        slug = f"scene{idx+1:02d}"
        ls = SCENE_SCALE.get(idx, LENGTH_SCALE)
        wav = f"{CLIPS}/{slug}.wav"
        mp3 = f"{CLIPS}/{slug}.mp3"
        if not os.path.exists(wav):
            # split into sentences, synthesize each, join
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", sc["text"]) if s.strip()]
            parts = []
            for si, s in enumerate(sentences):
                p = f"{CLIPS}/{slug}_p{si:02d}.wav"
                if not os.path.exists(p):
                    synth_sentence(s, p, ls)
                parts.append(p)
            join_wavs(parts, wav)
            for p in parts:
                os.remove(p)
        # wav -> mp3
        if not os.path.exists(mp3):
            subprocess.run([FF, "-y", "-i", wav, "-c:a", "libmp3lame", "-b:a", "192k", mp3],
                           capture_output=True, timeout=180)
        dur = duration(mp3)
        sc["file"] = mp3
        sc["dur"] = round(dur, 3)
        sc["start"] = round(t_cursor, 3)
        sc["words"] = len(sc["text"].split())
        sc["wpm"] = round(sc["words"] / (dur / 60), 1) if dur else 0
        t_cursor += dur
        manifest.append(sc)
        print(f"  {slug}  {dur:6.2f}s  {sc['words']:>4}w  {sc['wpm']:>5} wpm")

    total = round(t_cursor, 2)
    json.dump({"scenes": manifest, "total": total}, open(OUT, "w"), indent=1)
    print(f"\nTOTAL narration: {total:.1f}s ({int(total//60)}:{int(total%60):02d})")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
