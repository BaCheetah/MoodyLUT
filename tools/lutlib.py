"""MoodyLUT: read and write KCD2 colour charts (16^3 LUTs as 256x16 BGRA DDS).

Format (measured, docs/FINDINGS.md §2): 128-byte DDS header + 256 x 16 px,
uncompressed 32-bit BGRA, no mips. Pixel (x, y) with x = r + 16 * b, y = g holds
the output colour for the input (r, g, b) * 17.

Vanilla charts are read from the user's game paks at build time and are never
written into the repo.
"""
from __future__ import annotations

import os
import struct
import zipfile

import numpy as np

N = 16
CHART_DIR = "Textures/colorcharts/"
VANILLA_CHARTS = ("lut_01", "lut_02", "lut_03", "dream_lut")
VANILLA_PAK = os.path.join("Data", "IPL_Textures-part0.pak")
DDS_SIZE = 128 + N * N * N * 4


def chart_path(name: str) -> str:
    """Pak path of a chart, e.g. 'lut_02' -> 'Textures/colorcharts/lut_02_cch.dds'."""
    return f"{CHART_DIR}{name}_cch.dds"


def identity() -> np.ndarray:
    """Identity LUT as float array [r, g, b, 3] in 0..1."""
    v = np.arange(N) / (N - 1)
    return np.stack(np.meshgrid(v, v, v, indexing="ij"), -1)


def decode_dds(data: bytes) -> np.ndarray:
    if len(data) != DDS_SIZE or data[:4] != b"DDS ":
        raise ValueError(f"not a 16^3 colour chart ({len(data)} bytes)")
    px = np.frombuffer(data[128:], np.uint8).reshape(N, N * N, 4)  # [y=g, x, BGRA]
    rgb = px[..., [2, 1, 0]].astype(np.float64) / 255.0
    lut = np.empty((N, N, N, 3))
    for b in range(N):
        lut[:, :, b] = rgb[:, b * N:(b + 1) * N].transpose(1, 0, 2)
    return lut


def _dds_header(avg_brightness: float = 0.5) -> bytes:
    # Mirrors the vanilla charts' header field by field (docs/FINDINGS.md §2):
    # flags CAPS|HEIGHT|WIDTH|PIXELFORMAT, no pitch; CryEngine metadata in
    # reserved1 (flag 0x200000, average brightness, colour min 0 / max 1) and
    # the 'CRYF' tag in reserved2; pixel format flag RGB (0x40), BGRA masks.
    flags = 0x1 | 0x2 | 0x4 | 0x1000
    reserved1 = struct.pack("<II f IIII ffff", 0, 0x200000, avg_brightness,
                            0, 0, 0, 0, 1.0, 1.0, 1.0, 1.0)
    pf = struct.pack("<II4sIIIII", 32, 0x40, b"\0\0\0\0", 32,
                     0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    tail = struct.pack("<IIII4s", 0x1000, 0, 0, 0, b"FYRC")
    head = struct.pack("<IIIIIII", 124, flags, N, N * N, 0, 0, 0) + reserved1 + pf + tail
    assert len(head) == 124
    return b"DDS " + head


def encode_dds(lut: np.ndarray) -> bytes:
    """Float LUT [r, g, b, 3] in 0..1 -> DDS bytes (rounded, clamped)."""
    q = np.clip(np.rint(lut * 255.0), 0, 255).astype(np.uint8)
    px = np.zeros((N, N * N, 4), np.uint8)
    for b in range(N):
        px[:, b * N:(b + 1) * N, :3] = q[:, :, b].transpose(1, 0, 2)[..., [2, 1, 0]]
    px[..., 3] = 255
    out = _dds_header(float(q.mean()) / 255.0) + px.tobytes()
    assert len(out) == DDS_SIZE
    return out


def read_vanilla_raw(game: str) -> dict[str, bytes]:
    """All vanilla chart files (DDS bytes) from the game pak, keyed by name (lut_01, ...)."""
    with zipfile.ZipFile(os.path.join(game, VANILLA_PAK)) as z:
        return {n: z.read(chart_path(n)) for n in VANILLA_CHARTS}


def read_vanilla(game: str) -> dict[str, np.ndarray]:
    """All vanilla charts from the game pak, keyed by name (lut_01, ...)."""
    return {n: decode_dds(raw) for n, raw in read_vanilla_raw(game).items()}


def apply(lut: np.ndarray, rgb: np.ndarray) -> np.ndarray:
    """Apply a LUT to colours in 0..1 (trilinear, like the engine's slice blend)."""
    p = np.clip(rgb, 0, 1) * (N - 1)
    i0 = np.floor(p).astype(int).clip(0, N - 2)
    f = p - i0
    out = np.zeros(rgb.shape)
    for dr in (0, 1):
        for dg in (0, 1):
            for db in (0, 1):
                w = ((f[..., 0] if dr else 1 - f[..., 0])
                     * (f[..., 1] if dg else 1 - f[..., 1])
                     * (f[..., 2] if db else 1 - f[..., 2]))
                out += w[..., None] * lut[i0[..., 0] + dr, i0[..., 1] + dg, i0[..., 2] + db]
    return out


def write_cube(lut: np.ndarray, path: str, title: str = "MoodyLUT") -> None:
    """Write a .cube file (ffmpeg lut3d / Resolve) for previews."""
    with open(path, "w", newline="\n") as f:
        f.write(f'TITLE "{title}"\nLUT_3D_SIZE {N}\n')
        for b in range(N):
            for g in range(N):
                for r in range(N):
                    c = lut[r, g, b]
                    f.write(f"{c[0]:.6f} {c[1]:.6f} {c[2]:.6f}\n")
