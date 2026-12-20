"""MoodyLUT: HDR test pictures with real nits (Windows, HDR switched on for the display).

    python -I tools/hdr_test.py [--display N]      full screen; arrow keys = page, Esc = end
    python -I tools/hdr_test.py --check            small window for a second, reads the desktop back
    python -I tools/hdr_test.py --image a.avif ... game frames (PQ AVIF, F10) as still pictures with their own nits:
                                                   for photos of the screen where the game itself flickers (torch)

A floating point swap chain (scRGB: 1.0 = 80 nits) goes straight to the Windows compositor, so no viewer, browser or
tone mapping is in between. Values above the display's peak are the display's business: that is what page 4 shows.
Pages: 1 near black, 2 dark greys, 3 greys, 4 highlights, 5 large bright area, 6 ladder for photos.
"""
from __future__ import annotations

import argparse
import ctypes as C
import os
import sys
import tkinter as tk
from ctypes import wintypes as W

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colour  # noqa: E402

DIGITS = {"0": "0E11131519110E", "1": "040C040404040E", "2": "0E11010204081F", "3": "1F02040201110E", "4": "02060A121F0202",
          "5": "1F101E0101110E", "6": "0608101E11110E", "7": "1F010204080808", "8": "0E11110E11110E", "9": "0E11110F01020C"}
BLACK = [0.0025, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.06, 0.08, 0.12, 0.2, 0.4]
LIGHTS = [200, 300, 400, 500, 600, 700, 800, 1000]
LADDER = [0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 3.2, 6.4, 12.8, 25, 50, 100, 200, 400]


def number(img, text, x, y, size, nits):
    for ch in text:
        rows = bytes.fromhex(DIGITS[ch])
        for r, bits in enumerate(rows):
            for c in range(5):
                if bits >> (4 - c) & 1:
                    img[y + r * size:y + (r + 1) * size, x + c * size:x + (c + 1) * size] = nits
        x += 6 * size


