"""MoodyLUT: reference photos for the look, local only (never committed).

    python -I tools/refs.py fetch [--per 8]     Wikimedia Commons photos -> notes/refs/img/
    python -I tools/refs.py add <photo> ...     own photos, theme "own"
    python -I tools/refs.py page                notes/refs/index.html: click what you like
    python -I tools/refs.py stats [picks.json]  colour statistics of all / the liked photos

Slow on purpose (API rate limit). Source page, author and
license of every file go into notes/refs/refs.json. The photos are eye references
and statistics; nothing of them enters a chart or a build.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFS = os.path.join(ROOT, "notes", "refs")
API = "https://commons.wikimedia.org/w/api.php"
PAUSE = 1.5    # seconds between category requests
UA = "look-reference-fetcher/0.1 (python-urllib)"
THEMES = {      # Commons categories
    "places": ["Trosky Castle", "Views of Kutná Hora", "Saint Barbara's Church (Kutná Hora)", "Hrubá Skála Rock Town",
               "Bohemian Paradise", "Prachov Rocks"],
    "castles": ["Burg Eltz", "Wartburg", "Marksburg", "Karlštejn Castle", "Burghausen Castle", "Kokořín Castle"],
    "village": ["Hessenpark", "Freilichtmuseum Glentleiten", "Wallachian Open Air Museum", "Fränkisches Freilandmuseum",
                "Open-air museum in Přerov nad Labem"],
    "cloth": ["Medieval reenactment", "Natural dyes", "Linen fabrics", "Woolen fabrics", "Historical reenactment in Germany"],
    "armour": ["Medieval armour", "Gothic plate armour", "Mail (armour)"],
    "woods": ["Beech forests in Germany", "Forests of the Czech Republic", "Meadows in the Czech Republic",
              "Forest paths in Germany"],
    "overcast": ["Overcast", "Fog in Germany", "Fog in the Czech Republic", "Rain in Germany"],
    "low_sun": ["Sunsets of Germany", "Sunsets of the Czech Republic", "Golden hour (photography)", "Blue hour in Germany"],
    "fire_night": ["Candlelight", "Campfires", "Moonlight", "Torches", "Blacksmiths at work"],
    "interior": ["Interiors of castles in Germany", "Interior of Burg Eltz", "Medieval kitchens", "Half-timbered interiors"],
}


def get(url: str) -> bytes:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or attempt == 3:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 10 * (attempt + 1)) + 2)
    raise RuntimeError(url)


def members(category: str) -> list[dict]:
    """Large landscape JPEGs of a category, in category order."""
    q = {"action": "query", "format": "json", "generator": "categorymembers", "gcmtitle": "Category:" + category,
         "gcmtype": "file", "gcmlimit": 50, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
         "iiurlwidth": 1280, "iiextmetadatafilter": "Artist|LicenseShortName"}
    d = json.loads(get(API + "?" + urllib.parse.urlencode(q)))
    if "error" in d:
        print(f"  {category}: {d['error'].get('code')}", flush=True)
    out = []
    for p in d.get("query", {}).get("pages", {}).values():
        i = p.get("imageinfo", [{}])[0]
        if i.get("mime") == "image/jpeg" and i["width"] >= 2400 and i["width"] > i["height"] * 1.2:
            out.append(p)
    return sorted(out, key=lambda p: p["title"])


def fetch(per: int) -> None:
    os.makedirs(os.path.join(REFS, "img"), exist_ok=True)
    index = os.path.join(REFS, "refs.json")
    refs = json.load(open(index, encoding="utf-8")) if os.path.exists(index) else {}
    for theme, categories in THEMES.items():
        found = []
        for c in categories:
            found.append((c, members(c)))
            time.sleep(PAUSE)
        found = [(c, m) for c, m in found if m]
        each = -(-per // max(1, len(found)))
        for c, m in found:
            for p in m[::max(1, len(m) // each)][:each]:     # spread over the category, not one photo series
                name = f"{theme}_{p['pageid']}.jpg"
                if name in refs or sum(r["theme"] == theme for r in refs.values()) >= per + 2:
                    continue
                info = p["imageinfo"][0]
                data = get(info["thumburl"])
                if data[:2] != b"\xff\xd8":
                    continue
                with open(os.path.join(REFS, "img", name), "wb") as f:
                    f.write(data)
                meta = info.get("extmetadata", {})
                refs[name] = {"theme": theme, "category": c, "title": p["title"], "page": info["descriptionurl"],
                              "author": re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()[:120],
                              "license": meta.get("LicenseShortName", {}).get("value", "")}
                time.sleep(0.6)
        print(f"{theme:12s} {sum(r['theme'] == theme for r in refs.values())}   "
              + ", ".join(f"{c} {len(m)}" for c, m in found), flush=True)
        with open(index, "w", encoding="utf-8") as f:
            json.dump(refs, f, ensure_ascii=False, indent=1)


PAGE = """<!DOCTYPE html><html lang="de"><meta charset="utf-8"><title>MoodyLUT Referenzen</title>
<style>body{margin:0;background:#161616;color:#ccc;font:15px system-ui}header{position:sticky;top:0;background:#161616;
padding:12px 20px;display:flex;gap:20px;align-items:center;z-index:2}h2{margin:24px 20px 8px;font-size:17px}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:10px;padding:0 20px}
figure{margin:0;position:relative;outline:3px solid transparent;cursor:pointer}img{width:100%;height:240px;
object-fit:cover;display:block}figure.like{outline-color:#6fbf73}figure.no{outline-color:#a33}figure.no img{opacity:.3}
figcaption{font-size:12px;color:#888;padding:4px 0}a{color:#999}button{font:inherit;padding:6px 14px}</style>
<header><b>Klick: gefällt mir. Nochmal: passt nicht. Nochmal: neutral.</b><span id="n"></span>
<button id="s">picks.json speichern</button></header>%s
<script>const K='moodylut-picks',P=JSON.parse(localStorage.getItem(K)||'{}');
function show(){document.querySelectorAll('figure').forEach(f=>f.className=P[f.id]||'');
const v=Object.values(P);n.textContent=v.filter(x=>x=='like').length+' gefallen, '+v.filter(x=>x=='no').length+' raus';
localStorage.setItem(K,JSON.stringify(P))}
document.querySelectorAll('figure').forEach(f=>f.onclick=e=>{if(e.target.tagName=='A')return;
const c=P[f.id];if(!c)P[f.id]='like';else if(c=='like')P[f.id]='no';else delete P[f.id];show()});
s.onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(P,null,1)]));
a.download='picks.json';a.click()};show()</script></html>"""


def page() -> None:
    refs = json.load(open(os.path.join(REFS, "refs.json"), encoding="utf-8"))
    body = ""
    for theme in ["own", *THEMES]:
        body += f"<h2>{theme}</h2><div class=g>"
        for name, r in refs.items():
            if r["theme"] == theme:
                title = html.escape(r["title"].removeprefix("File:").rsplit(".", 1)[0][:70])
                body += (f'<figure id="{name}"><img loading=lazy src="img/{name}"><figcaption>{title} '
                         f'<a href="{html.escape(r["page"])}">Quelle</a></figcaption></figure>')
        body += "</div>"
    out = os.path.join(REFS, "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(PAGE.replace("%s", body, 1))
    print(out)


def add(files: list[str]) -> None:
    """Own photos (theme 'own'), scaled copies without metadata."""
    os.makedirs(os.path.join(REFS, "img"), exist_ok=True)
    index = os.path.join(REFS, "refs.json")
    refs = json.load(open(index, encoding="utf-8")) if os.path.exists(index) else {}
    for f in files:
        name = "own_" + os.path.splitext(os.path.basename(f))[0] + ".jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf", "scale=1280:-2", "-map_metadata", "-1", "-q:v", "2",
                        os.path.join(REFS, "img", name)], check=True)
        refs[name] = {"theme": "own", "title": os.path.basename(f), "page": "", "author": "own photo", "license": ""}
    with open(index, "w", encoding="utf-8") as fh:
        json.dump(refs, fh, ensure_ascii=False, indent=1)


def stats(picks: str | None) -> None:
    import numpy as np
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import colour
    refs = json.load(open(os.path.join(REFS, "refs.json"), encoding="utf-8"))
    liked = {k for k, v in json.load(open(picks, encoding="utf-8")).items() if v == "like"} if picks else set(refs)
    rows: dict[str, list] = {}
    for name in liked & set(refs):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(REFS, "img", name), "-vf", "scale=320:-2",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        rgb = np.frombuffer(raw, np.uint8).reshape(-1, 3) / 255.0
        rows.setdefault(refs[name]["theme"], []).append(colour.describe(colour.srgb_to_linear(rgb)))
    print(colour.HEAD)
    for theme, r in sorted(rows.items()):
        print(colour.line(f"{theme} ({len(r)})", colour.median(r)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch").add_argument("--per", type=int, default=8)
    sub.add_parser("page")
    sub.add_parser("add").add_argument("files", nargs="+")
    sub.add_parser("stats").add_argument("picks", nargs="?")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.per)
        page()
    elif a.cmd == "page":
        page()
    elif a.cmd == "add":
        add(a.files)
        page()
    else:
        stats(a.picks)


if __name__ == "__main__":
    main()
