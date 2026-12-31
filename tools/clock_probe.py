# SPDX-License-Identifier: GPL-3.0-only
"""Passive MIDI Clock probe. See docs/clock-probe.md."""
import argparse
import csv
from contextlib import ExitStack
import json
import math
import statistics
import time

EVENTS = {0xF8: "clock", 0xFA: "start", 0xFB: "continue", 0xFC: "stop"}


def capture(args):
    import rtmidi

    if args.reference == args.response:
        raise ValueError("choose distinct inputs")
    rows = []

    def receive(packet, role):
        stamp = time.monotonic_ns()
        data, _ = packet
        if role == "reference" and data[0] in EVENTS:
            rows.append((stamp, EVENTS[data[0]]))
        elif role == "response" and len(data) == 3 and data[0] == 0x90 + args.channel - 1:
            if data[1] == args.note and data[2]:
                rows.append((stamp, "note"))

    with ExitStack() as stack:
        for role in ("reference", "response"):
            name = getattr(args, role)
            if name is None:
                continue
            port = rtmidi.MidiIn()
            ports = port.get_ports()
            if ports.count(name) != 1:
                raise ValueError(f"need one input named {name!r}, found {ports}")
            port.ignore_types(sysex=True, timing=False, active_sense=True)
            port.set_callback(receive, role)
            port.open_port(ports.index(name))
            stack.callback(port.close_port)
        with open(args.file, "x", newline="") as out:
            print("Ready. Ctrl-C ends capture.")
            try:
                time.sleep(args.seconds)
            except KeyboardInterrupt:
                pass
            stack.close()
            writer = csv.writer(out)
            writer.writerow(["time_ns", "event"])
            writer.writerows(sorted(rows, key=lambda row: row[0]))
    print(len(rows), "events")


def stats(values):
    if not values:
        return {"n": 0}
    samples = sorted(values)
    result = {"n": len(samples), "sd": statistics.pstdev(samples)}
    for p in (50, 95, 99):
        result[f"p{p}"] = samples[math.ceil(p * len(samples) / 100) - 1]
    return result


def analyze(rows, bpm, first=0, count=None):
    if not math.isfinite(bpm) or bpm <= 0 or first < 0 or (count is not None and count < 2):
        raise ValueError("need positive BPM, first >= 0 and at least two ticks")
    ticks = []
    pending = None
    delays = {"start": [], "continue": []}
    counts = {"start": 0, "continue": 0, "stop": 0}
    last = -1
    for stamp, event in rows:
        if stamp < last or stamp < 0:
            raise ValueError("timestamps must be nonnegative and ordered")
        last = stamp
        if event == "clock":
            ticks.append(stamp)
        elif event in counts:
            counts[event] += 1
            pending = (stamp, event) if event != "stop" else None
        elif event == "note":
            if pending:
                origin, command = pending
                delays[command].append((stamp - origin) / 1e6)
                pending = None
        else:
            raise ValueError(f"unknown event {event!r}")

    window = ticks[first:] if count is None else ticks[first:first + count]
    if len(window) < 2 or (count is not None and len(window) != count):
        raise ValueError("insufficient clock ticks for this window")
    period = 2500 / bpm  # 60,000 ms / 24 PPQN
    intervals = [(b - a) / 1e6 for a, b in zip(window, window[1:])]
    phase = [(t - window[0]) / 1e6 - i * period for i, t in enumerate(window)]
    report = {
        "window": {"first_tick": first, "ticks": len(window), "target_bpm": bpm,
                   "elapsed_ms": (window[-1] - window[0]) / 1e6,
                   "interval_ms": stats(intervals),
                   "absolute_interval_error_ms": stats([abs(x - period) for x in intervals]),
                   "final_phase_error_ms": phase[-1],
                   "long_intervals": sum(x > 1.5 * period for x in intervals),
                   "max_interval_ms": max(intervals)},
        "full_capture": {"ticks": len(ticks), "transport": counts,
                         "first_note_ms": {key: stats(v) for key, v in delays.items()}},
    }
    return report, phase


def plot(path, phase):
    lo, hi = min(phase), max(phase)
    # Preserve both extremes per pixel in long captures.
    width = 960
    stride = math.ceil(len(phase) / width)
    with open(path, "x") as out:
        print('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 320">', file=out)
        print('<rect width="100%" height="100%" fill="white"/>', file=out)
        print(f'<text x="20" y="24">Phase error (ms), {lo:.6g} to {hi:.6g}, '
              f'{len(phase)} ticks, {stride} per column</text>', file=out)
        for i in range(0, len(phase), stride):
            bucket = phase[i:i + stride]
            x = 20 + width * i / len(phase)
            scale = 240 / (hi - lo) if hi > lo else 0
            y = 285 - (max(bucket) - lo) * scale
            height = (max(bucket) - min(bucket)) * scale
            print(f'<path stroke="navy" d="M{x:.2f} {y:.2f}v{max(1,height):.2f}"/>', file=out)
        print("</svg>", file=out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    record = commands.add_parser("capture")
    record.add_argument("file")
    record.add_argument("reference")
    record.add_argument("--seconds", type=float, default=60)
    record.add_argument("--response")
    record.add_argument("--channel", type=int, choices=range(1, 17))
    record.add_argument("--note", type=int)
    read = commands.add_parser("analyze")
    read.add_argument("file")
    read.add_argument("bpm", type=float)
    read.add_argument("--first", type=int, default=0)
    read.add_argument("--count", type=int)
    read.add_argument("--svg")
    args = parser.parse_args()
    if args.command == "capture":
        if args.response and (args.channel is None or args.note not in range(128)):
            parser.error("response needs --channel and --note (0-127)")
        if not math.isfinite(args.seconds) or args.seconds <= 0:
            parser.error("invalid duration")
        capture(args)
    else:
        with open(args.file, newline="") as source:
            reader = csv.DictReader(source)
            rows = ((int(r["time_ns"]), r["event"]) for r in reader)
            report, phase = analyze(rows, args.bpm, args.first, args.count)
        if args.svg:
            plot(args.svg, phase)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
