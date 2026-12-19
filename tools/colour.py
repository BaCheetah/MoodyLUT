"""MoodyLUT: colour maths shared by the look, preview and statistics tools (numpy only).

Everything perceptual runs in Oklab (linear Rec.709 in). describe() turns an
image into a few comparable numbers; luminance is taken relative to the image's
own median, so photos and HDR game frames can stand side by side.
"""
from __future__ import annotations

import subprocess

import numpy as np

REC709 = np.array([0.2126, 0.7152, 0.0722])
BT2020_TO_709 = np.array([[1.6605, -0.5876, -0.0728], [-0.1246, 1.1329, -0.0083], [-0.0182, -0.1006, 1.1187]])
M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
               [0.0883024619, 0.2817188376, 0.6299787005]])
M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
               [0.0259040371, 0.7827717662, -0.8086757660]])
M1I, M2I = np.linalg.inv(M1), np.linalg.inv(M2)


def srgb_to_linear(x):
    return np.where(x <= 0.04045, x / 12.92, np.power((np.maximum(x, 0) + 0.055) / 1.055, 2.4))


def linear_to_srgb(x):
    x = np.maximum(x, 0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def to_oklab(lin):
    return np.cbrt(lin @ M1.T) @ M2.T


def from_oklab(lab):
    return np.power(lab @ M2I.T, 3) @ M1I.T


def pq_to_nits(e):
    m1, m2, c1, c2, c3 = 0.1593017578125, 78.84375, 0.8359375, 18.8515625, 18.6875
    p = np.power(np.clip(e, 0, 1), 1 / m2)
    return 10000.0 * np.power(np.maximum(p - c1, 0) / (c2 - c3 * p), 1 / m1)


def read_pq(path, width=480, at=None):
    """One frame of a PQ AVIF / clip as linear Rec.709 nits [h, w, 3]."""
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                           "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout
    w0, h0 = (int(v) for v in size.strip().split(",")[:2])
    h = round(width * h0 / w0 / 2) * 2
    raw = subprocess.run(["ffmpeg", "-v", "error", *(["-ss", str(at)] if at else []), "-i", path, "-frames:v", "1",
                          "-vf", f"scale={width}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"],
                         capture_output=True, check=True).stdout
    code = np.frombuffer(raw, "<u2").reshape(h, width, 3) / 65535.0
    return np.maximum(pq_to_nits(code) @ BT2020_TO_709.T, 0)


HEAD = (f"{'':26s}{'p5/med':>8s}{'p95/med':>8s}{'chroma':>8s}{'ch p90':>8s}{'green':>8s}{'g hue':>8s}"
        f"{'blue':>8s}{'a':>8s}{'b':>8s}")


def describe(lin):
    """Chroma figures are Oklab C / L (saturation), so exposure cancels out. green / blue: median saturation of the
    pixels in that hue range; a, b: cast of the near-neutral pixels."""
    lin = lin.reshape(-1, 3)
    y = lin @ REC709
    med = max(float(np.median(y)), 1e-6)
    lin, y = lin[y > med * 0.02], y[y > med * 0.02]
    lab = to_oklab(lin)
    lum = np.maximum(lab[:, 0], 1e-6)
    s = np.hypot(lab[:, 1], lab[:, 2]) / lum
    hue = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360

    def part(mask, v):
        return float(np.median(v[mask])) if mask.mean() > 0.02 else np.nan
    green, blue = (hue > 95) & (hue < 160) & (s > 0.04), (hue > 220) & (hue < 280) & (s > 0.03)
    neutral = s < 0.08
    return [float(np.percentile(y, 5)) / med, float(np.percentile(y, 95)) / med, float(np.median(s)),
            float(np.percentile(s, 90)), part(green, s), part(green, hue), part(blue, s),
            part(neutral, lab[:, 1] / lum), part(neutral, lab[:, 2] / lum)]


def median(rows):
    a = np.array(rows, float)
    return [float(np.median(c[~np.isnan(c)])) if (~np.isnan(c)).any() else np.nan for c in a.T]


def line(name, r):
    return (f"{name[:25]:26s}{r[0]:8.2f}{r[1]:8.1f}{r[2]:8.3f}{r[3]:8.3f}{r[4]:8.3f}{r[5]:8.0f}{r[6]:8.3f}"
            f"{r[7]:+8.3f}{r[8]:+8.3f}")
