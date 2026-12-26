# MoodyLUT — Plan

Own colour grading for *Kingdom Come: Deliverance II*, part of the Moody suite. Facts: [FINDINGS.md](FINDINGS.md).

## 0. Starting point and stance
- The player likes the vanilla look. Vanilla grading is mostly **TOD profile values** (film curve, saturation, colour balance per weather) plus three almost-neutral charts (findings §3, §4). So MoodyLUT is **Vanilla+**: every look is a small delta on top of the vanilla chart, and each delta has to earn its place in a side-by-side shot. "Looks different" is not enough; "looks more like being there" is.
- What a LUT can and cannot do: it runs after tone mapping, in sRGB, on 16³ × 8 bit (findings §1). It can shape tint, contrast, saturation and hue per colour region. It cannot recover highlights, cannot know the time of day, depth, or whether a pixel is sky, and strong curves band.
- Suite rules carry over: no quality cvars, no high-frequency timers, no -devmode, quest / dream visuals win, small toggleable modules, every module off = exact vanilla.

## 1. The levers (what "more than a LUT" can mean)

| # | Lever | Knows | Live? | Cost / risk | Status |
|---|---|---|---|---|---|
| L1 | **Weather charts** `lut_01/02/03` (data pak) | weather (3 classes) | restart | none, conflict-free | proven (old extract) |
| L2 | **Runtime chart** `r_ColorGradingChartImage <path>` from Lua | anything Lua knows (hour, indoors, regime) | yes? | Lua only | ❓ S1 |
| L3 | **Grading parameters** `ColorGrading_*` / `Global_User_*` via `System.SetPostProcessFxParam` | same | yes? | Lua only; TOD may overwrite each frame | ❓ S2 |
| L4 | **Shader** `HDRPostProcess.cfx` patch (engine pak) | per pixel, eye adaptation, HDR values before tone mapping | restart | ShaderCacheGen pipeline (copy MoodyClouds), one `pak.cfg` line, re-patch after game updates | possible |
| L5 | TOD profile values (`mission_mission0.xml`) | weather × hour | restart | whole-file override, quest edits lost | rejected (suite rule) |

The interesting part is L2 / L3 / L4: they turn a static filter into **mood that follows the situation** — the same idea as MoodyWeather's moods, but for colour.

## 2. Spikes (Phase 0, one or two game sessions)
Done with a small probe extension in MoodyLab (`mwp_lut …`, `mwp_fx …`), logged to `kcd.log`, screenshots with HDR output **off** (findings MoodyClouds §5), each at one fixed spot and weather.

| ID | Question | Test | Decides |
|---|---|---|---|
| S1 | Does `r_ColorGradingChartImage` switch the chart live from mod Lua (no devmode)? Path format (`Textures/colorcharts/x_cch.dds` from a Mods pak)? Does it fade, persist over weather blends, saves, cutscenes, dream? Does it *replace* or *stack on* the weather chart? | Ship 6 test charts (identity, greyscale, strong red, …) in one pak; switch via console | L2, and **10+ looks per restart** for tuning |
| S2 | Do `ColorGrading_Saturation`, `_PhotoFilterColor`, `_minInput…` (+`_Offset`) or `Global_User_*` change the picture? Do they stick, or does TOD reset them every frame? | `GetPostProcessFxParam` read-back each second while setting once | L3 (no-restart tuning, smooth fades) |
| S3 | `r_ColorGradingCharts`, `_Filters`, `_Levels`, `_SelectiveColor` values in vanilla; what does `r_ColorGrading 0` disable? | read, toggle, screenshot | understanding / A-B against "no grading" (2026-12-06: vanilla values all 1, shader gates only the chart: FINDINGS §8; toggle shots still open) |
| S4 | Charts during a weather blend: merged smoothly (L1 changes fade with the weather)? | `mwp_set` lut_01 profile → lut_03 profile with blend 600 | L1 quality |
| S5 | Banding: a strong S-curve chart on sky gradients and fog, SDR and HDR | test chart, screenshots | how far curves may go; whether L4 dither is needed |
| S6 | HDR output: same chart in SDR vs HDR on the player's display | by eye | tune in SDR, check in HDR |
| S7 | Does anything except `dream` use `dream_lut` (flashbacks, drunk, unconscious)? | grep tables / scripts in `extract/` | leave it alone, or match it. ✅ 2026-12-06 (FINDINGS §7): only profile `q_dream`, selected by the game code; which states use it is open |

## 3. Phases

### Phase 1 — Tooling (no game needed)
- `tools/lutlib.py` ✅ (read / write charts byte-exact, apply, `.cube`), `tools/inspect_luts.py` ✅.
- `tools/make_lut.py`: look file (`src/looks/<name>.json`) → chain of named ops applied **after the vanilla chart** (`vanilla ∘ ops`): exposure, lift / gamma / gain per channel, contrast around mid grey, saturation, vibrance, white balance (temperature / tint), split toning (shadows / highlights hue + amount), black / white point, hue-selective saturation (greens, skin, sky blue). One section per chart. Ops are smooth and monotone by construction (no banding traps).
- `tools/preview.py`: applies only the **ops** (screenshots are already vanilla-graded) to reference screenshots via ffmpeg `lut3d` and writes side-by-side and before/after-split PNGs into `preview/` (git-ignored). Kills obvious bad ideas before a restart.
- `tools/build_mod.py`: data pak `Mods\moodylut\Data\moodylut.pak` with the three charts (+ `mod_order.txt`), refuses while `KingdomCome.exe` runs; `--uninstall`. A **test build** packs up to N candidate looks under extra names for S1 switching.
- `docs/rounds.md`: one line per round (look, params, spot, weather, verdict).
- Reference shot set: ~12 screenshots, fixed spots × {sunny, overcast, storm, fog, dusk, night, interior, skin close-up}.

