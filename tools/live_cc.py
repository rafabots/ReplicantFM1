#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Make a one-bar CC envelope for Live. Never open a MIDI port."""
import argparse
import subprocess
from pathlib import Path

import mido

# Use a separate MIX channel to keep its filter alias away from the 101.
CHANNELS = {"909": 10, "101": 1, "303A": 2, "303B": 3, "Break": 4, "Mix": 16}
DRUMS = "BD SD LT MT HT RS CP CH OH CR RD".split()


def controls(binary):
    rows = subprocess.check_output([str(binary), "--map"], text=True).splitlines()
    if not rows or rows.pop() != "midicc: all ok":
        raise ValueError("MIDI CC self-test failed")
    for row in rows:
        role, number, voice, name = row.split("\t")
        part = list(CHANNELS)[int(role)]
        cc = int(number)
        if part == "909" and cc >= 20 and cc not in (91, 93):
            name = DRUMS[int(voice)] + " " + name
        yield part, cc, name


def make_clip(part, cc, start, end):
    song = mido.MidiFile(type=0, ticks_per_beat=480)
    track = song.add_track(f"{part} CC{cc}")
    for step in range(96):
        value = round(start + (end - start) * step / 95)
        track.append(mido.Message("control_change", channel=CHANNELS[part] - 1,
                                  control=cc, value=value, time=20 if step else 0))
    track.append(mido.MetaMessage("end_of_track", time=20))
    return song


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=Path("build/host/midicc_test"))
    parser.add_argument("--list", action="store_true")
    parser.add_argument("part", nargs="?", choices=CHANNELS)
    parser.add_argument("cc", nargs="?", type=int)
    parser.add_argument("start", nargs="?", type=int)
    parser.add_argument("end", nargs="?", type=int)
    parser.add_argument("output", nargs="?", type=Path)
    args = parser.parse_args()
    table = list(controls(args.engine))
    if args.list:
        for part, cc, name in table:
            print(f"{part:5} ch {CHANNELS[part]:2} CC {cc:3}  {name}")
        return
    if not any((part, cc) == (args.part, args.cc) for part, cc, _ in table):
        parser.error("choose a canonical part and CC from --list")
    if args.start not in range(128) or args.end not in range(128) or not args.output:
        parser.error("provide start and end values in 0..127 and an output path")
    with args.output.open("xb") as out:
        make_clip(args.part, args.cc, args.start, args.end).save(file=out)


if __name__ == "__main__":
    main()