def grid(img, values, cols, label, box=0.62):
    h, w = img.shape[:2]
    rows = -(-len(values) // cols)
    cw, ch = w // cols, h // rows
    for i, v in enumerate(values):
        x0, y0 = i % cols * cw, i // cols * ch
        bw, bh = int(cw * box), int(ch * box)
        x, y = x0 + (cw - bw) // 2, y0 + (ch - bh) // 2
        img[y:y + bh, x:x + bw] = v
        s = max(1, h // 360)
        number(img, str(i + 1), x, max(0, y - 10 * s), s, label)
        yield x, y, bw, bh, v


def page(n, h, w):
    """Nits [h, w], neutral grey."""
    img = np.zeros((h, w), np.float32)
    if n == 1:
        list(grid(img, BLACK, 4, 0.5))
    elif n == 2:
        list(grid(img, [0.05, 0.1, 0.3, 1.0], 4, 0.5, 0.9))
    elif n == 3:
        list(grid(img, [3, 10, 30, 100], 4, 5, 0.9))
    elif n == 4:        # a square 15 % darker inside each patch: it vanishes where the display clips
        for x, y, bw, bh, v in grid(img, LIGHTS, 4, 20, 0.28):
            img[y + bh // 3:y + bh * 2 // 3, x + bw // 3:x + bw * 2 // 3] = v * 0.85
    elif n == 5:
        img[h // 8:h * 7 // 8, w // 8:w * 7 // 8] = 400
        img[h * 3 // 8:h * 5 // 8, w * 3 // 8:w * 5 // 8] = 200
    elif n == 6:
        list(grid(img, LADDER, 7, 3))
    return img


class Guid(C.Structure):
    _fields_ = [("b", C.c_ubyte * 16)]

    def __init__(self, s):
        import uuid
        super().__init__((C.c_ubyte * 16)(*uuid.UUID(s).bytes_le))


class SwapDesc(C.Structure):
    _fields_ = [("w", W.UINT), ("h", W.UINT), ("num", W.UINT), ("den", W.UINT), ("fmt", W.UINT), ("scan", W.UINT), ("scale", W.UINT),
                ("samples", W.UINT), ("quality", W.UINT), ("usage", W.UINT), ("buffers", W.UINT), ("hwnd", W.HWND),
                ("windowed", W.BOOL), ("effect", W.UINT), ("flags", W.UINT)]


class TexDesc(C.Structure):
    _fields_ = [(n, W.UINT) for n in ("w", "h", "mips", "array", "fmt", "samples", "quality", "usage", "bind", "cpu", "misc")]


class Mapped(C.Structure):
    _fields_ = [("data", C.c_void_p), ("row", W.UINT), ("depth", W.UINT)]


class OutDesc(C.Structure):
    _fields_ = [("name", C.c_wchar * 32), ("rect", W.RECT), ("att", W.BOOL), ("rot", W.UINT), ("mon", W.HMONITOR), ("bpc", W.UINT),
                ("space", W.UINT), ("prim", C.c_float * 8), ("min", C.c_float), ("max", C.c_float), ("maxfull", C.c_float)]


def call(obj, index, *args, types=()):
    """Method number `index` of a COM object; raises on a failure code."""
    fn = C.cast(C.cast(obj, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))[index]
    hr = C.WINFUNCTYPE(C.c_long, C.c_void_p, *types)(fn)(obj, *args)
    if hr < 0:
        raise OSError(f"COM call {index} failed: {hr & 0xFFFFFFFF:#010x}")
    return hr


def query(obj, iid):
    out = C.c_void_p()
    call(obj, 0, C.byref(Guid(iid)), C.byref(out), types=(C.c_void_p, C.c_void_p))
    return out


def displays():
    f = C.c_void_p()
    C.windll.dxgi.CreateDXGIFactory1(C.byref(Guid("770aae78-f26f-4dba-a829-253c83d1b387")), C.byref(f))
    found, i = [], 0
    while True:
        a = C.c_void_p()
        try:
            call(f, 12, i, C.byref(a), types=(W.UINT, C.c_void_p))
        except OSError:
            return found
        j = 0
        while True:
            o = C.c_void_p()
            try:
                call(a, 7, j, C.byref(o), types=(W.UINT, C.c_void_p))
            except OSError:
                break
            d = OutDesc()
            call(query(o, "068346e8-aaec-4b84-add7-137f513f77a1"), 27, C.byref(d), types=(C.c_void_p,))
            found.append((d, a, o))
            j += 1
        i += 1


class Screen:
    """A window whose pixels are nits."""

    def __init__(self, hwnd, w, h, adapter):
        self.w, self.h = w, h
        self.dev, self.ctx, self.sc = C.c_void_p(), C.c_void_p(), C.c_void_p()
        d = SwapDesc(w=w, h=h, fmt=10, samples=1, usage=0x20, buffers=2, hwnd=hwnd, windowed=True, effect=4)   # FP16, flip discard
        hr = C.windll.d3d11.D3D11CreateDeviceAndSwapChain(adapter, 0, None, 0, None, 0, 7, C.byref(d), C.byref(self.sc), C.byref(self.dev),
                                                          None, C.byref(self.ctx))
        if hr < 0:
            raise OSError(f"D3D11 swap chain: {hr & 0xFFFFFFFF:#010x}")

    def show(self, nits):
        """nits: [h, w] grey or [h, w, 3] linear Rec.709."""
        px = np.ones((self.h, self.w, 4), np.float16)
        px[..., :3] = (nits if nits.ndim == 3 else nits[..., None]) / 80.0
        for _ in range(2):      # both buffers
            t = C.c_void_p()
            call(self.sc, 9, 0, C.byref(Guid("6f15aaf2-d208-4e89-9ab4-489535d34f9c")), C.byref(t), types=(W.UINT, C.c_void_p, C.c_void_p))
            fn = C.cast(C.cast(self.ctx, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))[48]
            C.WINFUNCTYPE(None, C.c_void_p, C.c_void_p, W.UINT, C.c_void_p, C.c_void_p, W.UINT, W.UINT)(fn)(
                self.ctx, t, 0, None, px.ctypes.data, self.w * 8, 0)
            call(t, 2)
            call(self.sc, 8, 1, 0, types=(W.UINT, W.UINT))


def picture(path, h, w):
    """A PQ picture as nits [h, w, 3], scaled to the width, black above and below."""
    img = colour.read_pq(path, w)[:h]
    out = np.zeros((h, w, 3), np.float32)
    y, x = (h - img.shape[0]) // 2, (w - img.shape[1]) // 2
    out[y:y + img.shape[0], x:x + img.shape[1]] = img
    return out


def read_back(scr, output, rect):
    """Nits of the composited desktop in rect (relative to the output), through desktop duplication in FP16."""
    o5 = query(output, "80a07424-ab52-42eb-833c-0c42fd282d98")
    dup, fmt = C.c_void_p(), (W.UINT * 1)(10)
    call(o5, 26, scr.dev, 0, 1, fmt, C.byref(dup), types=(C.c_void_p, W.UINT, W.UINT, C.c_void_p, C.c_void_p))
    info, res = (C.c_ubyte * 48)(), C.c_void_p()
    call(dup, 8, 1000, info, C.byref(res), types=(W.UINT, C.c_void_p, C.c_void_p))
    tex, desc = query(res, "6f15aaf2-d208-4e89-9ab4-489535d34f9c"), TexDesc()
    C.WINFUNCTYPE(None, C.c_void_p, C.c_void_p)(C.cast(C.cast(tex, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))[10])(tex, C.byref(desc))
    if desc.fmt != 10:
        raise OSError(f"desktop format {desc.fmt}, not FP16")
    desc.usage, desc.bind, desc.cpu, desc.misc = 3, 0, 0x20000, 0
    st = C.c_void_p()
    call(scr.dev, 5, C.byref(desc), None, C.byref(st), types=(C.c_void_p, C.c_void_p, C.c_void_p))
    C.WINFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_void_p)(
        C.cast(C.cast(scr.ctx, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))[47])(scr.ctx, st, tex)
    m = Mapped()
    call(scr.ctx, 14, st, 0, 1, 0, C.byref(m), types=(C.c_void_p, W.UINT, W.UINT, W.UINT, C.c_void_p))
    raw = np.frombuffer(C.string_at(m.data, m.row * desc.h), np.float16).reshape(desc.h, m.row // 8, 4)
    x, y, w, h = rect
    return raw[y:y + h, x:x + w, :3].astype(np.float32) * 80


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--display", type=int, help="number from the list this prints; default: the first one with HDR on")
    ap.add_argument("--check", action="store_true", help="small window, read the desktop back, compare")
    ap.add_argument("--image", nargs="+", help="PQ AVIF pictures instead of the test pages")
    a = ap.parse_args()
    if a.image:
        missing = [p for p in a.image if not os.path.isfile(p)]
        if missing:
            sys.exit("no such file: " + ", ".join(missing))
    C.windll.shcore.SetProcessDpiAwareness(2)
    D = displays()
    for i, (d, _, _) in enumerate(D):
        r = d.rect
        print(f"{i}: {d.name} {r.right - r.left}x{r.bottom - r.top}, HDR {'on' if d.space == 12 else 'OFF'}, reports {d.min:g} to {d.max:g} nits")
    n = a.display if a.display is not None else next((i for i, (d, _, _) in enumerate(D) if d.space == 12), 0)
    d, adapter, out = D[n]
    if d.space != 12:
        print("HDR is off on this display: values are relative to its white, not nits")
    W_, H_ = d.rect.right - d.rect.left, d.rect.bottom - d.rect.top
    w, h = (640, 360) if a.check else (W_, H_)
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg="black", cursor="none")
    root.geometry(f"{w}x{h}+{d.rect.left}+{d.rect.top}")
    f = tk.Frame(root, bg="", width=w, height=h)
    f.pack()
    root.update()
    scr = Screen(f.winfo_id(), w, h, adapter)
    if a.check:
        import time
        bad = 0
        for p in (1, 4, 6):
            want = page(p, h, w)
            scr.show(want)
            time.sleep(0.4)
            got = read_back(scr, out, (0, 0, w, h))
            print(f"page {p}: wanted -> on the desktop (R G B), nits")
            for v in np.unique(want[want > 0]):
                k = want == v
                if k.sum() > 300:
                    q = np.median(got[k], 0)
                    bad += bool(np.abs(q / v - 1).max() > 0.03)
                    print(f"  {v:8.4f} -> " + " ".join(f"{c:8.4f}" for c in q))
        root.destroy()
        sys.exit("values differ" if bad else None)
    state, pages = {"p": 0}, 6
    shots = [picture(p, h, w) for p in a.image] if a.image else None

    def go(step):
        state["p"] = (state["p"] + step) % (len(shots) if shots else pages)
        scr.show(shots[state["p"]] if shots else page(state["p"] + 1, h, w))
    for key, step in (("<Right>", 1), ("<space>", 1), ("<Left>", -1)):
        root.bind(key, lambda e, s=step: go(s))
    root.bind("<Escape>", lambda e: root.destroy())
    root.focus_force()
    go(0)
    root.mainloop()


if __name__ == "__main__":
    main()