### Phase 2 — Vanilla+ weather charts (L1)
Candidate directions, all subtle (deltas ≤ ~10 levels), picked per weather class:
- **Clear (lut_03 / lut_02)**: warm sunlight vs. slightly cooler shadows (split toning by luminance), greens a touch less neon-yellow, skies a touch deeper; vanilla's mid darkening kept.
- **Neutral (lut_02)**: remove the green tint and the black lift (3 → 0) or keep it as "air"; mild vibrance (raises muted colours, leaves saturated ones).
- **Dark / storm (lut_01)**: colder, slightly desaturated, more separation in the low mids so storms read heavy, not muddy.
- Skin tones protected (hue-selective) in all three.
Loop: preview → test build with 3–6 candidates → S1 switch or weather switch → shots → `rounds.md`. Target: a 1.0 of MoodyLUT that is only this, conflict-free with every other mod.

### Phase 3 — Moods by situation (L2 / L3, only if S1 or S2 pass)
A small Lua module (`moodylut.lua`, mod id `moodylut`), game-hour driven, fades over game minutes, never per frame:
- **Golden hour / blue hour**: warm lift around sunrise / sunset, cool blue after sunset (vanilla profiles are flat over the day, findings §4, so this is new mood, not a fight with vanilla).
- **Moonlight nights**: blue shift and lower colour in the dark (a LUT can only do it for dark pixels; the module knows it is night and can do it properly).
- **After rain**: slightly richer, clearer colour for an hour after rain stops (`EnvironmentModule.GetRainIntensity()` falling).
- **Fog days**: muted, pale look for `q_M48_foggy_no_rain` / MoodyWeather's fog regime, which has no chart at all today.
- **Interiors**: warmer, candle-lit feel (MoodyWeather already detects indoors).
- Optional MoodyWeather coupling: if a MoodyWeather global with regime / profile exists, use it; never required.
- Backs off on quests, cutscenes, dream / special profiles, photo mode; `ml_off` = exact vanilla.

### Phase 4 — MoodyTone shader (L4, optional, separate decision)
**Since 2026-12-26 MoodyLight 0.3 patches this file** (metering pass only), and only one pak can own it: a step here would have to go into that pak.
`HDRPostProcess.cfx` patch, engine pak, same pipeline as MoodyClouds (patch JSON with SHA-256 pin, ShaderCacheGen, dev `.cfi` tuning, tuner). Ideas, each a single `#define` that can be 0:
- **Purkinje / night vision**: when eye adaptation says "dark" (adapted luminance, like MoodyRain's `dayW`), shift dark tones to blue and reduce colour — automatic in caves, at night, in unlit interiors; no Lua, no time-of-day guessing.
- **Hue-preserving highlights**: the per-channel Hable curve turns bright fire, sunsets and skin highlights yellow-white; apply the curve to luminance / max-channel and keep hue.
- **Dither before the LUT** (and in HDR), so Phase 2 curves can go further without banding.
- Tetrahedral LUT interpolation (cleaner tints from a 16³ chart).
Decide after Phase 2: only if the charts hit a wall the player can see.

## 4. Out of scope
- Quality settings (sharpening, AA, DLSS), menu gamma / brightness, photo mode.
- Third-party LUTs or values (ERVWHDO and others): never used, not even as a start point.
- ReShade-style effects (SSAO, DoF, bloom rework): not grading.

## 5. Direction since 2026-12-19: subtle, realistic, made for HDR OLED
- Goal (user): an unobtrusive, realistic picture, tuned for OLED and HDR displays.
- Split of work (FINDINGS §10): **chart = colour**, **HDR tone-curve cvars = brightness and shadow depth**. The chart ideas of §2
  that rely on darkening only work on SDR.
- First target: night and dusk colour (FINDINGS §11). By day only small steps.
- Dev build (`tools/build_mod.py --dev`): **`photo` is the look** (user decision 2026-12-19, FINDINGS §13-§16), in the three
  weather charts; the script sets a chart only to switch off and on (FINDINGS §25). `vanilla`, `fix`, `photo_v2`, `photo_v1` only for comparing.
  Keys `tools/looks.ahk`: F6 next, F7 photo <-> last other look, Page Up / Down shadows lighter / deeper, End lights kept or not. Console: `mld`, `ml`, `ml_off`.
- Reference photos stay local (`tools/refs.py`, `notes/refs/`): the user marks what they like, `stats` turns that into targets.
  Photos are exposed and processed by a camera: they give colour relations, not nits.
- Open, in this order: the light-preserving shadow curve in game (FINDINGS §22), also with the night vision potion and by day, looks per weather (user wish, FINDINGS §20), test on an IPS
  display in HDR and SDR (user: "the next days"), fog days without a chart.
- **1.0.0 (2026-12-20): HDR only, made for OLED, no SDR version** (user decision; FINDINGS §24). Warnings in README, `README.txt`, Nexus text and, without HDR, on
  the screen. Tested in the game: HDR off / on, loads, waiting, dream profile (FINDINGS §25, two bugs fixed). After the upload: Nexus link in README and `AGENT_INSTALL.md` of the suite.
- Later, only with real tests: an SDR variant without the HDR fix, a milder depth for other displays.
- Shader patch (Phase 4) only if the chart is too coarse below 0.2 nits: there the decode could be fixed exactly.
