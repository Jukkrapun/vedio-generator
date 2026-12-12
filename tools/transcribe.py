"""Transcribe audio/video locally with faster-whisper (CPU).

Usage:
    python tools/transcribe.py <file> [<file> ...] [--model large-v3-turbo] [--lang th] [--srt]

Prints timestamped segments. --srt also writes <file>.srt next to the input.
Models download once to the Hugging Face cache.
"""
import argparse
import sys
from pathlib import Path

import subprocess

import numpy as np
from faster_whisper import WhisperModel

sys.path.insert(0, str(Path(__file__).parent))
import media  # noqa: E402,F401  (puts winget ffmpeg on PATH)


def load_audio(path: str) -> np.ndarray:
    """Decode any audio/video to 16 kHz mono float32 via ffmpeg (avoids PyAV version issues)."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.float32)


def ts(sec: float, srt: bool = False) -> str:
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if srt:
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
    return f"{int(m):02d}:{s:05.2f}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--lang", default=None, help="e.g. th, en (auto-detect if omitted)")
    ap.add_argument("--srt", action="store_true")
    a = ap.parse_args()

    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    for f in a.files:
        segs, info = model.transcribe(load_audio(f),language=a.lang, vad_filter=True, beam_size=5)
        print(f"\n== {Path(f).name}  (lang={info.language} p={info.language_probability:.2f}, {info.duration:.1f}s)")
        lines = []
        for i, s in enumerate(segs, 1):
            text = s.text.strip()
            print(f"[{ts(s.start)} - {ts(s.end)}] {text}")
            lines.append(f"{i}\n{ts(s.start, True)} --> {ts(s.end, True)}\n{text}\n")
        if a.srt:
            out = Path(f).with_suffix(".srt")
            out.write_text("\n".join(lines), encoding="utf-8")
            print(f"-> {out}")


if __name__ == "__main__":
    main()
