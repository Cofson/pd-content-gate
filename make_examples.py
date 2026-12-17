#!/usr/bin/env python3
"""Builds example MIDI files to demonstrate the gate (melodies only, written
by hand from the public-domain tunes; not production content)."""
import sys
from pathlib import Path
import mido
from content_gate import to_midi

MELODIES = {
    # name: (key, notes) written for the C Mini range unless noted
    "mary_had_a_little_lamb_C": "E5 D5 C5 D5 E5 E5 E5 D5 D5 D5 E5 G5 G5",
    "happy_birthday_C": "G4 G4 A4 G4 C5 B4 G4 G4 A4 G4 D5 C5 G4 G4 G5 E5 C5 B4 A4 F5 F5 E5 C5 D5 C5",
    "jingle_bells_C": "E5 E5 E5 E5 E5 E5 E5 G5 C5 D5 E5 F5 F5 F5 F5 F5 E5 E5 E5 E5 D5 D5 E5 D5 G5",
    "we_wish_you_C": "G4 C5 C5 D5 C5 B4 A4 A4 A4 D5 D5 E5 D5 C5 B4 G4 G4 E5 E5 F5 E5 D5 C5 A4 G4 G4 A4 D5 B4 C5",
    # Plus versions in D major, A3-D5 range
    "happy_birthday_D_plus": "A3 A3 B3 A3 D4 C#4 A3 A3 B3 A3 E4 D4 A3 A3 A4 F#4 D4 C#4 B3 G4 G4 F#4 D4 E4 D4",
    "jingle_bells_D_plus": "F#4 F#4 F#4 F#4 F#4 F#4 F#4 A4 D4 E4 F#4 G4 G4 G4 G4 G4 F#4 F#4 F#4 F#4 E4 E4 F#4 E4 A4",
    "we_wish_you_D_plus": "A3 D4 D4 E4 D4 C#4 B3 B3 B3 E4 E4 F#4 E4 D4 C#4 A3 A3 F#4 F#4 G4 F#4 E4 D4 B3 A3 A3 B3 E4 C#4 D4",
}


def write(path: Path, notes: str, tempo_track: bool = False):
    mid = mido.MidiFile(type=1 if tempo_track else 0)
    t = mido.MidiTrack()
    mid.tracks.append(t)
    for n in notes.split():
        t.append(mido.Message("note_on", note=to_midi(n), velocity=80, time=0))
        t.append(mido.Message("note_off", note=to_midi(n), velocity=0, time=240))
    if tempo_track:
        mid.tracks.insert(0, mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=500000)]))
    mid.save(path)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "examples")
    (out / "mini_c").mkdir(parents=True, exist_ok=True)
    (out / "plus").mkdir(parents=True, exist_ok=True)
    for name, notes in MELODIES.items():
        folder = out / ("plus" if name.endswith("_plus") else "mini_c")
        write(folder / f"{name}.mid", notes)
    # A typical export mistake: a separate tempo track.
    write(out / "mini_c" / "mary_two_tracks_C.mid", MELODIES["mary_had_a_little_lamb_C"], tempo_track=True)
    print(f"Examples written to {out}/")
