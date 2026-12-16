#!/usr/bin/env python3
"""Convert a multipart MIDI file into a Schoenberg-style twelve-tone piece (+ MP3 render).

  python twelvetone.py input.mid [-o outdir] [--row "0 11 7 ..."] [--strict] [--no-mp3]
  python twelvetone.py verify output_12tone.mid [--row ... | --report output_12tone.txt]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import mido

from twelvetone import rows
from twelvetone.analysis import analyze, phrases, sonorities
from twelvetone.midi_io import apply
from twelvetone.render import RenderError, render_mp3
from twelvetone.transform import serialize
from twelvetone.verify import check_midi


def _melody_pcs(analysis) -> list[int]:
    if not analysis.melody:
        return []
    return [g[-1].pitch % 12 for g in sonorities(analysis.melody.notes, analysis.tpb)]


def build_report(src: Path, analysis, row, row_source, results, checks, strict) -> str:
    L = []
    L.append(f"Twelve-tone conversion of: {src.name}")
    L.append(f"Ticks/beat: {analysis.tpb}   MIDI type: {analysis.midi.type}   "
             f"length: {analysis.midi.length:.1f}s")
    L.append(f"Source key estimate: {analysis.key_name} (r={analysis.key_score:.2f})")
    L.append(f"Mode: {'strict (no repeated notes)' if strict else 'repetitions allowed'}")
    L.append("")
    L.append("Voices:")
    for v in analysis.voices:
        tag = " [drums - untouched]" if v.is_drums else ""
        tag += " [melody]" if v is analysis.melody else ""
        prog = f" program {v.program}" if v.program is not None else ""
        lo, hi = min(n.pitch for n in v.notes), max(n.pitch for n in v.notes)
        n_phr = len(phrases(sonorities(v.notes, analysis.tpb), analysis.tpb))
        L.append(f"  {v.label}{prog}: {len(v.notes)} notes, range {lo}-{hi}, "
                 f"{n_phr} phrases{tag}")
    L.append("")
    L.append(f"Row ({row_source}): {rows.format_row(row)}")
    L.append("ROW: " + " ".join(map(str, row)))
    L.append("")
    L.append("Matrix (rows = P forms, columns = I forms):")
    L.append(rows.format_matrix(row))
    L.append("")
    L.append("Row forms per voice (bar: form):")
    for r in results:
        L.append(f"  {r.voice.label}  ({len(r.forms_used)} forms, {r.repeats} repeated sonorities)")
        items = [f"{analysis.bar_of(f.tick)}:{f.label}" for f in r.forms_used]
        for i in range(0, len(items), 10):
            L.append("    " + "  ".join(items[i:i + 10]))
    L.append("")
    L.append("Verification:")
    for c in checks:
        L.append(f"  {'OK  ' if c.ok else 'FAIL'} {c.label} ({c.notes} notes) {c.detail}")
    return "\n".join(L) + "\n"


def cmd_convert(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Convert a MIDI file to twelve-tone music.")
    ap.add_argument("input", type=Path)
    ap.add_argument("-o", "--outdir", type=Path, default=None, help="output directory (default: next to input)")
    ap.add_argument("--row", help='explicit row, e.g. "0 11 7 8 3 1 2 10 6 5 4 9" or "E F G Db ..."')
    ap.add_argument("--head", type=int, default=6,
                    help="distinct melody pitch classes that seed the derived row (default 6)")
    ap.add_argument("--strict", action="store_true", help="no immediate note/chord repetitions")
    ap.add_argument("--seed", type=int, default=0, help="tie-break seed")
    ap.add_argument("--soundfont", type=Path, help="General MIDI .sf2 (default soundfonts/GeneralUser-GS.sf2)")
    ap.add_argument("--gain", type=float, default=0.6, help="fluidsynth gain (default 0.6)")
    ap.add_argument("--no-mp3", action="store_true", help="skip audio rendering")
    ap.add_argument("--keep-tail", action="store_true",
                    help="keep trailing silence after the last note (default: trim it)")
    a = ap.parse_args(argv)

    try:
        midi = mido.MidiFile(a.input, clip=True)
    except (OSError, EOFError, ValueError, KeyError) as e:
        print(f"Could not read MIDI file {a.input}: {type(e).__name__} {e} "
              "(the file may be truncated or corrupt)", file=sys.stderr)
        return 1
    analysis = analyze(midi)
    if not any(not v.is_drums for v in analysis.voices):
        print("No pitched notes found.", file=sys.stderr)
        return 1

    if a.row:
        row, row_source = rows.parse_row(a.row), "user supplied"
    else:
        row = rows.derive_row(_melody_pcs(analysis), head=a.head)
        row_source = f"derived from melody ({analysis.melody.label})"
    fm = rows.forms(row)

    results = serialize(analysis, fm, strict=a.strict, seed=a.seed)
    out_midi = apply(analysis, trim_tail=not a.keep_tail)
    trimmed = midi.length - out_midi.length
    if trimmed > 1:
        print(f"Trimmed {trimmed:.1f}s of trailing silence ({midi.length:.1f}s -> {out_midi.length:.1f}s)")

    outdir = a.outdir or a.input.parent
    outdir.mkdir(parents=True, exist_ok=True)
    stem = outdir / f"{a.input.stem}_12tone"
    mid_path, txt_path, mp3_path = stem.with_suffix(".mid"), stem.with_suffix(".txt"), stem.with_suffix(".mp3")
    out_midi.save(mid_path)

    checks = check_midi(str(mid_path), row, strict=a.strict)
    txt_path.write_text(build_report(a.input, analysis, row, row_source, results, checks, a.strict))

    print(f"Row: {rows.format_row(row)}  [{row_source}]")
    for r in results:
        print(f"  {r.voice.label}: {len(r.voice.notes)} notes, {len(r.forms_used)} row forms")
    bad = [c for c in checks if not c.ok]
    print(f"Verification: {len(checks) - len(bad)}/{len(checks)} voices conform")
    for c in bad:
        print(f"  FAIL {c.label}: {c.detail}")
    print(f"MIDI:   {mid_path}")
    print(f"Report: {txt_path}")
    if not a.no_mp3:
        try:
            render_mp3(mid_path, mp3_path, a.soundfont, gain=a.gain,
                       max_seconds=out_midi.length + 3)
            print(f"MP3:    {mp3_path}")
        except RenderError as e:
            print(f"MP3 rendering failed: {e}", file=sys.stderr)
            return 2
    return 0 if not bad else 3


def cmd_verify(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="twelvetone.py verify",
                                 description="Check that a MIDI file's voices are chains of row forms.")
    ap.add_argument("midi", type=Path)
    ap.add_argument("--row")
    ap.add_argument("--report", type=Path, help="report .txt containing a 'ROW:' line")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    if a.row:
        row = rows.parse_row(a.row)
    else:
        rep = a.report or a.midi.with_suffix(".txt")
        m = re.search(r"^ROW: (.+)$", rep.read_text(), re.M) if rep.exists() else None
        if not m:
            print(f"No --row given and no ROW: line found in {rep}", file=sys.stderr)
            return 1
        row = rows.parse_row(m.group(1))
    checks = check_midi(str(a.midi), row, strict=a.strict)
    for c in checks:
        print(f"{'OK  ' if c.ok else 'FAIL'} {c.label} ({c.notes} notes) {c.detail}")
    return 0 if all(c.ok for c in checks) else 3


def main() -> int:
    argv = sys.argv[1:]
    if argv and argv[0] == "verify":
        return cmd_verify(argv[1:])
    return cmd_convert(argv)


if __name__ == "__main__":
    sys.exit(main())
