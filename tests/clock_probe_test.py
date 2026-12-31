# SPDX-License-Identifier: GPL-3.0-only
import csv
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import clock_probe as probe


class ClockTest(unittest.TestCase):
    def test_stats(self):
        s = probe.stats(range(1, 101))
        self.assertEqual([s["p50"], s["p95"], s["p99"]], [50, 95, 99])
        self.assertAlmostEqual(s["sd"], 28.8660700477)

    def test_change_and_gap(self):
        rows = [(t * 1000000, "clock") for t in [0, 19, 40, 60, 660, 685, 710]]
        report, phase = probe.analyze(rows, 125, 0, 4)
        self.assertEqual(phase, [0, -1, 0, 0])
        self.assertEqual(report["window"]["absolute_interval_error_ms"]["p50"], 1)
        self.assertEqual(probe.analyze(rows, 125)[0]["window"]["long_intervals"], 1)
        self.assertEqual(probe.analyze(rows, 100, 4)[1], [0, 0, 0])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.svg"
            probe.plot(path, phase)
            ET.parse(path)

    def test_synthetic_hour(self):
        rows = ((i * 20000000 + [0, 1000000, -1000000, 0][i % 4], "clock")
                for i in range(180001))
        window = probe.analyze(rows, 125)[0]["window"]
        intervals = window["interval_ms"]
        self.assertEqual([intervals[k] for k in ("p50", "p95", "p99")], [20, 21, 21])
        self.assertAlmostEqual(intervals["sd"], 1.22474487139)
        self.assertEqual(window["final_phase_error_ms"], 0)

    def test_transport(self):
        rows = [(i * 1000000, e) for i, e in enumerate(
            "start clock note note stop continue stop note continue note clock".split())]
        result = probe.analyze(rows, 120)[0]["full_capture"]
        self.assertEqual(result["transport"]["continue"], 2)
        self.assertEqual(result["first_note_ms"]["start"]["p50"], 2)
        self.assertEqual(result["first_note_ms"]["continue"]["n"], 1)

    def test_invalid(self):
        for stamps in ([], [0], [2, 1]):
            with self.assertRaises(ValueError):
                probe.analyze([(t, "clock") for t in stamps], 120)

    def test_passive_capture(self):
        class Input:
            def get_ports(self):
                return ["ref", "return"]

            def ignore_types(self, **options):
                self.timing = options["timing"]

            def set_callback(self, callback, role):
                self.receive = lambda data: callback((data, 0), role)

            def open_port(self, index):
                if not self.timing:
                    self.receive([0xf8])
                for message in ([0x90, 36, 100], [0x99, 36, 0], [0x99, 36, 100]):
                    self.receive(message)

            def close_port(self):
                pass

        with tempfile.TemporaryDirectory() as d, patch.dict(sys.modules, {"rtmidi": SimpleNamespace(MidiIn=Input)}):
            path = Path(d) / "trace.csv"
            probe.capture(SimpleNamespace(file=path, reference="ref", response="return",
                                          channel=10, note=36, seconds=0))
            with path.open() as f:
                self.assertEqual([r["event"] for r in csv.DictReader(f)], ["clock", "note"])


if __name__ == "__main__":
    unittest.main()
