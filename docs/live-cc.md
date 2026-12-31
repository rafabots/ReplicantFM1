# CC envelopes for Ableton Live

Use a spare Set and keep REC off on the FM-1. Incoming controls can change
a pattern. Save a backup first. See manual section 17 for the full map.

## Build the control list and sample clips

Run from the repository root with a C99 compiler, Python and mido. The
host test reads the real engine map. It only exports canonical controls,
so aliases do not create duplicate lanes. No MIDI port is opened.

```sh
sh <<'SH'
set -e
mkdir -p build/gen build/host
python3 tools/gen_drum_samples.py build/gen/x0x_drum_samples.h
sh tools/gen_builtin_break.sh build/gen
ENG_U="$(echo firmware/src/dsp/drum909.c firmware/src/dsp/sh101.c firmware/src/dsp/bass303.c firmware/src/dsp/breaks.c \
    firmware/src/dsp/fxbus.c firmware/src/dsp/master.c firmware/src/seq/sequencer.c firmware/src/seq/tb3po.c \
    firmware/src/seq/pattern.c firmware/src/seq/motion.c firmware/src/app/engine.c)"
cc -O2 -ffp-contract=off -std=c99 -DX0X_HOST -Ifirmware/src -Ifirmware/src/dsp -Ibuild/gen -o build/host/midicc_test tests/host/midicc_test.c $ENG_U -lm && build/host/midicc_test
python3 tests/live_cc_test.py
python3 tools/live_cc.py --list
python3 tools/live_cc.py 303A 16 35 85 build/cutoff.mid
python3 tools/live_cc.py 909 76 60 30 build/clap-tail.mid
SH
```

Each type 0 file contains a one-bar ramp at 24 control events per beat,
with no notes, clock or tempo. The final value is held for the last step.
Use equal values for a constant lane. Output files must be new.

## Route the Set

1. In Live, enable Track on the X0X FM-1 output. Enable Sync on this one
   output only if Live drives the sequencer. Disable return Track, Sync
   and Remote inputs for this setup. Keep CLOCK OUT and CC OUT off on
   the FM-1. Start and Stop can affect the running pattern.
2. Use separate MIDI tracks with no instrument, MIDI From set to No Input
   and MIDI To set to X0X FM-1. Select the output channel explicitly.
   Use 101 on 1, 303A on 2, 303B on 3, Break on 4 and 909 on 10.
   Set MIX MIDI CH to **16** on the device and route Mix there. Its
   default is 1, where CC 71 and 74 also reach the 101.
3. In a one-bar clip, select Envelopes > MIDI Ctrl and draw the ramp
   for the listed CC. For example, use CC 16 on channel 2 for 303A cutoff
   and CC 76 on channel 10 for clap tail. The rimshot has no decay.
   See [Ableton's CC guide](https://help.ableton.com/hc/en-us/articles/360010389480-Using-MIDI-CC-in-Live).
4. You can also try dragging a generated file onto its track. Inspect the
   envelope number and endpoints before playback. CC-only import is
   unverified in Live. If the lane is missing, draw it as above.
5. With monitoring at a safe level, play one clip and check the matching
   knob on the FM-1. Stop and confirm there is no repeated input.
   Save the routed tracks as a template. The automated test covers the
   file data only. Live routing and device response need a hardware check.
