"""Write serialized pitches back into the original MIDI messages."""
from __future__ import annotations

import mido

from .analysis import Analysis


def apply(analysis: Analysis) -> mido.MidiFile:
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
    for msgs in tracks:
        tr = mido.MidiTrack()
        for m in msgs:
            if m.is_meta and m.type == "key_signature":
                m = m.copy(key="C")  # the result is atonal
            tr.append(m)
        out.tracks.append(tr)
    return out
