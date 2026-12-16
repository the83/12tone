"""Tone rows: parsing, derivation from a melody, and the 48-form matrix."""
from __future__ import annotations

import re

NOTE_PCS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
PC_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]

# Interval classes that sound "non-tonal" in succession vs. ones that build triads/scales.
_PREFERRED = {1: 1.0, 11: 1.0, 6: 1.2, 2: 0.4, 10: 0.4}
_PENALIZED = {3: -0.5, 9: -0.5, 4: -0.7, 8: -0.7, 5: -0.6, 7: -1.0}
_TRIADS = [{0, 4, 7}, {0, 3, 7}]


def validate(row: list[int]) -> list[int]:
    if len(row) != 12 or sorted(row) != list(range(12)):
        raise ValueError(f"not a 12-tone row (must be a permutation of 0-11): {row}")
    return list(row)


def parse_row(text: str) -> list[int]:
    """Parse '0 11 7 8 ...', '0 e 7 8 t ...' (t=10, e=11) or note names 'C B G Ab ...'."""
    tokens = [t for t in re.split(r"[\s,]+", text.strip()) if t]
    numeric = all(t.isdigit() or t.lower() in ("t", "e") for t in tokens)
    out = []
    for tok in tokens:
        if numeric:
            out.append({"t": 10, "e": 11}.get(tok.lower(), None) if not tok.isdigit() else int(tok) % 12)
        elif tok[0].upper() in NOTE_PCS:
            pc = NOTE_PCS[tok[0].upper()]
            for acc in tok[1:]:
                if acc not in "#sbf":
                    raise ValueError(f"cannot parse row token {tok!r}")
                pc += 1 if acc in "#s" else -1
            out.append(pc % 12)
        else:
            raise ValueError(f"cannot parse row token {tok!r}")
    return validate(out)


def _is_triad(pcs: list[int]) -> bool:
    s = set(pcs)
    if len(s) != 3:
        return False
    return any({(p + t) % 12 for p in tri} == s for tri in _TRIADS for t in range(12))


def derive_row(melody_pcs: list[int], head: int = 6) -> list[int]:
    """First `head` distinct pitch classes of the melody, then a greedy non-tonal completion."""
    row: list[int] = []
    for pc in melody_pcs:
        if pc not in row:
            row.append(pc)
        if len(row) >= head:
            break
    if not row:
        row = [0]
    while len(row) < 12:
        remaining = [pc for pc in range(12) if pc not in row]
        last = row[-1]

        def score(pc: int) -> float:
            ic = (pc - last) % 12
            s = _PREFERRED.get(ic, 0.0) + _PENALIZED.get(ic, 0.0)
            if len(row) >= 2 and _is_triad(row[-2:] + [pc]):
                s -= 2.0
            if len(row) >= 2 and (row[-1] - row[-2]) % 12 == ic:
                s -= 0.6  # avoid repeating the same interval (sequences / scale runs)
            return s

        row.append(max(remaining, key=lambda pc: (score(pc), -pc)))
    return validate(row)


def forms(row: list[int]) -> dict[str, list[int]]:
    """All 48 row forms. P_n starts on pc n; R_n = retrograde of P_n; RI_n = retrograde of I_n."""
    validate(row)
    p0 = [(pc - row[0]) % 12 for pc in row]
    i0 = [(-pc) % 12 for pc in p0]
    out: dict[str, list[int]] = {}
    for n in range(12):
        p = [(pc + n) % 12 for pc in p0]
        i = [(pc + n) % 12 for pc in i0]
        out[f"P{n}"] = p
        out[f"I{n}"] = i
        out[f"R{n}"] = p[::-1]
        out[f"RI{n}"] = i[::-1]
    return out


def matrix(row: list[int]) -> list[list[int]]:
    """Classic 12x12 matrix: rows are P forms, columns are I forms (reading down)."""
    f = forms(row)
    i_first = f[f"I{row[0]}"]
    return [f[f"P{start}"] for start in i_first]


def format_row(row: list[int]) -> str:
    return " ".join(PC_NAMES[pc] for pc in row) + "   (" + " ".join(str(pc) for pc in row) + ")"


def format_matrix(row: list[int]) -> str:
    lines = []
    for r in matrix(row):
        lines.append(" ".join(f"{PC_NAMES[pc]:>3}" for pc in r))
    return "\n".join(lines)
