"""MoodyLUT: preview the looks on HDR frames of the game, without starting it.

    python -I tools/preview.py <frame.avif | clip.mp4> ... [--looks fix,natural] [-o preview/sheet.png]

One row per frame, columns = vanilla, then the looks. Each frame is taken back
through the modelled chain (hdr_chain.py) to the scene colour, then run forward
with the look's chart. The sheet is an SDR image with one exposure per row
(printed): it compares colour, not the brightness of the real display.
What the model misses on the vanilla frame is carried over to the looks.
Limits: one film curve for all weathers, bloom / grain / UI are graded along.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colour  # noqa: E402
import hdr_chain  # noqa: E402
import lutlib  # noqa: E402
import make_lut  # noqa: E402

TO_709 = np.linalg.inv(hdr_chain.TO_2020)


def forward(c, lut):
    return np.maximum(hdr_chain.hdr(c, lut) @ TO_709.T, 0)


def scene(nits, lut, steps=14):
    """Scene colour whose modelled output is this frame (fixed-point iteration per channel)."""
    c = np.maximum(nits, 1e-4) / 40
    for _ in range(steps):
        c = np.clip(c * np.power(np.maximum(nits, 1e-4) / np.maximum(forward(c, lut), 1e-4), 0.7), 1e-7, 50)
    return c


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src", nargs="+")
    ap.add_argument("--game", default=os.environ.get("KCD2_GAME"))
    ap.add_argument("--looks")
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("-o", "--out", default=os.path.join(make_lut.ROOT, "preview", "sheet.png"))
    a = ap.parse_args()
    if not a.game:
        sys.exit("game folder missing: --game or KCD2_GAME")
    van = lutlib.read_vanilla(a.game)["lut_02"]
    charts = make_lut.charts(a.game)
    names = a.looks.split(",") if a.looks else list(charts)

    def row(path):
        nits = colour.read_pq(path, a.width, None if path.endswith(".avif") else 1)
        c = scene(nits, van)
        back = forward(c, van)
        y = nits @ colour.REC709
        err = float(np.median(np.abs(back @ colour.REC709 - y) / np.maximum(y, 0.01)))
        white = max(float(np.percentile(y, 97)), 4 * float(np.median(y)), 0.5)
        rest = np.clip(nits / np.maximum(back, 1e-4), 0.5, 2)    # what the model misses (hue above ~300 nits)
        tiles = [nits] + [forward(c, charts[n]) * rest for n in names]
        text = [f"{os.path.basename(path)}: white {white:.1f} nits, model error {err * 100:.1f} %"]
        text += [colour.line("  " + n, colour.describe(t)) for n, t in zip(["vanilla"] + names, tiles)]
        img = [colour.linear_to_srgb(np.clip(t / white / (1 + 0.25 * t / white) * 1.25, 0, 1)) for t in tiles]
        return np.concatenate(img, 1), text
    with ThreadPoolExecutor(3) as ex:
        rows = list(ex.map(row, a.src))
    print(colour.HEAD)
    for _, t in rows:
        print("\n".join(t))
    sheet = (np.concatenate([r for r, _ in rows], 0) * 255 + 0.5).astype(np.uint8)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                    f"{sheet.shape[1]}x{sheet.shape[0]}", "-i", "-", a.out], input=sheet.tobytes(), check=True)
    print("columns: vanilla, " + ", ".join(names) + "\nwrote " + a.out)


if __name__ == "__main__":
    main()
