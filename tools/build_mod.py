"""Build MoodyLUT, write the release zip and install the mod into the game's Mods folder.

Usage: python -I tools/build_mod.py [--game <KCD2 folder>] [--dev] [--looks FILE] [--no-install] [--uninstall]
  The game folder comes from --game or the environment variable KCD2_GAME (always needed: the charts are generated at
  build time from the vanilla charts in the user's game paks and src/looks.json).
  The look BASE replaces the three weather charts (lut_01 / 02 / 03, each on top of its own vanilla chart); dream_lut
  stays untouched. The look and a copy of the vanilla chart also go in as Textures/colorcharts/ml_<look>_cch.dds: the
  script sets them to switch the look off and on while playing.
  Default: the release. Checks VERSION = src/mod/mod.manifest and a "## <VERSION>" section in CHANGELOG.md, writes
            dist/MoodyLUT-<VERSION>.zip (-unreleased while CHANGELOG.md starts with "## Unreleased").
  --dev     the same mod plus all looks of looks.json and src/dev/moodylut_dev.lua (keys: tools/looks.ahk); no zip.
Zip and install: tools/_moodykit/luamod.py (generated from the MoodySuite toolkit).
"""
import argparse
import os
import shutil
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lutlib  # noqa: E402
import make_lut  # noqa: E402
from _moodykit import luamod  # noqa: E402

MOD_ID = 'moodylut'
NAME = 'MoodyLUT'
BASE = 'photo'
WEATHER_CHARTS = ('lut_01', 'lut_02', 'lut_03')
SRC = os.path.join(make_lut.ROOT, 'src', 'mod')
DEV = os.path.join(make_lut.ROOT, 'src', 'dev', 'moodylut_dev.lua')
DIST = os.path.join(make_lut.ROOT, 'dist', MOD_ID)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def lua(looks, dev):
    text = 'MoodyLUT_BASE = "%s"\n' % BASE + read(os.path.join(SRC, MOD_ID + '.lua'))
    if not dev:
        return text
    titles = {'vanilla': 'the game without MoodyLUT', **{n: l['title'] for n, l in looks.items() if n != BASE}}
    table = 'MoodyLUT_LOOKS = {\n%s}\n' % ''.join('\t{ "%s", "%s" },\n' % i for i in titles.items())
    return text + '\n' + table + read(DEV)


def build(game, dev=False, path=None):
    """Returns the folder with mod.manifest and Data/moodylut.pak."""
    dist = DIST + ('_dev' if dev else '')
    looks = make_lut.looks(path)
    van = lutlib.read_vanilla_raw(game)
    charts = make_lut.charts(game, path=path)
    files = {'ml_vanilla': van['lut_02']}
    files.update(('ml_' + n, lutlib.encode_dds(charts[n])) for n in (charts if dev else [BASE, BASE + '_sdr']))
    files.update((n, lutlib.encode_dds(make_lut.build(lutlib.decode_dds(van[n]), looks[BASE]))) for n in WEATHER_CHARTS)
    os.makedirs(os.path.join(dist, 'Data'), exist_ok=True)
    shutil.copyfile(os.path.join(SRC, 'mod.manifest'), os.path.join(dist, 'mod.manifest'))
    with zipfile.ZipFile(os.path.join(dist, 'Data', MOD_ID + '.pak'), 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('Scripts/Mods/%s.lua' % MOD_ID, lua(looks, dev))
        for name, data in files.items():
            z.writestr(lutlib.chart_path(name), data)
    return dist


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--game', default=os.environ.get(luamod.GAME_ENV))
    ap.add_argument('--dev', action='store_true', help='with all looks and the keys, no release zip')
    ap.add_argument('--looks', help='with --dev: another looks file, e.g. a candidate set for a tuning run')
    ap.add_argument('--no-install', action='store_true', help='only build dist/')
    ap.add_argument('--uninstall', action='store_true', help='remove the mod folder and its mod_order.txt line')
    a = ap.parse_args()
    if not a.game:
        sys.exit('No game folder: pass --game <KCD2 folder> or set %s.' % luamod.GAME_ENV)
    if a.looks and not a.dev:
        sys.exit('--looks needs --dev: the release is always built from src/looks.json.')
    if a.uninstall:
        luamod.uninstall(MOD_ID, a.game)
        return
    if not a.dev:
        version = luamod.read_version(make_lut.ROOT)
        luamod.check_release(make_lut.ROOT, SRC, version)
    dist = build(a.game, a.dev, a.looks)
    print('built: ' + dist)
    if not a.dev:
        print('zip:   ' + luamod.release_zip(make_lut.ROOT, NAME, MOD_ID, dist, version))
    if not a.no_install:
        luamod.install(MOD_ID, dist, a.game)


if __name__ == '__main__':
    main()
