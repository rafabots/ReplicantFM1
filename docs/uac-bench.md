# USB audio ring bench

Run this from the repository root. Give the optional CSV a new name on each
run. The normal host suite runs the same assertions without a CSV.

```sh
mkdir -p build/host
cc -O2 -w -Ifirmware/src -Ifirmware/hal -o build/host/uac_test tests/host/uac_test.c -lm
build/host/uac_test build/host/ring.csv
python3 tools/plot_uac.py build/host/ring.csv > build/host/ring.svg
```

The test feeds a generated half-scale 1 kHz stereo sine into the firmware
resampler. Two 256-frame blocks arrive together. The receiver asks for one
packet per millisecond, nine packets of 44 frames and one of 45. This gives
44,100 frames/s. The test starts the ring indices near the 32-bit wrap.
The figure shows the minimum fill per 32 renders, with the 200-frame target
in orange. Red marks the fault at 12 s. CSV error counters are cumulative.

## Example host run (Apple Silicon, simulated clocks)

| Input Hz | Scenario | Underrun packets | Held frames | Output tone Hz | Residual dB |
| ---: | --- | ---: | ---: | ---: | ---: |
| 44100 | steady | 0 | 0 | 999.975 | -82.0 |
| 44145 | steady | 0 | 0 | 999.975 | -82.2 |
| 44300 | steady | 0 | 0 | 999.975 | -82.1 |
| 44000 | steady | 3 | 5 | 1000.000 | -81.6 |
| 44145 | skip one render pair | 9 | 297 | 1000.000 | -82.2 |
| 44145 | pause reads for 100 ms | 0 | 0 | 999.975 | -82.2 |

No ring overflow dropped frames. An empty ring repeats the last stereo
frame, so counting packet sizes alone misses a dropout. The slow synthetic
clock is outside the expected FM-1 I2S range. Its repeats were in the
first four seconds. The test allows up to 45 held frames in its first
10 seconds. Faster steady runs allow none. In the skip test, repeats must
stay within one second of the missing half and total less than 512 frames.
For a read pause the test clears the flow flag after 20 ms and checks for
silence and re-priming. It does not exercise USB registers or ISR timing.

Steady runs last 40 s and fault runs 50 s. Tone and residual use the final
20 s of left audio in each run. The zero-crossing estimate has a 0.025 Hz
increment. The residual is the sine prediction error power relative to
signal power. It is not THD+N. Counters cover the whole run.

## Physical follow-up

Record the firmware build, sample format, host buffer, interface and load.
Capture a known periodic pattern over USB and via line out at the same
time. For relative latency, use a common capture timebase, calibrate the
reference path by loopback and compare matched transients at the start and
end. Report the offset and its slope separately. Document any host drift
correction. Without a calibrated reference, report only observed stream
continuity and host timing. Ring fill and priming do not measure end-to-end
latency.
