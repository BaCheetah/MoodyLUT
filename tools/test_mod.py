"""Run the MoodyLUT script against a fake game (needs lupa): python -I tools/test_mod.py

Checks what the game cannot show quickly: SDR at the start (colours only), HDR switched while playing, polls while the
look is off, loads, ml_off / ml_on / ml_shadows, the depth kept in the save, the dev build's commands, and that no console
line is longer than 80 columns.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mod  # noqa: E402
import make_lut  # noqa: E402

FAKE = r'''
cv = { r_HDROutput = 1, r_HDRTonemappingShadowWH = 1.1, r_HDRTonemappingLinearStartWH = 0.22, r_HDRTonemappingContrastWH = 1 }
logs, charts, notes, timers, cmds, files = {}, {}, {}, {}, {}, {}
System = {
  LogAlways = function(s) logs[#logs + 1] = s end,
  GetCVar = function(n) if cv[n] == nil then return end return cv[n] end,
  SetCVar = function(n, v) assert(cv[n] ~= nil, n); cv[n] = v end,
  ExecuteCommand = function(c) charts[#charts + 1] = c:match("^r_ColorGradingChartImage Textures/colorcharts/ml_(.+)_cch%.dds$") or c end,
  AddCCommand = function(n, f) cmds[n] = f end,
  IsHDRSupported = function() return 1 end,
}
Game = { HideInfoText = function() end, SendInfoText = function(s) assert(s:match("^%d") and not s:find(" "), s); notes[#notes + 1] = s end }
Script = { SetTimer = function(ms, f) lastId = (lastId or 0) + 1; timers[#timers + 1] = { lastId, f }; return lastId end,
  KillTimer = function(id) kills = (kills or 0) + 1; for k, x in ipairs(timers) do if x[1] == id then table.remove(timers, k) return end end end }
vars = {}
Variables = { SetGlobal = function(n, v) vars[n] = v end, GetGlobal = function(n) return vars[n] or 0 end }
UIAction = { RegisterEventSystemListener = function(t, _, _, fn) listener = function() timers = {}; t[fn](t) end end }
dofile = function(f) if files[f] then return files[f] end error("no file") end
function tick() local t = timers; timers = {}; for _, x in ipairs(t) do x[2]() end end
function run(name, line) assert(loadstring((cmds[name]:gsub("%%line", function() return '"' .. (line or "") .. '"' end))))() end
function load_save() listener() end
'''


def game(dev=False, hdr=1, base=build_mod.BASE):
    from lupa import luajit21
    rt = luajit21.LuaRuntime()
    rt.execute(FAKE)
    g = rt.globals()
    g.cv['r_HDROutput'] = hdr
    rt.execute(build_mod.lua(make_lut.looks(), dev, base))
    return rt, g


def curve(g):
    return tuple(round(g.cv['r_HDRTonemapping%sWH' % n], 3) for n in ('Shadow', 'LinearStart', 'Contrast'))


VANILLA, LOOK = (1.1, 0.22, 1), (1.67, 0.08, 1.1)
count = 0


def check(what, got, want):
    global count
    count += 1
    if got != want:
        sys.exit('FAIL %s: %r, expected %r' % (what, got, want))


def main():
    charts = lambda g: list(g.charts.values())
    for dev in (False, True):
        tag = 'dev ' if dev else 'release '
        rt, g = game(dev)
        check(tag + 'start: nothing touched', (charts(g), curve(g)), ([], VANILLA))
        g.load_save(); g.tick()
        check(tag + 'load with HDR: the pak shows the look', (charts(g), curve(g)), ([], LOOK))
        g.tick(); g.tick()
        check(tag + 'polls with the look on set nothing', charts(g), [])
        g.run('ml_off')
        check(tag + 'ml_off', (charts(g), curve(g)), (['vanilla'], VANILLA))
        g.tick(); g.tick()
        check(tag + 'off: again with every poll (fast travel, waiting)', charts(g), ['vanilla'] * 3)
        g.load_save()
        check(tag + 'off stays off over a load', (charts(g), curve(g)), (['vanilla'] * 4, VANILLA))
        g.tick()
        check(tag + 'off after a load: polls go on', charts(g), ['vanilla'] * 5)
        g.run('ml_on')
        check(tag + 'ml_on', (charts(g)[-1], curve(g)), ('photo', LOOK))
        check(tag + 'no warning with HDR', len(g.notes) if not dev else 0, 0)
        for line, want in (('deeper', 1.73), ('deeper', 1.78), ('deeper', 1.84), ('deeper', 1.84), ('1.5', 1.61), ('1.10', 1.1),
                           ('lighter', 1.1), ('deeper', 1.25), ('1.3', 1.37), ('deeper', 1.49), ('1.55', 1.67), ('nonsense', 1.67),
                           ('', 1.67)):
            g.run('ml_shadows', line)
            check(tag + 'ml_shadows ' + line, curve(g)[0], want)
        n = len(charts(g)); g.run('ml'); g.load_save(); g.load_save(); g.tick()
        check(tag + 'loads do not add up', (curve(g), len(charts(g))), (LOOK, n))
        g.run('ml_shadows', '1.30'); g.load_save()
        check(tag + 'depth kept in the save', (curve(g)[0], g.vars['ml_depth']), (1.37, 130))
        g.vars['ml_depth'] = 0; g.load_save()
        check(tag + 'save without a depth: the mod value', curve(g)[0], 1.67)
        g.vars['ml_depth'] = 165; g.load_save()
        check(tag + 'depth of another save', curve(g)[0], 1.78)
        g.run('ml_shadows', '1.55')

        g.cv['r_HDROutput'] = 0; g.tick(); g.tick(); g.tick()
        check(tag + 'HDR switched off in game: SDR colours', (charts(g)[-1], curve(g), len(g.notes)), ('photo_sdr', VANILLA, 1))
        g.run('ml_shadows', 'deeper'); g.run('ml')
        check(tag + 'no curve without HDR', curve(g), VANILLA)
        g.run('ml_off'); g.tick()
        check(tag + 'ml_off on SDR: vanilla', (charts(g)[-2:], curve(g)), (['vanilla', 'vanilla'], VANILLA))
        g.run('ml_on')
        g.run('ml_shadows', '1.55'); g.cv['r_HDROutput'] = 1; g.tick()
        check(tag + 'HDR back on', (charts(g)[-1], curve(g)), ('photo', LOOK))
        n = len(charts(g)); g.tick(); g.tick()
        check(tag + 'look on: polls set nothing', len(charts(g)), n)

        rt, g = game(dev, hdr=0)
        g.load_save()
        check(tag + 'load without HDR: SDR colours', (charts(g), curve(g)), (['photo_sdr'], VANILLA))
        g.tick(); g.tick(); g.tick()
        check(tag + 'one note, chart with every poll', (charts(g), len(g.notes)), (['photo_sdr'] * 4, 1))
        g.load_save(); g.tick()
        check(tag + 'no second note after a load', len(g.notes), 1)
        g.run('ml_on')
        check(tag + 'ml_on without HDR', (charts(g)[-1], curve(g), len(g.notes)), ('photo_sdr', VANILLA, 2))
        g.cv['r_HDROutput'] = None; g.tick()
        check(tag + 'setting not readable = off', curve(g), VANILLA)
        long = [l for l in g.logs.values() if len(l) > 80]
        check(tag + 'line length', long, [])
        check(tag + 'errors', [l for l in g.logs.values() if 'error' in l], [])
        check(tag + 'dev parts', ('mld' in list(g.cmds.keys()), 'moodylut_in' in build_mod.lua(make_lut.looks(), dev)), (dev, dev))

    for dev in (False, True):
        for stolen in ((1,), (1, 2)):       # another mod kills our new poll by its number, in the worst case the first look too
            rt, g = game(dev, hdr=0)
            g.load_save()
            keys = 1 if dev else 0          # the dev build arms its key timer first
            for i in reversed(stolen):
                rt.execute('table.remove(timers, %d)' % (i + keys))
            n = len(charts(g)); g.tick(); lost = [l for l in g.logs.values() if 'timer lost' in l]
            check('stolen timer %s: noticed once' % (stolen,), len(lost), 1)
            g.tick(); g.tick()
            check('stolen timer %s: one poll runs again' % (stolen,), len(charts(g)) - n, 2)
        check('never kills a timer', g.kills or 0, 0)
    rt, g = game()
    g.load_save(); rt.execute('old = timers'); g.load_save()
    rt.execute('for _, x in ipairs(old) do x[2]() end')     # should timers of the last load still fire
    check('timers of the load before do nothing', (charts(g), len(list(g.timers.values()))), ([], 3))

    rt, g = game(True)
    g.load_save()
    g.files['moodylut_in.lua'] = rt.table_from(['1', 'ab']); g.tick()
    check('key F7', charts(g)[-1], 'vanilla')
    g.files['moodylut_in.lua'] = rt.table_from(['2', 'ab']); g.tick(); g.tick()
    check('key F7 again', charts(g), ['vanilla', 'photo'])
    g.run('mld', 'photo_v3')
    check('look by name', charts(g)[-1], 'photo_v3')
    g.load_save()
    check('a look that is not in the pak charts is set again on a load', (charts(g)[-1], len(charts(g))), ('photo_v3', 4))
    g.run('mld', 'lights')
    check('lights off', curve(g), (1.55, 0.22, 1))
    looks = make_lut.looks()
    for name, (base, _) in build_mod.VARIANTS.items():
        check(name + ': look and SDR partner exist', (base in looks, base + '_sdr' in looks), (True, True))
        rt, g = game(base=base)
        g.load_save(); g.tick()
        check(name + ': load with HDR, the pak shows the look', (charts(g), curve(g)), ([], LOOK))
        g.run('ml_off'); g.run('ml_on')
        check(name + ': off and on', charts(g), ['vanilla', base])
        g.cv['r_HDROutput'] = 0; g.tick()
        check(name + ': SDR colours', charts(g)[-1], base + '_sdr')
        check(name + ': line length', [l for l in g.logs.values() if len(l) > 80], [])
    print('ok: %d checks' % count)


if __name__ == '__main__':
    main()
