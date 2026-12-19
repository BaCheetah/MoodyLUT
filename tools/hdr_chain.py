"""MoodyLUT: numeric model of the game's final colour chain, SDR and HDR output.

    python -I tools/hdr_chain.py [--game <KCD2>] [--peak 520]

Reimplements the documented order of operations (docs/FINDINGS.md §1, §10) for
single colours: film curve -> sRGB -> colour chart -> HDR branch (inverse film
curve, luminance restore, mid-grey match, HDR tone curve). It answers what a
chart can change on an HDR display and what the r_HDRTonemapping* cvars do.
Offline model: no grain, bloom, vignette, exposure.
"""
from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lutlib  # noqa: E402

REC709 = np.array([0.2126, 0.7152, 0.0722])
TO_2020 = np.array([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]])
REC2020 = np.array([0.2627, 0.6780, 0.0593])
WHITE = 80.0            # nits per 1.0 in the HDR target
MID_GRAY = 0.18


@dataclass
class Film:
    """Film curve values of a TOD profile (most common ones, findings §4)."""
    shoulder: float = 0.7
    midtones: float = 1.4
    toe: float = 1.0
    white: float = 8.0

    def _c(self):
        return 0.22 * self.shoulder, 0.3 * self.midtones, 0.1, 0.2, 0.01 * self.toe, 0.3

    def _raw(self, c):
        s, l, a, t, n, d = self._c()
        return (c * (s * c + a * l) + t * n) / (c * (s * c + l) + t * d) - n / d

    def fwd(self, c):
        return np.clip(self._raw(np.maximum(c, 0)) / self._raw(self.white), 0, 1)

    def inv(self, y):
        """Numeric inverse (the curve is monotone on 0..white)."""
        x = np.concatenate([[0], np.geomspace(1e-7, self.white, 20000)])
        return np.interp(np.clip(y, 0, 1), self.fwd(x), x)


@dataclass
class Hdr:
    """r_HDRTonemapping*WH; vanilla defaults."""
    contrast: float = 1.0
    start: float = 0.22
    length: float = 0.4
    shadow: float = 1.1
    peak: float = 520.0

    def curve(self, x):
        p, a, m = self.peak / WHITE, self.contrast, self.start
        l0 = (p - m) * self.length / a
        s0, s1 = m + l0, m + a * l0
        c2 = a * p / (p - s1)
        t = np.clip(x / m, 0, 1)
        w0 = 1 - t * t * (3 - 2 * t)
        w2 = (x >= m + l0).astype(float)
        toe = m * np.power(np.maximum(x, 0) / m, self.shadow)
        sh = p - (p - s1) * np.exp(-c2 / p * (x - s0))
        return toe * w0 + (m + a * (x - m)) * (1 - w0 - w2) + sh * w2


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def from_srgb(x):
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def sdr(c, lut, film=Film()):
    """Scene colour (after exposure) -> SDR code 0..1."""
    return lutlib.apply(lut, to_srgb(film.fwd(c)))


def hdr(c, lut, film=Film(), tone=Hdr()):
    """Scene colour (after exposure) -> Rec.2020 nits."""
    h = film.inv(np.power(sdr(c, lut, film), 2.2))
    lo = (c @ REC709)[..., None]
    gain = np.maximum(1.0, lo / np.maximum(1e-7, (h @ REC709)[..., None]))
    h = h * (1 + (gain - 1) * (1 - np.clip(lo, 0, 1) * 0.3))
    h = h * MID_GRAY / film.inv(np.array(MID_GRAY))
    return tone.curve(h @ TO_2020.T) * WHITE


def grey(v):
    return np.repeat(np.asarray(v, float)[:, None], 3, 1)


def sat(rgb):
    return np.ptp(rgb, -1) / np.maximum(rgb.max(-1), 1e-9)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--game", default=os.environ.get("KCD2_GAME"))
    ap.add_argument("--peak", type=float, default=520.0, help="display peak the game uses, nits")
    a = ap.parse_args()
    if not a.game:
        sys.exit("game folder missing: --game or KCD2_GAME")
    ident = lutlib.identity()
    van = lutlib.read_vanilla(a.game)["lut_02"]
    vals = np.array([0.0005, 0.002, 0.01, 0.03, 0.1, 0.18, 0.5, 1, 2, 4, 8])
    c, tone = grey(vals), Hdr(peak=a.peak)
    charts = {"identity": ident, "vanilla lut_02": van, "gamma 1.25 (darker)": ident ** 1.25,
              "gamma 0.8 (brighter)": ident ** 0.8}
    print("grey, scene value      " + "".join(f"{v:>8g}" for v in vals))
    for n, l in charts.items():
        print(f"SDR code  {n:21s}" + "".join(f"{v:8.1f}" for v in sdr(c, l)[:, 1] * 255))
    for n, l in charts.items():
        print(f"HDR nits  {n:21s}" + "".join(f"{v:8.2f}" for v in hdr(c, l, tone=tone) @ REC2020))
    print("\ncvars, identity chart, HDR nits")
    for n, t in {"vanilla": tone, "shadow 1.0": Hdr(shadow=1.0, peak=a.peak), "shadow 1.2": Hdr(shadow=1.2, peak=a.peak),
                 "shadow 1.3": Hdr(shadow=1.3, peak=a.peak), "contrast 0.9": Hdr(contrast=0.9, peak=a.peak),
                 "contrast 1.1": Hdr(contrast=1.1, peak=a.peak), "length 0.25": Hdr(length=0.25, peak=a.peak),
                 "peak 1000": Hdr(peak=1000)}.items():
        print(f"  {n:20s}" + "".join(f"{v:8.2f}" for v in hdr(c, ident, tone=t) @ REC2020))
    print("\nchart saturation x0.8 in sRGB: saturation (1 - min/max) SDR linear | HDR")
    y = (ident @ REC709)[..., None]
    des = y + 0.8 * (ident - y)
    for n, rgb in {"grass": (0.10, 0.16, 0.03), "red cloth": (0.30, 0.04, 0.03), "sky": (0.5, 0.9, 1.6),
                   "torch": (4.0, 1.6, 0.4), "skin": (0.40, 0.24, 0.16)}.items():
        p = np.array([rgb])
        r = [from_srgb(sdr(p, l)) for l in (ident, des)] + [hdr(p, l, tone=tone) for l in (ident, des)]
        print(f"  {n:10s} {sat(r[0])[0]:.2f} -> {sat(r[1])[0]:.2f} | {sat(r[2])[0]:.2f} -> {sat(r[3])[0]:.2f}"
              f"   nits {(r[2] @ REC2020)[0]:.1f} -> {(r[3] @ REC2020)[0]:.1f}")


if __name__ == "__main__":
    main()
