"""Tests for content_gate. Run: python -m pytest -q"""
from pathlib import Path

import mido
import pytest

import content_gate as cg


def write_song(path: Path, notes, tempo_track=False):
    mid = mido.MidiFile(type=1 if tempo_track else 0)
    track = mido.MidiTrack()
    for n in notes:
        num = cg.to_midi(n)
        track.append(mido.Message("note_on", note=num, velocity=80, time=0))
        track.append(mido.Message("note_off", note=num, velocity=0, time=240))
    mid.tracks.append(track)
    if tempo_track:
        mid.tracks.insert(0, mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=500000)]))
    mid.save(path)
    return path


def test_note_names_round_trip():
    assert cg.to_midi("C4") == 60
    assert cg.to_midi("F#5") == 78
    assert cg.to_name(78) == "F#5"


def test_mini_c_to_d_is_a_whole_tone_for_every_tongue():
    pairs = zip(cg.DRUM_NOTES["mini_c"], cg.DRUM_NOTES["mini_d"])
    assert all(d - c == 2 for c, d in pairs)


def test_playable_song_passes(tmp_path):
    f = write_song(tmp_path / "mary.mid", ["E5", "D5", "C5", "D5", "E5", "G5"])
    assert cg.check_file(f, "mini_c").ok


def test_out_of_range_notes_are_listed(tmp_path):
    f = write_song(tmp_path / "hb.mid", ["G4", "B4", "F5", "F5"])
    res = cg.check_file(f, "mini_c")
    assert not res.ok
    assert res.bad_notes == {cg.to_midi("B4"): 1, cg.to_midi("F5"): 2}


def test_extra_tempo_track_fails(tmp_path):
    f = write_song(tmp_path / "two.mid", ["C5", "D5"], tempo_track=True)
    res = cg.check_file(f, "mini_c")
    assert not res.ok
    assert any("tracks" in e for e in res.errors)


def test_convert_produces_valid_d_major_song(tmp_path):
    src = write_song(tmp_path / "c.mid", ["G4", "C5", "E5", "C6"])
    res = cg.convert_file(src, tmp_path / "out" / "d.mid", "mini_c", "mini_d")
    assert res.ok
    notes = [m.note for m in mido.MidiFile(tmp_path / "out" / "d.mid").tracks[0]
             if m.type == "note_on"]
    assert [cg.to_name(n) for n in notes] == ["A4", "D5", "F#5", "D6"]


def test_convert_refuses_a_broken_source(tmp_path):
    src = write_song(tmp_path / "bad.mid", ["C5", "F5"])
    res = cg.convert_file(src, tmp_path / "out" / "bad.mid", "mini_c", "mini_d")
    assert not res.ok
    assert not (tmp_path / "out" / "bad.mid").exists()


@pytest.mark.parametrize("drum_ref,spread,expected", [
    (432, 20, 0),   # matching reference: 15 cents margin
    (440, 20, 1),   # 440 Hz drum: margin -16.8 cents
    (440, 0, 1),    # 440 Hz drum, perfect tongues: margin 3.2 cents, below 10
])
def test_budget(drum_ref, spread, expected, capsys):
    rc = cg.main(["budget", "--drum-ref", str(drum_ref), "--drum-spread", str(spread)])
    assert rc == expected
