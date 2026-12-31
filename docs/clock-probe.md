# MIDI Clock bench

## Offline checks

Run from the repository root. Only the live capture needs python-rtmidi.

```sh
mkdir -p build/host
cc -O2 -ffp-contract=off -Wall -Wextra -o build/host/seq_test tests/host/seq_test.c \
  firmware/src/seq/sequencer.c firmware/src/seq/tb3po.c firmware/src/seq/pattern.c
build/host/seq_test
python3 tests/clock_probe_test.py
```

The sequencer test drives the real C code in sample time at 44.1 kHz.
It checks 24 clocks per quarter, swing, Continue, jitter and tempo changes.
The recovery test pauses a 125 BPM clock, checks the half-second boundary
and resumes at 150 BPM. It checks 16 kicks per bar for 2,250 bars (one
simulated hour). This checks counts, not the timing of every kick.

The separate synthetic Python hour adds repeating offsets of 0, +1, -1, 0 ms
to a 125 BPM grid. Its 180,000 intervals have p50/p95/p99 of 20/21/21 ms,
population SD 1.225 ms and final phase error 0 ms. These are fixture values.
Neither test measures a physical unit or Ableton Live.

## Capture with Live as master

Use a test set and a spare pattern. Record firmware, host and Live versions,
MIDI routes, sync offsets, audio rate and buffer, load and power mode.
Keep traces local. The probe opens inputs only. Use exact port names.

```sh
python3 -c 'import rtmidi; print(rtmidi.MidiIn().get_ports())'
python3 tools/clock_probe.py capture build/session.csv "REFERENCE INPUT" \
  --response "FM-1 INPUT" --channel 10 --note 36 --seconds 3600
python3 tools/clock_probe.py analyze build/session.csv 125 --svg build/phase.svg
python3 tools/clock_probe.py analyze build/session.csv 125 --first 24 --count 96
```

1. Enable Sync out to a virtual MIDI bus. Use this bus as the reference
   input. Disable Sync in and track monitoring on return paths in Live.
   Never send the returned notes back to the device. Omit the three
   response options for a source-only baseline.
2. Repeat with a MIDI interface output connected to its own input in place
   of the virtual bus. This includes both directions of the interface.
   For a closer reference, split one physical clock feed to the reference
   input and the FM-1 MIDI input with a suitable thru box. Alternatively
   send a second Live Sync output over USB to the FM-1. Separate Live
   outputs can have different scheduling offsets. Label this configuration.
3. For ReplicantFM1, use CLOCK OUT off and NOTES OUT on, a kick on each
   sixteenth, no swing or probability changes, 909 channel 10 (kick 36).
   Confirm the actual firmware, channel and note before using these settings.
   Start capture before playback and stop it after transport stops.
4. Run at 125 BPM for an hour. Compare successive five-minute windows
   (15,000 intervals, 15,001 ticks, advance by 15,000). Repeat under load.
   In separate runs switch 125 to 150 BPM and back at known bar boundaries,
   interrupt clocks for 250 and 750 ms without Stop, and repeat Start,
   Stop and Continue at least 100 times each. Verify the actual commands
   in CSV. Some transports restart instead of sending Continue. Inspect
   note timestamps during gaps and after Stop, and check the return to six
   ticks per kick after recovery. Do not infer lock from incoming clock alone.

## Reading the report

CSV stores monotonic host callback time in ns and event type. Use zero-based
clock indices to select steady windows. Do not mix tempos. Expected interval
is 2500/BPM ms. The SVG shows min and max phase error per column, left to
right in tick order. Phase is elapsed time minus tick index times expected
interval, relative to the first selected tick. Gaps above 1.5 intervals are
flagged and retained. Missing ticks, intentional pauses and tempo changes
also shift phase, so interpret drift only on complete steady runs.

All percentiles use nearest rank. SD is population standard deviation.
Absolute interval error measures deviation from the target, including bias.
Transport counts and command-to-first-selected-note delays cover the full
file. Stop or another command cancels an unmatched command. Compare sample
counts against command counts and check for unrelated or delayed notes.
Continue may wait for a grid boundary. These delays include musical wait,
routing, OS scheduling and Python callback jitter. They do not measure audio
latency. Compare baselines as distributions. Subtracting percentiles cannot
isolate the device. For device-only latency, timestamp both physical MIDI
edges on the same external clock.
