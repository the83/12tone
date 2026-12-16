"""Parse a MIDI file into voices, sonorities and phrases, and estimate its key."""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

import mido

DRUM_CHANNEL = 9  # GM channel 10, zero-based


@dataclass
class Note:
    track: int
    channel: int
    pitch: int
    velocity: int
    start: int
    end: int
    on_idx: int            # index of the note_on message in its track
    off_idx: int | None    # index of the matching note-off (None if never closed)
    new_pitch: int | None = None


@dataclass
class Voice:
    track: int
    channel: int
    name: str
    program: int | None
    notes: list[Note] = field(default_factory=list)

    @property
    def key(self) -> tuple[int, int]:
        return (self.track, self.channel)

    @property
    def is_drums(self) -> bool:
        return self.channel == DRUM_CHANNEL

    @property
    def label(self) -> str:
        nm = f" '{self.name}'" if self.name else ""
        return f"track {self.track} ch {self.channel + 1}{nm}"


@dataclass
class Analysis:
    midi: mido.MidiFile
    voices: list[Voice]
    melody: Voice | None
    time_sigs: list[tuple[int, int, int]]  # (tick, numerator, denominator)
    key_name: str
    key_score: float

    @property
    def tpb(self) -> int:
        return self.midi.ticks_per_beat

    def bar_of(self, tick: int) -> int:
        """1-based bar number for an absolute tick."""
        sigs = self.time_sigs or [(0, 4, 4)]
        bar = 1
        for i, (t0, num, den) in enumerate(sigs):
            t1 = sigs[i + 1][0] if i + 1 < len(sigs) else None
            bar_len = max(1, int(self.tpb * 4 * num / den))
            if t1 is None or tick < t1:
                return bar + (tick - t0) // bar_len
            bar += -(-(t1 - t0) // bar_len)  # ceil
        return bar


def parse_notes(midi: mido.MidiFile) -> tuple[list[Voice], list[tuple[int, int, int]]]:
    voices: dict[tuple[int, int], Voice] = {}
    time_sigs: list[tuple[int, int, int]] = []

    for ti, track in enumerate(midi.tracks):
        track_name = ""
        programs: dict[int, int] = {}
        pending: dict[tuple[int, int], deque[Note]] = defaultdict(deque)
        tick = 0
        for mi, msg in enumerate(track):
            tick += msg.time
            if msg.is_meta:
                if msg.type == "track_name" and not track_name:
                    track_name = msg.name.strip()
                elif msg.type == "time_signature":
                    time_sigs.append((tick, msg.numerator, msg.denominator))
                continue
            if msg.type == "program_change":
                programs.setdefault(msg.channel, msg.program)
            elif msg.type == "note_on" and msg.velocity > 0:
                key = (ti, msg.channel)
                if key not in voices:
                    voices[key] = Voice(ti, msg.channel, "", None)
                n = Note(ti, msg.channel, msg.note, msg.velocity, tick, tick, mi, None)
                voices[key].notes.append(n)
                pending[(msg.channel, msg.note)].append(n)
            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                q = pending.get((msg.channel, msg.note))
                if q:
                    n = q.popleft()
                    n.end, n.off_idx = tick, mi
        for q in pending.values():  # unterminated notes run to end of track
            for n in q:
                n.end = tick
        for (t, ch), v in voices.items():
            if t == ti:
                v.name = track_name
                v.program = programs.get(ch)

    time_sigs.sort()
    # collapse duplicate signatures at the same tick
    dedup: dict[int, tuple[int, int, int]] = {}
    for s in time_sigs:
        dedup[s[0]] = s
    out = [v for v in voices.values() if v.notes]
    for v in out:
        v.notes.sort(key=lambda n: (n.start, n.pitch))
    out.sort(key=lambda v: (v.track, v.channel))
    return out, list(dedup.values())


def sonorities(notes: list[Note], tpb: int) -> list[list[Note]]:
    """Group notes whose onsets fall within a small tolerance; each group sorted low->high."""
    tol = max(1, tpb // 32)
    groups: list[list[Note]] = []
    for n in sorted(notes, key=lambda n: (n.start, n.pitch)):
        if groups and n.start - groups[-1][0].start <= tol:
            groups[-1].append(n)
        else:
            groups.append([n])
    for g in groups:
        g.sort(key=lambda n: n.pitch)
    return groups


def phrases(sons: list[list[Note]], tpb: int) -> list[int]:
    """Indices of sonorities that begin a phrase (after a rest of >= one beat)."""
    starts = [0] if sons else []
    last_end = sons[0][0].end if sons else 0
    for i, g in enumerate(sons[1:], 1):
        if g[0].start - last_end >= tpb:
            starts.append(i)
        last_end = max(last_end, max(n.end for n in g))
    return starts


def choose_melody(voices: list[Voice], tpb: int) -> Voice | None:
    best, best_score = None, float("-inf")
    for v in voices:
        if v.is_drums:
            continue
        sons = sonorities(v.notes, tpb)
        mono = sum(1 for g in sons if len(g) == 1) / len(sons)
        mean_pitch = sum(n.pitch for n in v.notes) / len(v.notes)
        weight = min(1.0, len(v.notes) / 32)
        score = (mean_pitch / 127) * 1.5 + mono + weight
        if score > best_score:
            best, best_score = v, score
    return best


# Krumhansl-Kessler key profiles
_MAJOR = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
_MINOR = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
PC_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def _corr(a: list[float], b: list[float]) -> float:
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = sum((x - ma) ** 2 for x in a) ** 0.5
    db = sum((y - mb) ** 2 for y in b) ** 0.5
    return num / (da * db) if da and db else 0.0


def estimate_key(voices: list[Voice]) -> tuple[str, float]:
    hist = [0.0] * 12
    for v in voices:
        if v.is_drums:
            continue
        for n in v.notes:
            hist[n.pitch % 12] += max(1, n.end - n.start)
    if not any(hist):
        return ("unknown", 0.0)
    best = ("unknown", float("-inf"))
    for tonic in range(12):
        for prof, mode in ((_MAJOR, "major"), (_MINOR, "minor")):
            rot = [prof[(pc - tonic) % 12] for pc in range(12)]
            r = _corr(hist, rot)
            if r > best[1]:
                best = (f"{PC_NAMES[tonic]} {mode}", r)
    return best


def analyze(midi: mido.MidiFile) -> Analysis:
    voices, sigs = parse_notes(midi)
    melody = choose_melody(voices, midi.ticks_per_beat)
    key_name, key_score = estimate_key(voices)
    return Analysis(midi, voices, melody, sigs, key_name, key_score)
