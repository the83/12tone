# twelvetone

This tool converts any multipart MIDI file into a Schoenberg-style twelve-tone piece. It outputs the converted MIDI, an MP3 rendered with a General MIDI soundfont, and an analysis report.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
bash scripts/fetch_soundfont.sh            # one-time: GeneralUser GS (~31 MB) -> soundfonts/
.venv/bin/python twelvetone.py song.mid -o out/
#   out/song_12tone.mid   converted multipart MIDI
#   out/song_12tone.mp3   FluidSynth + GeneralUser GS render
#   out/song_12tone.txt   analysis: voices, key, row, 12x12 matrix, row forms per bar, verification
```

You need `fluidsynth` and `ffmpeg` (or `lame`) on PATH: `brew install fluid-synth ffmpeg`.

## Make shortcuts
`make help` lists every target. The common ones:
```bash
make setup                          # venv + deps + soundfont
make convert IN=song.mid            # -> out/song_12tone.{mid,mp3,txt}
make convert IN=song.mid ARGS='--strict --head 4'
make play IN=song.mid               # listen to the result
make play-original IN=song.mid      # ...and to the source, for comparison
make batch DIR=~/Desktop            # convert every .mid in a folder
make demo | make test | make clean
```

## Options
| flag | meaning |
|---|---|
| `--row "0 11 7 8 3 1 2 10 6 5 4 9"` | use this row instead of deriving one (numbers, `t`/`e`, or note names `C B G Ab ...`) |
| `--head N` | how many distinct melody pitch classes seed the derived row (default 6) |
| `--strict` | no immediate note/chord repetitions; every note advances the row |
| `--seed N` | tie-break seed |
| `--soundfont path.sf2` | a different GM soundfont |
| `--gain 0.6` | FluidSynth output gain |
| `--no-mp3` | skip rendering |
| `--keep-tail` | keep trailing silence (by default, dead time after the last note is trimmed; many MIDI files declare an end far past the music) |

Independent check: `python twelvetone.py verify out/song_12tone.mid` reads the row from the `.txt` report, or you can pass `--row`.

## How it works
1. **Analysis.** Each (track, channel) pair becomes a voice. Channel 10 drums are left untouched. Notes with the same onset form a sonority. The melody voice is chosen as high, mostly monophonic and busy. The report also shows the estimated source key and phrase counts.
2. **Row.** The first *N* distinct pitch classes of the melody, in order of appearance, are completed greedily with intervals that avoid triads and scale fragments (semitones, tritones, sevenths). From that row the tool builds all 48 forms (P, I, R, RI × 12).
3. **Serialization (per voice).** Each voice consumes successive row forms, one pitch class per note. Chords take adjacent row segments, and an immediately repeated note or chord stays repeated, which Schoenberg allowed. At each new row, the tool picks the form whose octave-placed realization best matches the upcoming source notes. It scores contour agreement, closeness to the original pitches and a shared starting pitch class, and penalizes immediate reuse. A passage that repeats in the source gets the same form again, so the original form (A B A, etc.) can still be heard.
4. **Placement.** Each pitch class goes in the octave nearest the original note, following the source's melodic direction and staying within the part's original range. Rhythm, durations, velocities, instruments, tempo, controllers and all other events are preserved byte-for-byte. Key signatures are set to C.

## Tests
```bash
.venv/bin/python -m pytest tests
.venv/bin/python scripts/make_sample.py samples/sample.mid   # 4-part tonal test piece
```
