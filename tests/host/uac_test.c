/* SPDX-License-Identifier: GPL-3.0-only */
/* The USB audio input (usb.c, FELUCCA_UAC) against clocks that do not agree: the FM-1's I2S renders
 * 512-frame halves (two 256-frame blocks back to back) at RATE_IN while the host takes a 1 ms packet
 * of the 44.1 pattern by its own clock. A 1 kHz sine goes in; after 20 s of settling it must come
 * out at 1 kHz by the host's clock (the resampler took up the difference), clean, with no underrun
 * after settling and the ring's low point near UA_MID. X0X's I2S runs at ~44,145..44,180 Hz. */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define RING_PUBLISH() __asm__ volatile("" ::: "memory")
#define FELUCCA_UAC 1
static void fm1_delay_ms(uint32_t ms) { (void)ms; }
#include "usb.c"

static int16_t outL[44100 * 50];

enum fault { NORMAL, SKIP_HALF, STREAM_RESTART };

static int run(double rate_in, enum fault fault, FILE *trace)
{
    double t_in = 0, t_out = 0, ph = 0, err = 0, sig = 0, f, w;
    static int32_t blk[512];
    long nout = 0, a, i, zc = 0;
    uint32_t seconds = fault == NORMAL ? 40 : 50;
    uint32_t ms = 0, held = 0, prime = 0, windows = 0, packets = 0, silent = 0;
    int injected = 0, ok = 1;
    const char *name = fault == NORMAL ? "steady" : fault == SKIP_HALF ? "skip" : "restart";
    memset(&uac, 0, sizeof uac);
    memset(&usb, 0, sizeof usb);
    ua_w = ua_r = UINT32_MAX - 4095u;   /* cross the index wrap during playback */
    usb.config = 1;
    uac.alt = 1;
    uac.flowing = 1;
    uac.fill_lo = 0xFFFFFFFFu;
    while (ms < seconds * 1000) {
        if (t_in <= t_out) {                             /* a half: two blocks, back to back */
            int b, k;
            if (fault == SKIP_HALF && !injected && t_in >= 12.0) {
                injected = 1;
                t_in += 512.0 / rate_in;
                ph += 512.0 * 1000.0 / rate_in;
                continue;
            }
            if (!uac.go && uac.flowing)
                prime = UA_PRIME;
            uac_render_start();
            for (b = 0; b < 2; b++) {
                for (k = 0; k < 256; k++, ph += 1000.0 / rate_in)
                    blk[2 * k] = blk[2 * k + 1] = (int32_t)(sin(2 * M_PI * ph) * 0.5 * 8388607.0) & ~0xFF;
                uac_tap(blk, 256);
            }
            if (trace && windows != uac.windows) {
                windows = uac.windows;
                fprintf(trace, "%.0f,%s,%.6f,%u,%u,%u\n", rate_in, name, t_in,
                        uac.fill_min, uac.underruns, uac.overruns);
            }
            t_in += 512.0 / rate_in;
        } else {                                         /* the host's 1 ms frame */
            uint32_t d[UA_MAXF], n, u = uac.underruns, k;
            uint32_t available = ua_w - ua_r, last = uac.last;
            /* Model the service's flow flag after a 20 ms queued packet.
             * No USB register access or timer interrupt is simulated. */
            if (fault == STREAM_RESTART && ms >= 12000 && ms < 12100) {
                if (ms == 12020)
                    uac.flowing = 0;
                t_out = ++ms / 1000.0;
                continue;
            }
            if (fault == STREAM_RESTART && ms == 12100) {
                ok &= !uac.go;
                uac.flowing = 1;
            }
            n = uac_packet(d);
            ok &= n == (++packets % 10 == 0 ? 45u : 44u);
            ok &= available <= UA_N;
            ok &= uac.underruns - u == (uint32_t)(uac.go && available < n);
            if (uac.underruns != u)
                ok &= (fault == SKIP_HALF && ms >= 12000 && ms < 13000) ||
                      (rate_in < 44100 && ms < 10000);
            if (nout + n > 44100L * seconds)
                return 0;
            for (k = 0; k < n; k++) {
                if (!uac.go || prime) {
                    ok &= d[k] == 0;
                    if (uac.go)
                        prime--;
                    silent++;
                } else if (k >= available) {
                    ok &= d[k] == (k ? d[k - 1] : last);
                    held++;
                }
                outL[nout++] = (int16_t)(d[k] & 0xFFFFu);
            }
            t_out = ++ms / 1000.0;
        }
    }
    if (nout != seconds * 44100L - (fault == STREAM_RESTART ? 4410 : 0))
        return 0;
    if (fault == SKIP_HALF)
        ok &= held > 0 && held < 512;
    else
        ok &= held <= (rate_in < 44100 ? 45u : 0u); /* allow one packet total during slow-clock startup */
    ok &= (fault == STREAM_RESTART ? silent >= 2 * UA_PRIME : silent == UA_PRIME);
    a = nout - 20L * 44100;
    for (i = a + 1; i < nout; i++)
        zc += (outL[i - 1] < 0) != (outL[i] < 0);
    f = zc / 2.0 / ((nout - a) / 44100.0);
    w = 2 * M_PI * f / 44100.0;
    for (i = a + 2; i < nout; i++) {                     /* a sine's next sample from the two before */
        double pred = 2 * cos(w) * outL[i - 1] - outL[i - 2];
        err += (outL[i] - pred) * (outL[i] - pred);
        sig += (double)outL[i] * outL[i];
    }
    printf("  %s %.0f Hz: out %.3f Hz, residual %.1f dB, %u underrun packets, "
           "%u held frames, %u dropped, low point %u (UA_MID %d)\n",
           name, rate_in, f, 10 * log10(err / sig), uac.underruns, held,
           uac.overruns, uac.fill_min, UA_MID);
    return ok && fabs(f - 1000.0) < 0.05 && 10 * log10(err / sig) < -70.0 && !uac.overruns &&
           uac.fill_min > UA_MID / 2u && uac.fill_min < 2u * UA_MID;
}

int main(int argc, char **argv)
{
    FILE *trace = argc > 1 ? fopen(argv[1], "wx") : NULL;
    int ok;
    if (argc > 1 && !trace) {
        perror(argv[1]);
        return 1;
    }
    if (trace)
        fprintf(trace, "input_hz,scenario,seconds,low_frames,underrun_packets,dropped_frames\n");
    ok = run(44145.0, NORMAL, trace);
    ok &= run(44100.0, NORMAL, trace);
    ok &= run(44300.0, NORMAL, trace);
    ok &= run(44000.0, NORMAL, trace);
    ok &= run(44145.0, SKIP_HALF, trace);
    ok &= run(44145.0, STREAM_RESTART, trace);
    if (trace && fclose(trace))
        return 1;
    printf(ok ? "uac: ok\n" : "uac: FAILED\n");
    return !ok;
}
