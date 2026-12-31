# SPDX-License-Identifier: GPL-3.0-only
import io
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import fm1_ping as ping


class PingTest(unittest.TestCase):
    def setUp(self):
        self.midi = MagicMock()
        self.midi.get_input_names.return_value = ["test"]
        self.midi.get_output_names.return_value = ["test"]
        self.file = io.StringIO()

    def test_duplicate(self):
        self.midi.get_output_names.return_value *= 2
        with self.assertRaises(ValueError):
            ping.measure(self.midi, "test", 1, self.file)
        self.midi.open_input.assert_not_called()

    @patch.object(ping.time, "sleep")
    def test_reply(self, sleep):
        def send(request):
            receive = self.midi.open_input.call_args.kwargs["callback"]
            receive(SimpleNamespace(type="clock"))
            receive(SimpleNamespace(type="sysex", data=ping.PING + (1,)))
            receive(SimpleNamespace(type="sysex", data=ping.PING + (0,)))

        self.midi.open_output.return_value.__enter__.return_value.send.side_effect = send
        with patch.object(ping.time, "monotonic_ns", side_effect=[0, 1, 2, 3000000]):
            report = ping.measure(self.midi, "test", 1, self.file)
        self.assertEqual(report["p50"], 3)
        self.assertIn("0,3000000,3.0", self.file.getvalue())
        self.midi.Message.assert_called_once_with("sysex", data=(125, 70, 76, 25))


if __name__ == "__main__":
    unittest.main()
