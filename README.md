# pd-content-gate

A pre-upload and pre-print check for steel tongue drum song files. It answers one question before anyone commits to a song list, a print file or an upload: **can this drum play this song, and will the admin panel accept the file?**

Built as the "one thing you built" for a Technical PM exercise on the Panda Drum companion app (release 1.10). The drum note tables come from the exercise brief.

## The problem it prevents

The app scores a player against single-track MIDI files, one file per drum type. The admin panel rejects a file with more than one track or with a note the drum does not have. Today that is the only check, and it runs on upload day.

Release 1.10 adds a D-major Mini next to the C-major Mini, with printed songbooks due at the factory on Jan 15. An earlier product decision put *Happy Birthday*, *Jingle Bells* and *We Wish You a Merry Christmas* into the Starter book of every drum. Both Minis have 8 tongues on a pentatonic scale, so none of the three can be played on either Mini as written. Without a check, that surfaces after the print files are gone.

## What it does

| Command | What it does |
| --- | --- |
| `check` | Exactly one track, at least one note, every note on the chosen drum. Lists each wrong note and how often it occurs. |
| `convert` | Moves C-major Mini songs to the D-major Mini tongue for tongue (+2 semitones for every tongue), then re-checks the result. Refuses any file that fails its own source check; never guesses a note. |
| `budget` | Tuning arithmetic: drum reference vs. app reference (cents), drum spread, app tolerance, margin left. |

Every command exits with 0 only when everything passes, so it can run in CI or as a pre-upload hook.

## Drums

| Drum type | Tongues | Notes |
| --- | --- | --- |
| `mini_c` | 8 | G4 A4 C5 D5 E5 G5 A5 C6 |
| `mini_d` | 8 | A4 B4 D5 E5 F#5 A5 B5 D6 |
| `plus` | 11 | A3 B3 C#4 D4 E4 F#4 G4 A4 B4 C#5 D5 |
| `pro` | 15 | F#3 G3 A3 B3 C#4 D4 E4 F#4 G4 A4 B4 C#5 D5 E5 F#5 |

`DRUMS` in `content_gate.py` must match the admin panel. Change both in the same pull request.

## Quick start

```bash
pip install -r requirements.txt
python make_examples.py examples          # hand-written demo melodies

python content_gate.py check examples/mini_c --drum mini_c --csv report.csv
python content_gate.py convert examples/mini_c --to mini_d --out examples/mini_d
python content_gate.py check examples/plus --drum plus
python content_gate.py budget --drum-ref 440
```

## Results on the demo files

```text
FAIL  happy_birthday_C.mid  [mini_c] notes not on this drum: B4 x2, F5 x2
FAIL  jingle_bells_C.mid  [mini_c] notes not on this drum: F5 x5
PASS  mary_had_a_little_lamb_C.mid  [mini_c] 13 notes
FAIL  mary_two_tracks_C.mid  [mini_c] 2 tracks (admin panel needs exactly 1)
FAIL  we_wish_you_C.mid  [mini_c] notes not on this drum: B4 x3, F5 x1
```

The same three holiday songs arranged in D pass on the Plus.

`budget` with a drum tuned to 440 Hz against pitch tables built on 432 Hz:

```text
Reference offset    31.8 cents (drum A4=440.0 Hz vs app A4=432 Hz)
Drum spread       + 20.0 cents (worst tongue that passes QC)
Worst case          51.8 cents
App tolerance       35.0 cents
Margin             -16.8 cents  -> AT RISK
```

## Field check

The 35-cent tolerance comes from the studio's handover notes. A tone-generator test on app version 1.09 (Practice mode, Mini C, tongue 1 / C5, phone 30 cm from a laptop speaker) accepted 513.7 Hz, 523.3 Hz (+32 cents) and 529.1 Hz (+51 cents), and rejected a wrong note (G5). Practice mode is therefore looser than the documented number; Scoring mode is untested. Run `budget` with the tolerance you measure, not the one in a document.

## How it fits the workflow

1. Content author runs `check` before every upload.
2. Songbook designer gets the CSV report before every print file.
3. A new drum type in the admin panel ships with its entry in `DRUMS`.

## Tests

```bash
python -m pytest -q
```

## Limits

- Checks pitch and file structure, not rhythm, tempo or arrangement quality.
- Demo melodies are written by hand from public-domain tunes; they are not production content.
- `convert` works only between drums with the same number of tongues.

## License

Apache-2.0
