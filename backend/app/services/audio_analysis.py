import os
import re
import subprocess
from pathlib import Path

FFMPEG = None
import shutil
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def analyze(audio_path: str) -> dict:
    # silence detection
    cmd = ["ffmpeg", "-i", audio_path, "-af", "silencedetect=noise=-30dB:d=0.5", "-f", "null", "-"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        text = out.stderr
    except Exception as e:
        text = str(e)
    silences = []
    for m in re.finditer(r"silence_start: ([\d.]+)\s*silence_end: ([\d.]+)\s*silence_duration: ([\d.]+)", text):
        silences.append({"start": float(m.group(1)), "end": float(m.group(2)), "duration": float(m.group(3))})
    # volume
    cmd2 = ["ffmpeg", "-i", audio_path, "-af", "volumedetect", "-f", "null", "-"]
    try:
        out2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=300)
        text2 = out2.stderr
    except Exception as e:
        text2 = str(e)
    mean_volume = None
    max_volume = None
    m = re.search(r"mean_volume: ([-\d.]+) dB", text2)
    if m: mean_volume = float(m.group(1))
    m = re.search(r"max_volume: ([-\d.]+) dB", text2)
    if m: max_volume = float(m.group(1))
    clipping = max_volume is not None and max_volume >= -0.1
    return {
        "silences": silences,
        "mean_volume_db": mean_volume,
        "max_volume_db": max_volume,
        "clipping_detected": clipping,
        "method": "ffmpeg silencedetect+volumedetect",
        "limitations": "Basic loudness and silence only; no speech/music classification.",
    }
