"""Render MIDI -> WAV with FluidSynth, then WAV -> MP3 with ffmpeg (or lame)."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

DEFAULT_SOUNDFONT = Path(__file__).resolve().parent.parent / "soundfonts" / "GeneralUser-GS.sf2"


class RenderError(RuntimeError):
    pass


def render_mp3(midi_path: Path, mp3_path: Path, soundfont: Path | None = None,
               gain: float = 0.6, sample_rate: int = 44100,
               max_seconds: float | None = None) -> Path:
    """Render to MP3. `max_seconds` cuts the near-silent release tail FluidSynth keeps
    rendering after the last event (some patches take a long time to fully decay)."""
    sf = Path(soundfont) if soundfont else DEFAULT_SOUNDFONT
    if not sf.exists():
        raise RenderError(f"soundfont not found: {sf}\n  run: bash scripts/fetch_soundfont.sh "
                          "(or pass --soundfont /path/to/gm.sf2)")
    if not shutil.which("fluidsynth"):
        raise RenderError("fluidsynth not found (brew install fluid-synth)")
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "render.wav"
        cmd = ["fluidsynth", "-ni", "-q", "-g", str(gain), "-r", str(sample_rate),
               "-F", str(wav), str(sf), str(midi_path)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not wav.exists():
            raise RenderError(f"fluidsynth failed:\n{r.stderr or r.stdout}")
        if shutil.which("ffmpeg"):
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav)]
            if max_seconds:
                cmd += ["-t", f"{max_seconds:.2f}", "-af", "afade=t=out:st=%.2f:d=1" % max(0, max_seconds - 1)]
            cmd += ["-codec:a", "libmp3lame", "-q:a", "2", str(mp3_path)]
        elif shutil.which("lame"):
            cmd = ["lame", "--quiet", "-V2", str(wav), str(mp3_path)]
        else:
            raise RenderError("neither ffmpeg nor lame found for MP3 encoding")
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RenderError(f"mp3 encoding failed:\n{r.stderr}")
    return mp3_path
