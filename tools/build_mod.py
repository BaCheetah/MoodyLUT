"""Build MoodyLUT, write the release zip and install the mod into the game's Mods folder.

Usage: python -I tools/build_mod.py [--game <KCD2 folder>] [--dev] [--looks FILE] [--no-install] [--uninstall]
  The game folder comes from --game or the environment variable KCD2_GAME (always needed: the charts are generated at
  build time from the vanilla charts in the user's game paks and src/looks.json).
  The look BASE replaces the three weather charts (lut_01 / 02 / 03, each on top of its own vanilla chart); dream_lut
  stays untouched. The look and a copy of the vanilla chart also go in as Textures/colorcharts/ml_<look>_cch.dds: the
  script sets them to switch the look off and on while playing.
  Default: the release. Checks VERSION = src/mod/mod.manifest and a "## <VERSION>" section in CHANGELOG.md, writes
            dist/MoodyLUT-<VERSION>.zip (-unreleased while CHANGELOG.md starts with "## Unreleased").
  --variant Green   the same release with another look built in (VARIANTS): dist/MoodyLUT-<VERSION>-Green.zip, same mod id, so
            it replaces the main file in the game.
  --dev     the same mod plus all looks of looks.json and src/dev/moodylut_dev.lua (keys: tools/looks.ahk); no zip.
Zip and install: tools/_moodykit/luamod.py (generated from the MoodySuite toolkit).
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
NAME = 'MoodyLUT'
BASE = 'photo'
# name -> (look, note on top of the README); the look needs a partner '<look>_sdr' in looks.json
VARIANTS = {'Green': ('photo_green', 'THIS IS THE GREEN VERSION: grass and leaves keep more of their colour, halfway between the game and\n'
                                     'the main version of MoodyLUT. Everything else is the same. Install only one of the two.')}
WEATHER_CHARTS = ('lut_01', 'lut_02', 'lut_03')
SRC = os.path.join(make_lut.ROOT, 'src', 'mod')
DEV = os.path.join(make_lut.ROOT, 'src', 'dev', 'moodylut_dev.lua')
DIST = os.path.join(make_lut.ROOT, 'dist', MOD_ID)


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def lua(looks, dev, base=BASE):
    text = 'MoodyLUT_BASE = "%s"\n' % base + read(os.path.join(SRC, MOD_ID + '.lua'))
    if not dev:
        return text
    titles = {'vanilla': 'the game without MoodyLUT', **{n: l['title'] for n, l in looks.items() if n != BASE}}
    table = 'MoodyLUT_LOOKS = {\n%s}\n' % ''.join('\t{ "%s", "%s" },\n' % i for i in titles.items())
    return text + '\n' + table + read(DEV)


def build(game, dev=False, path=None, variant=None):
    """Returns the folder with mod.manifest and Data/moodylut.pak."""
    dist = DIST + ('_dev' if dev else '_' + variant.lower() if variant else '')
    base = VARIANTS[variant][0] if variant else BASE
    looks = make_lut.looks(path)
    van = lutlib.read_vanilla_raw(game)
    charts = make_lut.charts(game, path=path)
    files = {'ml_vanilla': van['lut_02']}
    files.update(('ml_' + n, lutlib.encode_dds(charts[n])) for n in (charts if dev else [base, base + '_sdr']))
    files.update((n, lutlib.encode_dds(make_lut.build(lutlib.decode_dds(van[n]), looks[base]))) for n in WEATHER_CHARTS)
    os.makedirs(os.path.join(dist, 'Data'), exist_ok=True)
    with open(os.path.join(SRC, 'mod.manifest'), encoding='utf-8', newline='') as f:
        manifest = f.read()
    if variant:
        manifest = manifest.replace('<name>%s</name>' % NAME, '<name>%s %s</name>' % (NAME, variant))
    with open(os.path.join(dist, 'mod.manifest'), 'w', encoding='utf-8', newline='') as f:
        f.write(manifest)
    with zipfile.ZipFile(os.path.join(dist, 'Data', MOD_ID + '.pak'), 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('Scripts/Mods/%s.lua' % MOD_ID, lua(looks, dev, base))
        for name, data in files.items():
            z.writestr(lutlib.chart_path(name), data)
    return dist


def variant_zip(dist, version, variant):
    """The release zip under the variant's own name, with its note on top of the README."""
    path = luamod.release_zip(make_lut.ROOT, '%s-%s' % (NAME, variant), MOD_ID, dist, version)
    out = path.replace('%s-%s-%s' % (NAME, variant, version), '%s-%s-%s' % (NAME, version, variant))
    with zipfile.ZipFile(path) as z:
        files = {i.filename: z.read(i) for i in z.infolist()}
    readme = 'Mods/%s/README.txt' % MOD_ID
    nl = b'\r\n' if b'\r\n' in files[readme] else b'\n'
    files[readme] = VARIANTS[variant][1].encode().replace(b'\n', nl) + nl * 2 + files[readme]
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    os.remove(path)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--game', default=os.environ.get(luamod.GAME_ENV))
    ap.add_argument('--dev', action='store_true', help='with all looks and the keys, no release zip')
    ap.add_argument('--variant', choices=list(VARIANTS), help='the release with another look built in, own zip')
    ap.add_argument('--looks', help='with --dev: another looks file, e.g. a candidate set for a tuning run')
    ap.add_argument('--no-install', action='store_true', help='only build dist/')
    ap.add_argument('--uninstall', action='store_true', help='remove the mod folder and its mod_order.txt line')
    a = ap.parse_args()
    if not a.game:
        sys.exit('No game folder: pass --game <KCD2 folder> or set %s.' % luamod.GAME_ENV)
    if a.variant and a.dev:
        sys.exit('--variant is a release build, the dev build has all looks.')
    if a.looks and not a.dev:
        sys.exit('--looks needs --dev: the release is always built from src/looks.json.')
    if a.uninstall:
        luamod.uninstall(MOD_ID, a.game)
        return
    if not a.dev:
        version = luamod.read_version(make_lut.ROOT)
        luamod.check_release(make_lut.ROOT, SRC, version)
    dist = build(a.game, a.dev, a.looks, a.variant)
    print('built: ' + dist)
    if not a.dev:
        print('zip:   ' + (variant_zip(dist, version, a.variant) if a.variant
                          else luamod.release_zip(make_lut.ROOT, NAME, MOD_ID, dist, version)))
    if not a.no_install:
        luamod.install(MOD_ID, dist, a.game)


if __name__ == '__main__':
    main()
