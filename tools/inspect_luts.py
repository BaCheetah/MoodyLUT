"""MoodyLUT: describe colour charts in numbers (tone curve, tint, saturation).

    python -I tools/inspect_luts.py [--game <KCD2>] [chart.dds ...]

Without files it reads the vanilla charts from the game pak. The game folder
comes from --game or the environment variable KCD2_GAME.
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lutlib  # noqa: E402

REC709 = np.array([0.2126, 0.7152, 0.0722])


def describe(name: str, lut: np.ndarray) -> None:
    ident = lutlib.identity()
    d = (lut - ident) * 255
    grey = np.array([lut[i, i, i] for i in range(lutlib.N)]) * 255
    print(f"\n== {name}: mean |delta| {np.abs(d).mean():.1f}, max {np.abs(d).max():.0f} (0..255)")
    print("   grey in -> out (R G B):  " + "  ".join(
        f"{i * 17}->{'/'.join(str(int(round(v))) for v in grey[i])}" for i in (0, 2, 4, 6, 8, 10, 12, 14, 15)))
    sat = np.ptp(ident, -1) > 0.25
    print(f"   chroma ratio (saturated inputs): {np.median(np.ptp(lut, -1)[sat] / np.ptp(ident, -1)[sat]):.3f}")
    print(f"   mid-grey slope (102..153): {(grey[9] @ REC709 - grey[6] @ REC709) / 51:.3f}")
    for zone, sl in (("shadows", slice(1, 5)), ("mids", slice(6, 10)), ("highs", slice(11, 15))):
        t = (grey[sl] - grey[sl].mean(-1, keepdims=True)).mean(0)
        print(f"   tint {zone:8s} R{t[0]:+.1f} G{t[1]:+.1f} B{t[2]:+.1f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--game", default=os.environ.get("KCD2_GAME"))
    a = ap.parse_args()
    if a.files:
        for f in a.files:
            with open(f, "rb") as fh:
                describe(os.path.basename(f), lutlib.decode_dds(fh.read()))
        return
    if not a.game:
        sys.exit("game folder missing: --game or KCD2_GAME")
    for name, raw in lutlib.read_vanilla_raw(a.game).items():
        lut = lutlib.decode_dds(raw)
        describe(name, lut)
        # Round trip check: our encoder must reproduce the vanilla file byte for byte (header included).
        assert lutlib.encode_dds(lut) == raw, name + ": encode_dds does not reproduce the vanilla bytes"
    print("\nround trip: all vanilla charts byte-exact")


if __name__ == "__main__":
    main()
