import subprocess
import sys

import mido
import pytest

import make_sample
from tests.conftest import ROOT
from twelvetone import rows
from twelvetone.analysis import analyze, parse_notes
from twelvetone.midi_io import apply
from twelvetone.transform import serialize
from twelvetone.verify import check_midi

ROW = [0, 11, 7, 8, 3, 1, 2, 10, 6, 5, 4, 9]


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    p = tmp_path_factory.mktemp("s") / "sample.mid"
    make_sample.main(str(p))
    return p


@pytest.mark.parametrize("strict", [False, True])
def test_conversion_preserves_rhythm_and_conforms(sample, tmp_path, strict):
    src = mido.MidiFile(sample)
    a = analyze(mido.MidiFile(sample))
    serialize(a, rows.forms(ROW), strict=strict)
    out = tmp_path / "out.mid"
    apply(a).save(out)

    before, _ = parse_notes(src)
    after, _ = parse_notes(mido.MidiFile(out))
    assert len(src.tracks) == len(mido.MidiFile(out).tracks)
    assert [v.key for v in before] == [v.key for v in after]
    for vb, va in zip(before, after):
        assert [(n.start, n.end, n.velocity) for n in vb.notes] == \
               [(n.start, n.end, n.velocity) for n in va.notes]
        if vb.is_drums:
            assert [n.pitch for n in vb.notes] == [n.pitch for n in va.notes]
    checks = check_midi(str(out), ROW, strict=strict)
    assert checks and all(c.ok for c in checks), checks


def test_key_signature_neutralized(sample, tmp_path):
    a = analyze(mido.MidiFile(sample))
    serialize(a, rows.forms(ROW))
    keys = [m.key for t in apply(a).tracks for m in t if m.type == "key_signature"]
    assert keys == ["C"]


def test_verifier_rejects_tonal_source(sample):
    checks = check_midi(str(sample), ROW)
    assert not all(c.ok for c in checks)


def test_cli_end_to_end(sample, tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "twelvetone.py"), str(sample), "-o", str(tmp_path),
                        "--no-mp3"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    mid = tmp_path / "sample_12tone.mid"
    assert mid.exists() and (tmp_path / "sample_12tone.txt").exists()
    r = subprocess.run([sys.executable, str(ROOT / "twelvetone.py"), "verify", str(mid)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_trailing_silence_is_trimmed(sample, tmp_path):
    src = mido.MidiFile(sample)
    src.tracks[0][-1].time += 100 * src.ticks_per_beat  # conductor track ends 100 beats late
    padded = tmp_path / "padded.mid"
    src.save(padded)

    a = analyze(mido.MidiFile(padded))
    serialize(a, rows.forms(ROW))
    trimmed = apply(a)
    kept = apply(a, trim_tail=False)
    original = mido.MidiFile(sample).length
    assert abs(kept.length - mido.MidiFile(padded).length) < 0.01
    assert original <= trimmed.length < original + 1.0
