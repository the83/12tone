"""Serialize each voice: replace pitches with successive row forms, keeping rhythm and contour."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .analysis import Analysis, Note, Voice, sonorities

MAX_CHORD = 12


@dataclass
class FormUse:
    label: str
    tick: int


@dataclass
class VoiceResult:
    voice: Voice
    forms_used: list[FormUse] = field(default_factory=list)
    repeats: int = 0


def _sign(x: int) -> int:
    return (x > 0) - (x < 0)


def place(pc: int, orig: int, lo: int, hi: int, prev_new: int | None = None,
          prev_orig: int | None = None) -> int:
    """Pick the octave of `pc` closest to `orig`, inside [lo, hi] when possible,
    and moving in the same direction as the source line when there is a previous note."""
    want_dir = _sign(orig - prev_orig) if prev_new is not None and prev_orig is not None else None
    best, best_cost = None, float("inf")
    for p in range(pc, 128, 12):
        cost = abs(p - orig)
        if p < lo:
            cost += 3 * (lo - p)
        elif p > hi:
            cost += 3 * (p - hi)
        if want_dir is not None:
            if want_dir != 0 and _sign(p - prev_new) != want_dir:
                cost += 10  # keep the source's melodic direction
            cost += max(0, abs(p - prev_new) - 12)  # discourage leaps wider than an octave
        if cost < best_cost:
            best, best_cost = p, cost
    return best


class VoiceSerializer:
    def __init__(self, voice: Voice, tpb: int, forms: dict[str, list[int]], strict: bool,
                 rng: random.Random, lookahead: int = 12):
        self.voice = voice
        self.forms = forms
        self.strict = strict
        self.rng = rng
        self.lookahead = lookahead
        pitches = [n.pitch for n in voice.notes]
        span = max(pitches) - min(pitches)
        pad = max(0, (12 - span + 1) // 2)  # very narrow parts get room for every pc
        self.lo, self.hi = max(0, min(pitches) - pad), min(127, max(pitches) + pad)
        self.sons = sonorities(voice.notes, tpb)
        self.cache: dict[tuple[int, ...], str] = {}
        self.result = VoiceResult(voice)

    # ---- form choice -------------------------------------------------
    def _score(self, label: str, window: list[Note], prev_label: str | None,
               recent: list[str]) -> float:
        pcs = self.forms[label]
        prev_new = prev_orig = None
        agree = total = 0
        disp = 0.0
        for k, n in enumerate(window):
            p = place(pcs[k % 12], n.pitch, self.lo, self.hi, prev_new, prev_orig)
            disp += abs(p - n.pitch)
            if prev_new is not None:
                total += 1
                agree += _sign(p - prev_new) == _sign(n.pitch - prev_orig)
            prev_new, prev_orig = p, n.pitch
        s = (agree / total if total else 0.0) - 0.15 * disp / len(window)
        if pcs[0] == window[0].pitch % 12:
            s += 0.5
        if label == prev_label:
            s -= 0.7
        s -= 0.25 * recent.count(label)
        return s + self.rng.uniform(0, 1e-6)

    def _choose(self, window: list[Note], prev_label: str | None, recent: list[str]) -> str:
        key = tuple(n.pitch for n in window)
        if key in self.cache:  # identical passage -> same row form (motivic repetition)
            return self.cache[key]
        label = max(self.forms, key=lambda lb: self._score(lb, window, prev_label, recent))
        self.cache[key] = label
        return label

    # ---- main walk ---------------------------------------------------
    def run(self) -> VoiceResult:
        # Notes that consume a row position, in order (chord tones low->high).
        consuming: list[Note] = []
        repeat_of: dict[int, int] = {}  # sonority index -> previous sonority index
        prev_sig = None
        for si, g in enumerate(self.sons):
            sig = tuple(n.pitch for n in g)
            if not self.strict and sig == prev_sig:
                repeat_of[si] = si - 1
            else:
                consuming.extend(g[:MAX_CHORD])
            prev_sig = sig

        pcs_for: dict[int, int] = {}  # id(note) -> pitch class
        label, pos = None, 12
        recent: list[str] = []
        for k, n in enumerate(consuming):
            if pos == 12:
                window = consuming[k:k + self.lookahead]
                label = self._choose(window, label, recent[-6:])
                recent.append(label)
                self.result.forms_used.append(FormUse(label, n.start))
                pos = 0
            pcs_for[id(n)] = self.forms[label][pos]
            pos += 1

        prev_new = prev_orig = None
        for si, g in enumerate(self.sons):
            if si in repeat_of:
                for n, src in zip(g, self.sons[repeat_of[si]]):
                    n.new_pitch = src.new_pitch
                self.result.repeats += 1
                if len(g) == 1:
                    prev_new, prev_orig = g[0].new_pitch, g[0].pitch
                continue
            chord_pcs = [pcs_for[id(n)] for n in g[:MAX_CHORD]]
            for i, n in enumerate(g):
                pc = chord_pcs[i % len(chord_pcs)]
                if len(g) == 1:
                    n.new_pitch = place(pc, n.pitch, self.lo, self.hi, prev_new, prev_orig)
                    prev_new, prev_orig = n.new_pitch, n.pitch
                else:
                    n.new_pitch = place(pc, n.pitch, self.lo, self.hi)
            if len(g) > 1:
                prev_new, prev_orig = g[-1].new_pitch, g[-1].pitch
        return self.result


def serialize(analysis: Analysis, forms: dict[str, list[int]], strict: bool = False,
              seed: int = 0) -> list[VoiceResult]:
    rng = random.Random(seed)
    results = []
    for v in analysis.voices:
        if v.is_drums:
            for n in v.notes:
                n.new_pitch = n.pitch
            continue
        results.append(VoiceSerializer(v, analysis.tpb, forms, strict, rng).run())
    return results
