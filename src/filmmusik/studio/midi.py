"""Tiny Standard-MIDI-File reader (stdlib only).

Turns the MIDI that LilyPond writes into JSON for the studio: tempo map, bar
starts, and per track its name, channel, program and notes in seconds.
"""

from __future__ import annotations

import struct
from pathlib import Path

GM_DRUM_CHANNEL = 9


def _varlen(data: bytes, i: int) -> tuple[int, int]:
    value = 0
    while True:
        b = data[i]
        i += 1
        value = (value << 7) | (b & 0x7F)
        if not b & 0x80:
            return value, i


def _read_track(data: bytes) -> list[tuple[int, str, tuple]]:
    """Events as (absolute tick, kind, payload)."""
    events: list[tuple[int, str, tuple]] = []
    i, tick, status = 0, 0, 0
    while i < len(data):
        delta, i = _varlen(data, i)
        tick += delta
        b = data[i]
        if b == 0xFF:  # meta
            mtype = data[i + 1]
            length, i = _varlen(data, i + 2)
            payload = data[i:i + length]
            i += length
            events.append((tick, "meta", (mtype, payload)))
            continue
        if b in (0xF0, 0xF7):  # sysex
            length, i = _varlen(data, i + 1)
            i += length
            continue
        if b & 0x80:
            status = b
            i += 1
        kind, ch = status & 0xF0, status & 0x0F
        if kind in (0xC0, 0xD0):
            events.append((tick, "ch", (kind, ch, data[i], 0)))
            i += 1
        else:
            events.append((tick, "ch", (kind, ch, data[i], data[i + 1])))
            i += 2
    return events


def read(path: Path) -> dict:
    raw = path.read_bytes()
    if raw[:4] != b"MThd":
        raise ValueError("keine MIDI-Datei")
    hlen = struct.unpack(">I", raw[4:8])[0]
    _fmt, ntracks, division = struct.unpack(">HHH", raw[8:14])
    if division & 0x8000:
        raise ValueError("SMPTE-Zeitbasis wird nicht unterstützt")
    ppq = division
    pos = 8 + hlen
    tracks_raw = []
    for _ in range(ntracks):
        if raw[pos:pos + 4] != b"MTrk":
            break
        length = struct.unpack(">I", raw[pos + 4:pos + 8])[0]
        tracks_raw.append(_read_track(raw[pos + 8:pos + 8 + length]))
        pos += 8 + length

    # tempo map and time signatures (may be in any track)
    tempos: list[tuple[int, int]] = []  # (tick, microseconds per quarter)
    timesigs: list[tuple[int, int, int]] = []  # (tick, num, den)
    end_tick = 0
    for events in tracks_raw:
        for tick, kind, p in events:
            end_tick = max(end_tick, tick)
            if kind == "meta" and p[0] == 0x51:
                tempos.append((tick, int.from_bytes(p[1], "big")))
            elif kind == "meta" and p[0] == 0x58:
                timesigs.append((tick, p[1][0], 2 ** p[1][1]))
    tempos = sorted(set(tempos)) or [(0, 500000)]
    if tempos[0][0] != 0:
        tempos.insert(0, (0, 500000))
    timesigs = sorted(set(timesigs)) or [(0, 4, 4)]

    # tick -> seconds via the tempo map
    segs = []  # (start tick, start sec, sec per tick)
    sec = 0.0
    for n, (tick, us) in enumerate(tempos):
        if n:
            prev_tick, prev_sec, spt = segs[-1]
            sec = prev_sec + (tick - prev_tick) * spt
        segs.append((tick, sec, us / 1e6 / ppq))

    def to_sec(tick: int) -> float:
        for s_tick, s_sec, spt in reversed(segs):
            if tick >= s_tick:
                return s_sec + (tick - s_tick) * spt
        return 0.0

    # bar starts
    bars = []
    tick, ts_i = 0, 0
    while tick < end_tick and len(bars) < 10000:
        while ts_i + 1 < len(timesigs) and timesigs[ts_i + 1][0] <= tick:
            ts_i += 1
        _, num, den = timesigs[ts_i]
        bars.append({"tick": tick, "sec": round(to_sec(tick), 4), "num": num, "den": den})
        tick += int(num * ppq * 4 / den)

    tracks = []
    for index, events in enumerate(tracks_raw):
        name = instrument = None
        channel = program = None
        open_notes: dict[tuple[int, int], tuple[int, int]] = {}
        notes = []
        for tick, kind, p in events:
            if kind == "meta":
                mtype, payload = p
                text = payload.decode("latin-1", errors="replace").strip()
                if mtype == 0x03 and text:
                    name = text
                elif mtype == 0x04 and text:
                    instrument = text
                continue
            k, ch, a, b = p
            if channel is None and k in (0x90, 0x80, 0xC0):
                channel = ch
            if k == 0xC0:
                program = a
            elif k == 0x90 and b > 0:
                open_notes[(ch, a)] = (tick, b)
            elif k == 0x80 or (k == 0x90 and b == 0):
                start = open_notes.pop((ch, a), None)
                if start:
                    s = to_sec(start[0])
                    notes.append([round(s, 4), round(to_sec(tick) - s, 4), a, start[1]])
        if channel is None:  # conductor track (tempo, time signature only)
            continue
        notes.sort()
        tracks.append({
            "index": index,
            "name": name,
            "instrument": instrument,
            "channel": channel,
            "program": program,
            "drums": channel == GM_DRUM_CHANNEL,
            "notes": notes,
        })

    duration = max((n[0] + n[1] for t in tracks for n in t["notes"]), default=0.0)
    return {
        "ppq": ppq,
        "duration": round(duration, 3),
        # q: position in quarter notes, so the score can turn note times (whole notes) into seconds
        "tempos": [{"sec": round(to_sec(t), 4), "bpm": round(60e6 / us, 2), "q": round(t / ppq, 4)} for t, us in tempos],
        "bars": [b for b in bars if b["sec"] < duration + 0.01],
        "tracks": tracks,
    }
