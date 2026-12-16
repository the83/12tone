"""Write serialized pitches back into the original MIDI messages."""
from __future__ import annotations

import mido

from .analysis import Analysis


def music_end(analysis: Analysis) -> int:
    """Tick where the audible music ends: the last pitched note-off, or shortly after the
    last drum hit (GM drums are one-shots, so a late drum note-off is not sound)."""
    end = 0
    for v in analysis.voices:
        for n in v.notes:
            end = max(end, n.start + analysis.tpb // 2 if v.is_drums else n.end)
    return end


def _trim(tracks: list[list[mido.Message]], cutoff: int) -> None:
    """Move every event later than `cutoff` back to `cutoff` (order is preserved)."""
    for msgs in tracks:
        tick = 0
        prev_new = 0
        for i, m in enumerate(msgs):
            tick += m.time
            new_abs = min(tick, cutoff)
            if m.time != new_abs - prev_new:
                msgs[i] = m.copy(time=new_abs - prev_new)
            prev_new = new_abs


def apply(analysis: Analysis, trim_tail: bool = True) -> mido.MidiFile:
    midi = analysis.midi
    out = mido.MidiFile(type=midi.type, ticks_per_beat=midi.ticks_per_beat, charset=midi.charset)
    tracks = [list(t) for t in midi.tracks]
    for v in analysis.voices:
        for n in v.notes:
            if n.new_pitch is None or n.new_pitch == n.pitch:
                continue
            t = tracks[n.track]
            t[n.on_idx] = t[n.on_idx].copy(note=n.new_pitch)
            if n.off_idx is not None:
                t[n.off_idx] = t[n.off_idx].copy(note=n.new_pitch)
    if trim_tail:
        _trim(tracks, music_end(analysis) + analysis.tpb)  # one beat for release/reverb
    for msgs in tracks:
        tr = mido.MidiTrack()
        for m in msgs:
            if m.is_meta and m.type == "key_signature":
                m = m.copy(key="C")  # the result is atonal
            tr.append(m)
        out.tracks.append(tr)
    return out
