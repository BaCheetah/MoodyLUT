"""MoodyLUT: turn the looks in src/looks.json into 16^3 charts on top of the vanilla chart.

    python -I tools/make_lut.py [--game <KCD2>]      table: what each look does on HDR output

Look fields (missing = neutral):
  hdr_fix   0..1  1 = encode the chart output for the HDR branch, which decodes with gamma 2.2 what was encoded
                  as sRGB and so doubles the saturation of dark colours (docs/FINDINGS.md §10)
  black     chart value (0..255) at black; on HDR output it costs no brightness but calms colour below ~0.1 nits
  tint      0..1  share of the vanilla chart's grey tint that stays
  sat       factor on saturation
  dark_sat  extra factor in the dark, fading out up to chart input ~90 (about 6 nits)
  dark_warm 0..1  share of dark_sat that fire-coloured hues get (missing = 1): below 1 torch light keeps its colour
  green     extra factor on foliage greens (hue 120; ends before the yellows, or fire light turns pink)
  fire_hue  degrees towards yellow for dark fire-coloured hues (undoes the pink shift of calm, dark colours)
  green_low the same for dimmer greens (chart input below ~75: grey days, shade); missing = green
  green_night the same for the darkest greens (night, below ~0.4 nits); missing = green_low
  blue      extra factor on sky blues
  blue_low  the same for dark blues (moonlight); missing = blue
  blue_hue  degrees for bright sky blues, negative = towards turquoise
  mist      extra factor on pale blues and turquoise between night and day sky in brightness (lit mist, haze). Told apart by
            brightness: the 16^3 grid knows only two blue hues next to grey (~200, ~264), mist at ~232 is a mix of both
  warm      extra factor on warm hues (skin, wood, fire light)
  warm_hue  degrees for warm hues above the dark, negative = towards red
  warmth    shift of every colour towards yellow, Oklab b relative to L (0.005 = barely visible)
  knee      Oklab chroma above which strong colours are compressed (soft)
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colour  # noqa: E402
import hdr_chain  # noqa: E402
import lutlib  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIELDS = {"title", "hdr_fix", "black", "tint", "sat", "dark_sat", "green", "knee", "dark_warm", "blue", "fire_hue",
          "green_low", "green_night", "blue_low", "blue_hue", "mist", "warm", "warm_hue",
          "warmth"}


NIGHT_GREEN = 0.14, 0.27     # chart input where green_night ends: moonlit leaves below, a rainy day above
MIST = (225, 45), (0.34, 0.52), (0.92, 1.00)     # hue and width; chart input where it fades in (night stays) and out (day sky stays)


def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def build(base: np.ndarray, look: dict) -> np.ndarray:
    """Chart [r, g, b, 3] in 0..1 = vanilla chart followed by the look."""
    unknown = set(look) - FIELDS
    if unknown:
        raise ValueError(f"unknown look fields: {sorted(unknown)}")
    n = lutlib.N
    ident = lutlib.identity()
    level = ident @ colour.REC709
    bright = ident.max(-1)      # for "dark": by luminance a glowing red would count as dark
    out = base.copy()

    # vanilla tint: what the chart adds to greys, by brightness (its black lift counts as tint too)
    grey = np.array([base[i, i, i] for i in range(n)])
    cast = grey - (grey @ colour.REC709)[:, None]
    axis = np.arange(n) / (n - 1)
    out -= (1 - look.get("tint", 1.0)) * np.stack([np.interp(level, axis, cast[:, c]) for c in range(3)], -1)
    lift = grey[0] @ colour.REC709
    out = (out - lift) / (1 - lift)

    lab = colour.to_oklab(colour.srgb_to_linear(np.clip(out, 0, 1)))
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    gain = np.full(chroma.shape, look.get("sat", 1.0))
    def near(centre, width):
        return np.exp(-(((hue - centre + 180) % 360 - 180) / width) ** 2)
    dark = 1 - look.get("dark_sat", 1.0)
    dark = dark * (1 - (1 - look.get("dark_warm", 1.0)) * near(60, 35))
    gain *= 1 - dark * (1 - smooth(bright, 0.10, 0.36))
    green = look.get("green", 1.0)
    low = look.get("green_low", green)
    green = low + (green - low) * smooth(bright, 0.30, 0.55)
    night = look.get("green_night", low)
    green = night + (green - night) * smooth(bright, *NIGHT_GREEN)
    gain *= 1 - (1 - look.get("warm", 1.0)) * near(55, 40)
    gain *= 1 - (1 - green) * np.where(hue < 120, near(120, 18), near(120, 36))
    blue = look.get("blue", 1.0)
    blue = look.get("blue_low", blue) + (blue - look.get("blue_low", blue)) * smooth(bright, 0.30, 0.55)
    gain *= 1 - (1 - blue) * near(260, 35)
    gain *= 1 - (1 - look.get("mist", 1.0)) * near(*MIST[0]) * smooth(bright, *MIST[1]) * (1 - smooth(bright, *MIST[2]))
    if "knee" in look:
        k, c = look["knee"], chroma * gain
        over = np.maximum(c - k, 0)
        gain *= np.where(c > k, (k + over / (1 + over / (2 * k))) / np.maximum(c, 1e-9), 1)
    turn = np.radians(look.get("fire_hue", 0.0)) * near(45, 30) * (1 - smooth(bright, 0.10, 0.25))
    turn = turn + np.radians(look.get("warm_hue", 0.0)) * near(55, 35) * smooth(bright, 0.15, 0.35)
    turn = turn + np.radians(look.get("blue_hue", 0.0)) * near(262, 40) * smooth(bright, 0.30, 0.55)
    a, b = lab[..., 1] * gain, lab[..., 2] * gain
    lab[..., 1], lab[..., 2] = a * np.cos(turn) - b * np.sin(turn), a * np.sin(turn) + b * np.cos(turn)
    lab[..., 2] += look.get("warmth", 0.0) * lab[..., 0]
    lin = np.clip(colour.from_oklab(lab), 0, 1)

    fix = (look.get("hdr_fix", 0.0) * (1 - smooth(bright, 0.35, 0.75)))[..., None]     # a shadow repair: skies stay vanilla
    code = (1 - fix) * colour.linear_to_srgb(lin) + fix * np.power(lin, 1 / 2.2)
    black = look.get("black", 0) / 255
    return np.clip(black + (1 - black) * code, 0, 1)


def quantised(lut):
    return lutlib.decode_dds(lutlib.encode_dds(lut))


def looks(path: str | None = None) -> dict:
    with open(path or os.path.join(ROOT, "src", "looks.json"), encoding="utf-8") as f:
        return json.load(f)


def charts(game: str, base: str = "lut_02", path: str | None = None) -> dict[str, np.ndarray]:
    van = lutlib.read_vanilla(game)[base]
    return {name: quantised(build(van, look)) for name, look in looks(path).items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--game", default=os.environ.get("KCD2_GAME"))
    a = ap.parse_args()
    if not a.game:
        sys.exit("game folder missing: --game or KCD2_GAME")
    all_charts = {"vanilla": lutlib.read_vanilla(a.game)["lut_02"], **charts(a.game)}
    back = np.linalg.inv(hdr_chain.TO_2020.T)

    def sat(nits):
        lab = colour.to_oklab(np.maximum(nits @ back, 0))
        return float(np.hypot(lab[0, 1], lab[0, 2]) / lab[0, 0])
    colours = {"grey": (1, 1, 1), "lit wood": (1, .62, .36), "moon blue": (.6, .8, 1.15), "grass": (.6, 1, .22),
               "red cloth": (1, .15, .1), "skin": (1, .6, .42), "sky": (.45, .75, 1.3)}
    print("HDR output: saturation (nits) per chart; 'scene' = colour before the film curve")
    print(f"{'':22s}{'scene':>8s}" + "".join(f"{n:>15s}" for n in all_charts))
    for name, rgb in colours.items():
        for ev in (0.001, 0.005, 0.03, 0.2, 1.5):
            c = np.array([rgb], float) * ev
            row = "".join(f"{sat(h):8.3f} ({(h @ hdr_chain.REC2020)[0]:4.3g})"
                          for h in (hdr_chain.hdr(c, l) for l in all_charts.values()))
            print(f"{name:12s}{ev:9g} {sat(c @ hdr_chain.TO_2020.T):8.3f}{row}")


if __name__ == "__main__":
    main()
