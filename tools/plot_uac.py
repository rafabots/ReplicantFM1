# SPDX-License-Identifier: GPL-3.0-only
"""Plot the optional CSV from tests/host/uac_test.c as SVG on stdout."""
import csv
import sys
from xml.sax.saxutils import escape


def plot(rows):
    series = {}
    for row in rows:
        key = (int(row["input_hz"]), row["scenario"])
        series.setdefault(key, []).append((float(row["seconds"]), int(row["low_frames"])))
    if not series:
        raise ValueError("empty UAC trace")
    ymax = max(y for points in series.values() for _, y in points)
    top = max(500, (ymax + 99) // 100 * 100)
    height = 60 + 168 * len(series)
    print(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 {height}">')
    print('<rect width="100%" height="100%" fill="white"/>')
    print('<text x="40" y="24">Simulated USB audio | Minimum ring fill (frames) vs elapsed seconds</text>')
    for j, ((rate, name), points) in enumerate(series.items()):
        print(f'<g transform="translate(70 {44 + j * 168})" font-family="sans-serif" font-size="12">')
        print(f'<text y="0">{rate} Hz | {escape(name)}</text>')
        for tick in (0, 200, top):
            y = 130 - 115 * tick / top
            color = "#bd6510" if tick == 200 else "#cbd5e1"
            print(f'<text x="-34" y="{y+4}">{tick}</text><path d="M0 {y}h750" stroke="{color}"/>')
        for t in range(0, 51, 10):
            print(f'<text x="{t*15}" y="147" text-anchor="middle">{t}</text>')
        if name != "steady":
            print('<path stroke="#b91c1c" d="M180 15v115"/>')
        coords = " ".join(f"{15*t:.2f},{130-115*v/top:.2f}" for t, v in points)
        print(f'<polyline points="{coords}" fill="none" stroke="#005fb8" stroke-width="1.5"/></g>')
    print("</svg>")


if __name__ == "__main__":
    with open(sys.argv[1], newline="") as source:
        plot(csv.DictReader(source))
