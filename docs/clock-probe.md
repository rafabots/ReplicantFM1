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

## USB MIDI round trip on a physical FM-1

Use a running X0X unit with its own USB MIDI port. Install mido and
python-rtmidi. Close other editors first. PING has no transaction ID.
Run this separately from clock capture.

```sh
mkdir -p build/host
python3 tests/fm1_ping_test.py
python3 tools/fm1_ping.py build/host/ping.csv --port "X0X FM-1"
```

This sends the editor PING command (25) and waits for its zero reply.
There is one request at a time, with 37 ms of rest after each reply.
The first request follows a 500 ms port warm-up. An unanswered request
stops the run after one second. Use a new CSV path for each run.
The host timestamps the send call and the input callback in monotonic
nanoseconds. The JSON summary reports milliseconds.

On one old-flash FM-1 running 2.1.0 over USB on an M2 Pro Mac, I measured
the following round trips. Both runs used the same request and spacing.
An earlier attempt without port warm-up timed out and is excluded.

| Run | Replies | p50 ms | p95 ms | p99 ms | Population SD ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prototype | 500/500 | 4.650 | 8.868 | 10.061 | 2.707 |
| Script above | 500/500 | 5.448 | 9.447 | 10.556 | 2.842 |

This includes Python, CoreMIDI, USB in both directions and the firmware
editor handler. It cannot isolate the device or predict audio latency,
sequencer timing or Live performance.

## Device clock example (USB, one unit)

I tested a physical old-flash FM-1 with 2.1.0 on an M2 Pro Mac. The
device was the master for this run. CLOCK OUT was on, NOTES OUT was off
and the saved tempo was 22 BPM. No external clock was sent. Use a spare
pattern with REC off, a safe monitoring level and no MIDI return route.
Start the passive capture first, play for 60 seconds, then stop.

```sh
python3 tools/clock_probe.py capture build/host/device.csv "X0X FM-1" --seconds 70
python3 tools/clock_probe.py analyze build/host/device.csv 22 --svg build/host/device.svg
```

In my run Python sent Start and Stop over USB. I kept only input messages
and used monotonic timestamps at the mido callback. I received one Start,
529 clocks and one Stop. The 528 intervals cover 59,964.303 ms. At
24 PPQN the target interval is 113.636 ms.

| Measurement | p50 ms | p95 ms | p99 ms | Population SD ms |
| --- | ---: | ---: | ---: | ---: |
| Interval | 115.727 | 117.807 | 118.684 | 4.954 |
| Absolute interval error | 2.478 | 9.871 | 10.451 | 2.974 |

The last tick was 35.697 ms early relative to the first tick and target.
No interval exceeded 1.5 times the target. A single minute includes
endpoint jitter and host scheduling. It cannot establish long-term drift.

In a separate check I sent Start, Stop and Continue with the internal
clock active. Their return messages reached the host after 14.412,
10.548 and 15.469 ms respectively (one observation each). I then sent
48 ticks at a target of 125 BPM, paused for 250 ms, sent 48 at 150 BPM,
paused for 1.4 s and sent 24 at 125 BPM before Stop. There was no outgoing
clock during the short pause. During the long pause the first returning
clock arrived 584.899 ms after the last host send. This includes the wait
for a tick after the half-second timeout. The final Stop under external
clock had no return message. These observations do not prove note timing
or playback position. Live and the MiniFuse were outside the MIDI route.
