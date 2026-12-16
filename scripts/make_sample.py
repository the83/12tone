#!/usr/bin/env python3
"""Generate a small tonal 4-part MIDI (melody, chords, bass, drums) in C major for testing."""
import sys
from pathlib import Path

import mido

TPB = 480
Q, H, E = TPB, TPB * 2, TPB // 2

# (pitch or None for rest, duration)
PHRASE_A = [(72, Q), (74, Q), (76, Q), (72, Q), (76, Q), (77, Q), (79, H),
            (79, E), (81, E), (79, E), (77, E), (76, Q), (72, Q), (74, Q), (67, Q), (72, H), (None, H)]
PHRASE_B = [(76, Q), (76, Q), (77, Q), (79, Q), (81, H), (79, H),
            (77, Q), (76, Q), (74, Q), (71, Q), (72, H), (None, H)]
MELODY = PHRASE_A + PHRASE_B + PHRASE_A  # A B A form: the repeat should reuse row forms

CHORDS = [[48, 52, 55], [48, 52, 55], [53, 57, 60], [48, 52, 55],
          [55, 59, 62], [48, 52, 55], [43, 47, 50], [48, 52, 55]]  # one per bar


def track(name, program, channel):
    t = mido.MidiTrack()
    t.append(mido.MetaMessage("track_name", name=name, time=0))
    if channel != 9:
        t.append(mido.Message("program_change", program=program, channel=channel, time=0))
    return t


def add_line(t, notes, channel, vel=90):
    wait = 0
    for p, d in notes:
        if p is None:
            wait += d
            continue
        t.append(mido.Message("note_on", note=p, velocity=vel, channel=channel, time=wait))
        t.append(mido.Message("note_off", note=p, velocity=0, channel=channel, time=d))
        wait = 0


def main(out):
    mid = mido.MidiFile(type=1, ticks_per_beat=TPB)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(96), time=0))
    meta.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    meta.append(mido.MetaMessage("key_signature", key="C", time=0))
    mid.tracks.append(meta)

    mel = track("Flute", 73, 0)
    add_line(mel, MELODY, 0, 100)
    mid.tracks.append(mel)

    bars = len(MELODY) and sum(d for _, d in MELODY) // (4 * Q)
    pads = track("Strings", 48, 1)
    for b in range(bars):
        ch = CHORDS[b % len(CHORDS)]
        for beat in range(0, 4, 2):  # two half-note repeated chords per bar
            for i, p in enumerate(ch):
                pads.append(mido.Message("note_on", note=p, velocity=70, channel=1, time=0))
            for i, p in enumerate(ch):
                pads.append(mido.Message("note_off", note=p, velocity=0, channel=1, time=H if i == 0 else 0))
    mid.tracks.append(pads)

    bass = track("Bass", 32, 2)
    line = []
    for b in range(bars):
        root = CHORDS[b % len(CHORDS)][0] - 12
        line += [(root, Q), (root + 7, Q), (root + 12, Q), (root + 7, Q)]
    add_line(bass, line, 2, 95)
    mid.tracks.append(bass)

    drums = track("Drums", 0, 9)
    dl = []
    for b in range(bars):
        dl += [(36, E), (42, E), (38, E), (42, E)] * 2
    add_line(drums, dl, 9, 80)
    mid.tracks.append(drums)

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    mid.save(out)
    print(f"wrote {out}: {bars} bars, {mid.length:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "samples/sample.mid")
