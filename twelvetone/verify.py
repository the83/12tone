"""Independent check that each voice of a MIDI file is a chain of row forms.

Each sonority (notes with a shared onset) must take the next n pitch classes of the
current row form as a set (chords may span the boundary into the next form). An immediate
repetition of the previous sonority is allowed unless strict. A final incomplete row is fine.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import mido

from .analysis import parse_notes, sonorities
from .rows import forms as row_forms

START = ("*", 0)  # about to begin any row form


@dataclass
class VoiceCheck:
    label: str
    ok: bool
    notes: int
    detail: str = ""


def _advance(states: set, need: Counter, n: int, fm: dict[str, list[int]]) -> set:
    """All states reachable by consuming n positions whose pcs form the multiset `need`."""
    out = set()
    frontier = [(st, Counter(need), n) for st in states]
    while frontier:
        (label, pos), remaining, left = frontier.pop()
        if left == 0:
            out.add((label, pos) if pos < 12 else START)
            continue
        if label == "*" or pos == 12:
            for lb in fm:
                frontier.append(((lb, 0), remaining, left))
            continue
        take = min(left, 12 - pos)
        seg = Counter(fm[label][pos:pos + take])
        if all(remaining[pc] >= c for pc, c in seg.items()):
            frontier.append(((label, pos + take), remaining - seg, left - take))
    return out


def check_midi(path: str, row: list[int], strict: bool = False, max_chord: int = 12) -> list[VoiceCheck]:
    midi = mido.MidiFile(path, clip=True)
    voices, _ = parse_notes(midi)
    fm = row_forms(row)
    results = []
    for v in voices:
        if v.is_drums:
            continue
        states = {START}
        prev = None
        ok, where = True, ""
        for g in sonorities(v.notes, midi.ticks_per_beat):
            pcs = Counter(n.pitch % 12 for n in g[:max_chord])
            sig = tuple(n.pitch for n in g)
            nxt = _advance(states, pcs, sum(pcs.values()), fm)
            if not strict and sig == prev:
                nxt |= states
            if not nxt:
                ok, where = False, f"breaks at tick {g[0].start} (pcs {sorted(pcs.elements())})"
                break
            states, prev = nxt, sig
        results.append(VoiceCheck(v.label, ok, len(v.notes), where))
    return results
