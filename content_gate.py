#!/usr/bin/env python3
"""Panda Drum content gate.

Checks song MIDI files against the drum they will be uploaded for, before
anyone opens the admin panel, and converts C-major Mini songs to the
D-major Mini. It stops three problems found in release 1.10 planning:

  1. Songs that the admin panel will reject (extra tracks, notes the drum
     does not have) are found days before the print and upload deadlines,
     not on upload day.
  2. Agreed song lists ("these three songs go into every Starter book")
     are checked against every drum before anyone commits to them.
  3. Recognition tolerance vs. drum tuning is written down as arithmetic,
     not as three different numbers in three conversations.

Usage
  python content_gate.py check   SONG.mid [SONG2.mid ...] --drum mini_d
  python content_gate.py check   songs/ --drum mini_c --csv report.csv
  python content_gate.py convert songs_c/ --to mini_d --out songs_d/
  python content_gate.py budget  --app-tolerance 35 --drum-spread 20 \
                                 --app-ref 432 --drum-ref 432

Exit code is 0 only when every file passes, so it can run in CI or as a
pre-upload step.

Drum note lists come from the admin panel table (Exhibit B). Keep DRUMS
below identical to the admin panel; the gate is only as good as that copy.
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    import mido
except ImportError:  # pragma: no cover
    sys.exit("Needs mido: pip install mido")

NOTE_INDEX = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6,
              "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
INDEX_NOTE = {v: k for k, v in NOTE_INDEX.items()}


def to_midi(name: str) -> int:
    """'F#5' -> 78. MIDI 60 is C4."""
    pitch, octave = name[:-1], int(name[-1])
    return 12 * (octave + 1) + NOTE_INDEX[pitch]


def to_name(num: int) -> str:
    return f"{INDEX_NOTE[num % 12]}{num // 12 - 1}"


# Admin panel drum types, low to high. Same order matters for conversion.
DRUMS = {
    "mini_c": "G4 A4 C5 D5 E5 G5 A5 C6",
    "mini_d": "A4 B4 D5 E5 F#5 A5 B5 D6",
    "plus":   "A3 B3 C#4 D4 E4 F#4 G4 A4 B4 C#5 D5",
    "pro":    "F#3 G3 A3 B3 C#4 D4 E4 F#4 G4 A4 B4 C#5 D5 E5 F#5",
}
DRUM_NOTES = {k: [to_midi(n) for n in v.split()] for k, v in DRUMS.items()}


@dataclass
class Result:
    path: Path
    drum: str
    tracks: int = 0
    note_tracks: int = 0
    notes: int = 0
    bad_notes: dict = field(default_factory=dict)  # midi number -> count
    errors: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors and not self.bad_notes

    def summary(self) -> str:
        if self.ok:
            return f"PASS  {self.path.name}  [{self.drum}] {self.notes} notes"
        parts = list(self.errors)
        if self.bad_notes:
            listed = ", ".join(f"{to_name(n)} x{c}"
                               for n, c in sorted(self.bad_notes.items()))
            parts.append(f"notes not on this drum: {listed}")
        return f"FAIL  {self.path.name}  [{self.drum}] " + "; ".join(parts)


def note_ons(track):
    return [m.note for m in track
            if m.type == "note_on" and m.velocity > 0]


def check_file(path: Path, drum: str) -> Result:
    res = Result(path, drum)
    try:
        mid = mido.MidiFile(path)
    except Exception as exc:  # corrupt or not MIDI
        res.errors.append(f"cannot read MIDI ({exc})")
        return res
    res.tracks = len(mid.tracks)
    allowed = set(DRUM_NOTES[drum])
    for track in mid.tracks:
        notes = note_ons(track)
        if notes:
            res.note_tracks += 1
        res.notes += len(notes)
        for n in notes:
            if n not in allowed:
                res.bad_notes[n] = res.bad_notes.get(n, 0) + 1
    # The admin panel rejects more than one track, including a separate
    # tempo track that many editors add by default.
    if res.tracks != 1:
        res.errors.append(f"{res.tracks} tracks (admin panel needs exactly 1)")
    if res.notes == 0:
        res.errors.append("no notes")
    return res


def convert_file(src: Path, dst: Path, src_drum: str, dst_drum: str) -> Result:
    """Map tongue i of the source drum to tongue i of the target drum.

    For mini_c -> mini_d this is exactly +2 semitones for every tongue, so
    the melody and the tongue pattern a child learned stay the same.
    Any note that is not on the source drum is refused, never guessed.
    """
    a, b = DRUM_NOTES[src_drum], DRUM_NOTES[dst_drum]
    if len(a) != len(b):
        raise SystemExit(f"{src_drum} and {dst_drum} have different tongue "
                         "counts; convert by arrangement, not by script")
    mapping = dict(zip(a, b))
    pre = check_file(src, src_drum)
    if not pre.ok:
        pre.errors.insert(0, "source fails its own drum check, not converted")
        return pre
    mid = mido.MidiFile(src)
    for track in mid.tracks:
        for msg in track:
            if msg.type in ("note_on", "note_off"):
                msg.note = mapping[msg.note]
    dst.parent.mkdir(parents=True, exist_ok=True)
    mid.save(dst)
    return check_file(dst, dst_drum)


def collect(paths):
    out = []
    for p in map(Path, paths):
        if p.is_dir():
            out += sorted(x for x in p.rglob("*") if x.suffix.lower() in (".mid", ".midi"))
        else:
            out.append(p)
    return out


def cents(f1: float, f2: float) -> float:
    return 1200 * math.log2(f1 / f2)


def cmd_budget(args) -> int:
    offset = abs(cents(args.drum_ref, args.app_ref))
    worst = offset + args.drum_spread
    margin = args.app_tolerance - worst
    print(f"Reference offset   {offset:5.1f} cents "
          f"(drum A4={args.drum_ref} Hz vs app A4={args.app_ref} Hz)")
    print(f"Drum spread       +{args.drum_spread:5.1f} cents (worst tongue that passes QC)")
    print(f"Worst case         {worst:5.1f} cents")
    print(f"App tolerance      {args.app_tolerance:5.1f} cents")
    status = "OK" if margin >= args.min_margin else "AT RISK"
    print(f"Margin             {margin:5.1f} cents  -> {status} "
          f"(needs >= {args.min_margin} for phone mics and room noise)")
    return 0 if status == "OK" else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="check files against one drum")
    c.add_argument("paths", nargs="+")
    c.add_argument("--drum", required=True, choices=DRUMS)
    c.add_argument("--csv", help="also write a CSV report")

    v = sub.add_parser("convert", help="convert songs between same-size drums")
    v.add_argument("paths", nargs="+")
    v.add_argument("--from", dest="src", default="mini_c", choices=DRUMS)
    v.add_argument("--to", dest="dst", default="mini_d", choices=DRUMS)
    v.add_argument("--out", required=True)
    v.add_argument("--csv")

    b = sub.add_parser("budget", help="tuning vs. recognition tolerance")
    b.add_argument("--app-tolerance", type=float, default=35)
    b.add_argument("--drum-spread", type=float, default=20)
    b.add_argument("--app-ref", type=float, default=432)
    b.add_argument("--drum-ref", type=float, default=432)
    b.add_argument("--min-margin", type=float, default=10)

    args = ap.parse_args(argv)
    if args.cmd == "budget":
        return cmd_budget(args)

    files = collect(args.paths)
    if not files:
        print("No .mid files found.")
        return 1
    results = []
    for f in files:
        if args.cmd == "check":
            results.append(check_file(f, args.drum))
        else:
            dst = Path(args.out) / f.name
            results.append(convert_file(f, dst, args.src, args.dst))
    for r in results:
        print(r.summary())
    failed = sum(not r.ok for r in results)
    print(f"\n{len(results) - failed}/{len(results)} pass")

    if args.csv:
        with open(args.csv, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["file", "drum", "result", "tracks", "notes", "problems"])
            for r in results:
                w.writerow([r.path.name, r.drum, "PASS" if r.ok else "FAIL",
                            r.tracks, r.notes, r.summary().split("] ", 1)[-1]])
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
