# SPDX-License-Identifier: GPL-3.0-only
"""Measure the editor PING round trip. See docs/clock-probe.md."""
import argparse
import csv
import json
import queue
import time

from clock_probe import stats

PING = (0x7D, 0x46, 0x4C, 25)


def measure(midi, port, count, file):
    for ports in (midi.get_input_names(), midi.get_output_names()):
        if ports.count(port) != 1:
            raise ValueError("need one matching input and output")
    replies = queue.Queue()

    def receive(message):
        stamp = time.monotonic_ns()
        if message.type == "sysex" and tuple(message.data) == PING + (0,):
            replies.put(stamp)

    request = midi.Message("sysex", data=PING)
    writer = csv.writer(file)
    writer.writerow(["send_ns", "receive_ns", "rtt_ms"])
    samples = []
    with midi.open_input(port, callback=receive), midi.open_output(port) as output:
        time.sleep(0.5)
        for _ in range(count):
            start = time.monotonic_ns()
            output.send(request)
            try:
                end = replies.get(timeout=1)
            except queue.Empty:
                raise TimeoutError(f"no PING reply after {len(samples)} samples") from None
            if end < start:
                raise ValueError("unexpected PING before request")
            samples.append((end - start) / 1e6)
            writer.writerow([start, end, samples[-1]])
            time.sleep(0.037)
    return stats(samples)


if __name__ == "__main__":
    import mido

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--port", default="X0X FM-1")
    parser.add_argument("--count", type=int, default=500)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    with open(args.file, "x", newline="") as out:
        print(json.dumps(measure(mido, args.port, args.count, out)))
