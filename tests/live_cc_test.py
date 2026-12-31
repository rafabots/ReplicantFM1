# SPDX-License-Identifier: GPL-3.0-only
import io
import sys
import unittest
from pathlib import Path

import mido

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from live_cc import controls, make_clip


class LiveTest(unittest.TestCase):
    def test_map_and_clips(self):
        table = {(p, cc): name for p, cc, name in controls(Path("build/host/midicc_test"))}
        self.assertEqual(len(table), 118)
        self.assertNotIn(("909", 75), table)
        self.assertEqual(table["909", 76].lower(), "cp tail")
        self.assertEqual(table["101", 74], "Cutoff")
        for (part, cc) in table:
            channel = {"909": 10, "101": 1, "303A": 2, "303B": 3, "Break": 4, "Mix": 16}[part]
            buf = io.BytesIO()
            make_clip(part, cc, 127, 0).save(file=buf)
            buf.seek(0)
            song = mido.MidiFile(file=buf)
            track = song.tracks[0]
            events = [m for m in track if not m.is_meta]
            self.assertEqual(sum(m.time for m in track), 4 * song.ticks_per_beat)
            self.assertGreater(track[-1].time, 0)
            self.assertEqual(len(events), 96)
            self.assertTrue(all(m.type == "control_change" and m.control == cc
                                and m.channel == channel - 1 for m in events))
            self.assertEqual((events[0].value, events[-1].value), (127, 0))


if __name__ == "__main__":
    unittest.main()
