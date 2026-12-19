"""Build the MoodyLUT dev mod (looks as charts + live switch) and install it into the game's Mods folder.

Usage: python -I tools/build_mod.py [--game <KCD2 folder>] [--looks FILE] [--no-install] [--uninstall]
  The game folder comes from --game or the environment variable KCD2_GAME.
  Charts are generated at build time from the vanilla charts in the user's game paks and src/looks.json.
  The look BASE replaces the three weather charts (lut_01 / 02 / 03, each on top of its own vanilla chart); dream_lut
  stays untouched. All looks and a copy of the vanilla chart also go in as Textures/colorcharts/ml_<look>_cch.dds:
  the script sets BASE where the game uses no chart (after a load) and switches the others to compare.
The install step is tools/_moodykit/luamod.py (generated from the MoodySuite toolkit).
"""
import argparse
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lutlib  # noqa: E402
import make_lut  # noqa: E402
from _moodykit import luamod  # noqa: E402

MOD_ID = 'moodylut'
BASE = 'photo'
WEATHER_CHARTS = ('lut_01', 'lut_02', 'lut_03')
SRC = os.path.join(make_lut.ROOT, 'src', 'mod')
DIST = os.path.join(make_lut.ROOT, 'dist', MOD_ID)


def build(game, path=None):
    pak = luamod.build(SRC, MOD_ID, DIST)
    looks = make_lut.looks(path)
    van = lutlib.read_vanilla_raw(game)
    files = {'ml_vanilla': van['lut_02']}
    files.update(('ml_' + n, lutlib.encode_dds(c)) for n, c in make_lut.charts(game, path=path).items())
    files.update((n, lutlib.encode_dds(make_lut.build(lutlib.decode_dds(van[n]), looks[BASE]))) for n in WEATHER_CHARTS)
    titles = {'vanilla': 'the game without MoodyLUT', **{n: l['title'] for n, l in looks.items() if n != BASE}}
    table = 'MoodyLUT_BASE = "%s"\nMoodyLUT_LOOKS = {\n%s}\n' % (
        BASE, ''.join('\t{ "%s", "%s" },\n' % i for i in titles.items()))
    with open(os.path.join(SRC, MOD_ID + '.lua'), encoding='utf-8') as f:
        lua = table + f.read()
    with zipfile.ZipFile(pak, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('Scripts/Mods/%s.lua' % MOD_ID, lua)
        for name, data in files.items():
            z.writestr(lutlib.chart_path(name), data)
    return pak


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--game', default=os.environ.get(luamod.GAME_ENV))
    ap.add_argument('--no-install', action='store_true', help='only build dist/')
    ap.add_argument('--uninstall', action='store_true', help='remove the mod folder and its mod_order.txt line')
    ap.add_argument('--looks', help='another looks file, e.g. a candidate set for a tuning run')
    a = ap.parse_args()
    if not a.game:
        sys.exit('No game folder: pass --game <KCD2 folder> or set %s.' % luamod.GAME_ENV)
    if a.uninstall:
        luamod.uninstall(MOD_ID, a.game)
        return
    print('built: ' + build(a.game, a.looks))
    if not a.no_install:
        luamod.install(MOD_ID, DIST, a.game)


if __name__ == '__main__':
    main()
