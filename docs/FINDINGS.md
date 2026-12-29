# MoodyLUT — Measured Findings

KCD2 Steam version (game 1.5.x). Facts only, with the date and how they were found. ✅ = confirmed, ❓ = seen in binaries / code but not yet tested in game.

## 1. Where grading happens in the frame ✅ (2026-12-02, offline, vanilla `HDRPostProcess.cfx` in the mod tools)
`HDRFinalScenePS` → `HDRComposition`, in this order:
1. `exposure × vignette × lerp(scene, bloom)` (exposure from eye adaptation, `HDREyeAdaptation`).
2. **Saturation** `HDRColorBalance.a` and **colour balance** `HDRColorBalance.rgb`: linear HDR, from the TOD profile (`Saturation`, `Color balance`).
3. **Hable film curve** `ToneMap_FilmMapping` (`HDRFilmCurve`: shoulder / midtones / toe / white point, from the TOD profile).
4. `LinearToSRGB`.
5. **Colour chart (LUT)** `TexColorChart2D` (`imageLib.cfi`): 16³, applied in **sRGB after tone mapping**, sampled from `colorChartTex` (t8, min16float) with bilinear filtering inside a slice and a manual lerp between two slices. Only when `%_RT_SAMPLE1` is set (chart active).
6. Film grain (`GrainParams`, moved here from PostAA by Warhorse).
7. Photo mode white balance (`HDRWhiteBalance`, LMS multipliers; only with `%_RT_HW_PCF_COMPARE`, repurposed for photo mode).
8. **HDR output only** (`%_RT_SAMPLE0`): `Gamma22ToLinear` → inverse Hable → luminance restore → `ToneMap_HDR` (Rec.2020). So the LUT also acts on HDR displays, but in SDR space: what the LUT clips at 255 the inverse curve reconstructs from a clipped value.
9. **SDR output only**: random dithering (`%_RT_SAMPLE6`), then `HDRUserModification` (menu gamma / brightness / contrast: `pow`, `mul`, `add`).

Consequences:
- The LUT sees a tone-mapped, gamma-encoded image. Highlights are already compressed by the Hable curve; a LUT cannot recover highlight detail or hue that the per-channel Hable curve already shifted.
- The open question from the handoff ("before or after the profile's grading?") is answered: **after** saturation, colour balance and film curve.
- Dither runs after the LUT and only in SDR; the LUT lookup itself is min16float on an 8-bit 16³ chart → strong curves can band (to be checked in game, S5).

## 2. Chart format ✅ (2026-12-01 handoff, re-checked 2026-12-02 with `tools/lutlib.py`)
- Vanilla charts in `Data\IPL_Textures-part0.pak`: `Textures/colorcharts/lut_01_cch.dds`, `lut_02_cch.dds`, `lut_03_cch.dds`, `dream_lut_cch.dds`. No other chart in the game paks.
- 16 512 bytes: 128-byte DDS header + 256 × 16 px BGRA8, no mips. Pixel (x, y), x = r + 16·b, y = g holds the output for input (r, g, b)·17.
- The header carries CryEngine metadata: flags `0x1007` (no pitch), `reserved1[1]` = `0x200000`, `reserved1[2]` = average brightness as float (mean of the RGB bytes / 255, e.g. 0.4512 for lut_02), `reserved1[7..10]` = 1.0, pixel format flag `0x40` (RGB, alpha mask still set), `reserved2` = `CRYF`. `lutlib.encode_dds` reproduces all four vanilla charts **byte for byte** (header and pixels).
- `TexColorChart2D` hard-codes `chartDim = 16`: bigger charts would need a shader patch (and the engine's chart validation may reject them ❓).

## 3. What the vanilla charts do ✅ (2026-12-02, `tools/inspect_luts.py`)
All three weather charts are a mild **darkening of the mids** (~−20 levels at mid grey, black and white fixed) with a small tint and practically unchanged saturation:

| chart | grey 34 / 102 / 170 / 238 → | tint (mids) | chroma ratio | used by |
|---|---|---|---|---|
| lut_01 | 27 / 83 / 154 / 234 | cool (R −1.8, B +1.9) | 1.02 | overcast B/C, foggy storms ("dark") |
| lut_02 | 30 / 83 / 153 / 235, **black lifted to 3** | slightly green (G +2) | 1.00 | sunny, semicloudy, cloudy, showers, summer overcast, foggy_drizzly ("neutral") |
| lut_03 | 26 / 82 / 154 / 234 | warm (B −2.3) | 1.01 | `_B` variants of sunny / semicloudy / cloudy ("bright") |
| dream_lut | 18 / 88 / 161 / 236 | none | **0.04** (greyscale) | `dream` profile |

- Mean |delta| from identity: 11–13 (weather charts), 48 (dream). The differences between the three weather charts are 1–2 levels of tint: in practice vanilla grading comes from the **TOD profile values** (§4), not from the charts.
- Profile `q_M48_foggy_no_rain` (MoodyWeather fog days) has no chart.

## 4. Grading values in the TOD profiles ✅ (2026-12-02, `mission_mission0.xml` extract in MoodyWeather, 32 profiles)
Per profile (mostly flat over the day): film curve shoulder 0.5–1.5 (mostly 0.7), midtones 1–2 (often 1.4–1.5), toe 0.5–2 (mostly 1), white point 6–10 (mostly 8); saturation 0.9–1 (17 × 1.0); colour balance neutral in 13 profiles, else cool `(0.78, 0.85, 1)` or warm `(1, 0.95, 0.91)`; EV min 5.7–8.5, EV max 10–12.5, EV auto compensation 0–3; bloom 0.3–4; HDR dynamic power factor 0–1. Scene key / min / max exposure are 0 everywhere (legacy, unused). These go into the shader as `HDRFilmCurve`, `HDRColorBalance`, `HDREyeAdaptation`, `HDRBloomColor`.
- They can only be changed by replacing the whole level `mission_mission0.xml` (MoodyWeather rule: last resort) — not planned.

## 5. Runtime levers found in `WHGame.dll` ❓ (2026-12-02, string scan only, nothing tested)
- Cvars: `r_ColorGrading [0/1]`, `r_ColorGradingCharts`, `r_ColorGradingChartImage [path | 0]` (a command: §14) ("To reset to a neutral color chart, call r_ColorGradingChartImage 0"), `r_ColorGradingFilters`, `r_ColorGradingLevels`, `r_ColorGradingSelectiveColor`, `r_HDRVignetting`, `r_HDRGrainAmount`, `r_GrainEnableExposureThreshold`, `r_Sharpening`, `r_HDRPipeline [-1/0/1/2]`.
- Post effect parameters (Lua `System.SetPostProcessFxParam` / `GetPostProcessFxParam` exist in `CScriptBind_System`): `ColorGrading_Saturation`, `_Contrast`, `_Brightness`, `_minInput` / `_gammaInput` / `_maxInput` / `_minOutput` / `_maxOutput` (levels), `_PhotoFilterColor` / `_PhotoFilterColorDensity`, `_SelectiveColor{Cyans,Magentas,Yellows,Blacks}`, `_GrainAmount`, `_SharpenAmount`, each with an `_Offset` twin; `Global_User_Brightness`, `_Contrast`, `_Saturation`, `_ColorC/M/Y/K`, `_ColorHue`.
- Engine classes / passes: `CColorGradingCtrl`, `CColorGradingStage`, `ColorGradingMergedLayer`, `ColorGradingFinalMerged`, `MergeColorCharts`, `CombineColorGradingWithColorChart`, flow node `Image:ColorGradient`. → The engine **merges** several charts (weather blends) and very likely **bakes the `ColorGrading_*` parameters into the merged chart**. If that holds, Lua can grade live without a restart. Spikes S1/S2 in the plan.

## 6. Installed mods and conflicts ✅ (2026-12-02, this machine)
- No installed mod pak (Mods folder or `Engine\`) contains a colour chart, `HDRPostProcess.cfx`, `imageLib.cfi` or `PostAA.cfx`. `pak.cfg` loads `engine\MoodyRain.pak` (`PostEffectsGame.cfx`) and `engine\MoodyClouds.pak` (`Clouds.cfx`): no overlap with the grading path.
- Vanilla precompiled binaries for `hdrpostprocess@*` are in `Engine\ShaderCache.pak` / `ShadersBin.pak` (like `clouds@` for MoodyClouds): a shader patch would follow the MoodyClouds pipeline.

## 7. Who uses `dream_lut` (spike S7) ✅ (2026-12-06, offline: all `.xml` / `.lua` in `Data\Scripts.pak` and the level paks, string scan of `WHGame.dll`)
- `dream_lut_cch` is referenced only by the TOD profile **`q_dream`** (same entry in the profile tables of all three levels, `mission_mission0.xml`). No other profile, script, quest or cutscene names the chart.
- No shipped quest or cutscene selects `q_dream` by name: the only script hit is the debug quest `Quests/Debug/Haste/weather.xml`. `WHGame.dll` holds the string `q_dream` once → the game code itself switches to it (dream sequences); which states (sleep, unconscious, drunk) is still open and needs an in-game check.
- `q_M01_M02_dreamy_moonlight` (no chart, `ColorGradingLut="0"`) is selected by two prologue cutscenes (`cin_m0140t_prepadeni__lake_massacre`, `cin_m0210t_zachrana__fall_dream`).
- The only scripts that touch colour-chart cvars are the dev combat scenarios (`Scripts/CommandExecutor/combat_scenario_1..6.xml`: `r_ColorGradingCharts = 0`).
  → MoodyLUT leaves `q_dream` alone (suite rule: dream visuals win) and must back off while it is the active profile.

## 8. Grading cvars in vanilla (spike S3, offline half) ✅ / ❓ (2026-12-06, MoodyBot `extract/introspect_cvars.tsv`, live dump of 2026-12-03 on this machine)
- Vanilla values (no `user.cfg` entry for any of them): `r_ColorGrading 1`, `r_ColorGradingCharts 1`,
  `r_ColorGradingChartsCache 4`, `r_ColorGradingFilters 1`, `r_ColorGradingLevels 1`,
  `r_ColorGradingSelectiveColor 1` (all on). `r_ColorGrading` and `r_ColorGradingChartsCache` also exist in a second
  spelling (`r_colorgrading`, `r_ColorgradingChartsCache`), same values. The dump's help texts are shifted by one
  row, so it does not say what each one gates.
- In the shader only the chart is switchable: `TexColorChart2D` runs under `%_RT_SAMPLE1` (§1, step 5);
  saturation, colour balance and the film curve (steps 2-3) have no flag and always run. So `r_ColorGrading 0` /
  `r_ColorGradingCharts 0` can at most drop the chart (and with it the engine's merged filters / levels / selective
  colour, which `CombineColorGradingWithColorChart` bakes into the same chart); the TOD saturation and film curve
  stay. Still open (in game): screenshots with each cvar 0 to see which ones change the picture.

## 9. (removed 2026-12-20: notes on a third-party package, nothing from it is used)

## 10. HDR output: what a chart can and cannot do ✅ model / ❓ in game (2026-12-19, vanilla `HDRPostProcess.cfx` + `CommonColorTransforms.cfi`, numbers from `tools/hdr_chain.py`)
- Display of the dev machine (DXGI): HDR10, peak 520 nits, full frame 520, min 0.005. F10 snapshots: max 580-606 nits.
- **A chart cannot darken on HDR.** After the chart the shader takes the colour back through the film curve and multiplies it
  by `max(1, original luminance / luminance after the chart)` (full weight in the dark, 0.7 from scene value 1). A gamma 1.25
  chart takes 21 codes off mid grey in SDR but changes HDR by 0 to 10 %; the mid darkening of `lut_02` likewise (0 to 11 %).
  Brightening does work (gamma 0.8: up to 2x).
- **Colour and saturation of a chart arrive in full** (sat x0.8: same effect in SDR and HDR). So: chart = colour,
  `r_HDRTonemapping*WH` = brightness.
- **Dark colours come out up to twice as saturated.** The chart output is encoded as sRGB, the HDR branch decodes it with gamma
  2.2; below code ~40 the two differ, and the luminance restore brings the brightness back but not the colour. Oklab C / L
  of orange wood: scene 0.091, HDR 0.193 below 0.1 nits, 0.169 at 0.17, 0.131 at 0.57, 0.105 at 7 (identity chart).
  `lut_02`'s black lift (3) hides part of it below 0.1 nits.
- Fix inside a chart: encode its output with gamma 2.2 instead of sRGB, plus a black value of 3-4 (costs no brightness on HDR
  above ~0.1 nits). Wood at 0.57 nits: 0.124 -> 0.092. Only for HDR output: on SDR it would lift the shadows.
- HDR cvars in the model: `ShadowWH` 1.1 -> 1.2 / 1.3 lowers 0.26 nits to 0.18 / 0.12 and 3.3 to 2.9 / 2.6, nothing above
  ~19 nits; 1.0 raises 0.26 to 0.38. `ContrastWH` 0.9 / 1.1 moves mids and highlights by about -8 / +8 %.
- Assumed: film curve 0.7 / 1.4 / 1 / 8 for every weather, peak parameter = DXGI peak / 80.

## 11. Saturation of the game's HDR picture ✅ (2026-12-19, OBS PQ frames, median Oklab C / L, `tools/colour.py`)
- Day (21 clips of nights 10 / 11, rain, overcast, sun; one is a rainy night): median 0.021-0.040, sunny meadow 0.067,
  p90 0.03-0.14. Already restrained.
- Night and dusk (6 F10 snapshots): median 0.06-0.19, p90 0.15-0.30, at median 0.2-1.9 nits. Real night vision loses colour;
  the game gains it. Part of that is the HDR path above (modelled on the torch wall: 0.194 -> 0.161 with the fix alone),
  the rest is the light colours (orange torches, blue moon).
- Offline preview of the first looks on those frames (`tools/preview.py`), median at the torch wall: vanilla 0.194, fix 0.161,
  natural 0.115, muted 0.086, night 0.063; sunny meadow 0.068 / 0.059 / 0.052 / 0.044 / 0.051. Contrast ratios unchanged.

## 12. Reference photos against the game ✅ (2026-12-19, `tools/refs.py stats`, median Oklab C / L; small unsorted sets)
- 80 Wikimedia Commons photos (10 themes): 0.050-0.134 per theme, i.e. mostly **more** colour than the game by day
  (0.021-0.040, §11). Many are edited. Unsorted web photos must not set the target.
- 11 own phone photos of real weather: 0.019, foliage 0.065 at hue 101 (game foliage 0.054-0.097 at hue 115-151). Weak
  evidence: mostly December sky, little and wintry green. Whether summer greens should be yellower needs summer photos.

## 13. What the user's photo picks have in common ✅ (2026-12-19, 91 photos: 28 liked, 32 rejected, 31 neutral)
- Picked by gut feeling; reasons for a rejection also were motif, weather and an edited look, so the numbers mix both.
- Without series and off-topic motifs (23 liked / 17 rejected), median Oklab C / L, permutation test: foliage green 0.092 against
  0.148 (p 0.001), strong colours (p90) 0.130 against 0.200 (p 0.001), overall 0.055 against 0.093 (p 0.03), blue 0.049
  against 0.094 (p 0.08, a tendency only). All picks: green 0.082 against 0.125.
- Contrast and brightness do not separate the groups (AUC 0.41-0.56).
- Small strong colours are welcome: campfire (0.245, the most colourful pick), dyed wool, painted walls.
- Look `photo` (replaces `natural`): greens x0.82, sky blue x0.85, dark colours x0.55 except fire hues, no vanilla tint. Modelled
  foliage in the sunny meadow 0.098 -> 0.087, sky 0.103 -> 0.088; torch wall median 0.195 -> 0.090, p90 0.302 -> 0.204.
- Two traps on the way: "dark" must come from the largest channel (by luminance a glowing red counts as dark and lost colour, with
  falling steps in the chart); the model turns colours above ~300 nits grey (film white point), `preview.py` carries that
  difference over from the vanilla frame.

## 14. Live chart switch (spike S1) ✅ (2026-12-19, in game, HDR output, user session, night 2 h, median 0.13 nits)
- **Works without -devmode.** `r_ColorGradingChartImage` is a **console command**, not a cvar: `System.ExecuteCommand(
  "r_ColorGradingChartImage Textures/colorcharts/ml_photo_cch.dds")`; `SetCVar` does nothing, `GetCVar` returns no value at all
  (`tostring()` of it raises an error). Argument `0` = no chart at all (corrected in §17). It switches within a frame, no fade.
  The chart comes from the mod pak. The user saw the difference.
- Loose files do not load (`Data/Textures/colorcharts/*.dds`): the picture stayed vanilla. New charts need a restart.
- One OBS PQ recording, switched while it ran, same view: saturation (median Oklab C / L) vanilla 0.207 -> first `photo` 0.037 ->
  vanilla 0.205; p90 0.381 / 0.088. Luminance 0.130 nits throughout, real / vanilla 0.98-1.02 below 0.6 nits, 0.94 above 2 nits.
  **§10 confirmed in game: a chart changes colour on HDR, not brightness.**
- Vanilla at night is very colourful when brightened: blue 0.345, foliage 0.217 (liked night photos: 0.03-0.07).
- The model predicts too little at night: 0.073-0.090 where the game shows 0.037 (below 0.06 nits 0.095 against 0.025). The weather
  used `lut_03` (no black lift); there the inversion in `preview.py` does not converge and leaves noisy pixels. Judge nights only
  with real recordings; the black value of a look weighs more there than its `dark_sat`.
- So `photo` is milder at night since this run (`dark_sat` 0.85, `black` 2; not yet seen in game), the first version stays as
  `photo_calm`; `night` is gone.
- Still open: weather blends, loading a save with a look on, the dream profile.

## 15. Tuning run lut1: candidates measured in game ✅ (2026-12-19, 18:36-18:47, MoodyBot, pool copy of a save, OBS PQ, HDR)
Method: one recording per view, charts switched every ~1.1 s, vanilla at both ends (agrees within 0.01). Median Oklab C / L.

| chart | torch all / fire / green | night forest all / green / blue | noon green / blue | dusk green |
|---|---|---|---|---|
| vanilla | 0.184 / 0.227 / 0.179 | 0.189 / 0.205 / 0.192 | 0.135 / 0.101 | 0.142 |
| fix | 0.099 / 0.171 / 0.099 | 0.098 / 0.099 / 0.113 | 0.141 / 0.105 | 0.133 |
| green 0.82, dark 0.85, black 2 | 0.071 / 0.166 / 0.059 | 0.061 / 0.058 / 0.084 | 0.122 / 0.076 | 0.105 |
| same, dark 0.55, black 3 (first version) | 0.046 / 0.152 / 0.036 | 0.031 / 0.030 / 0.051 | - | - |
| green 0.68 (pass 2) | 0.078 / 0.164 / 0.048 | - | 0.107 / 0.075 | - |
| **green 0.60 (pass 2) = `photo`** | 0.074 / 0.165 / 0.040 | - | 0.101 / 0.075 | - |
| green 0.50 (pass 2) | 0.078 / 0.164 / 0.039 | - | 0.094 / 0.076 | - |

- The HDR shadow repair alone (`fix`) halves the saturation of the night; that is the largest single step.
- Target from the liked photos: green 0.082-0.092, nights 0.03-0.07. `photo` reaches the nights and gets close at noon.
- Brightness: nights unchanged (0.97-1.00); noon and dusk 5-6 % darker in the median with every look, `fix` included.
- A black value of 0-1 keeps more colour in the deepest shadows, 3 takes more out (forest 0.081 / 0.066 / 0.061 / 0.050 for 0 / 1 / 2 / 3).
- Not usable: the forest and dusk views of pass 2 (the view moved; at dusk the player had fallen). Open: dusk with green 0.60,
  weather blends (a look stayed on for 4 s after an instant `BlendTimeOfDay`, but the picture did not show that the weather had
  changed at all), loading a save with a look on, interiors, skin, the dream profile.
- Run: two launches, `saveguard` 225 unchanged, dev mods out. Candidate sets: `build_mod.py --looks FILE`.

## 16. User verdict and a lost look ✅ / ❓ (2026-12-19, 19:02-19:21, user session with 14 F10 snapshots)
- **`photo` chosen** over `photo_green`; faces look good to the user. Dawn, forest and dialogue shots show nothing off.
- **A chart set live can get lost** ✅: at 19:16:27 the log says `photo`, the picture is vanilla (sky 0.099, grass 0.156; the same view
  with vanilla 0.094 / 0.141, with `photo_green` 0.072 / 0.129). Between it and the shot before (19:14:43, look present) lie about
  2100 m and 3 game hours, so a fast travel ❓. No log line.
- After loading a save the script set the look again (4 loads in the log).
- Same spot, dawn, 0.1 nits: vanilla 0.090 (p90 0.195), `photo` 0.040 (0.079).
- Consequence: the base look now replaces `lut_01` / `02` / `03` in the mod pak (each on top of its own vanilla chart), the live
  chart is only for comparing. `lut_02` is the tested `photo` chart byte for byte, `lut_01` / `03` differ by 2.0 / 1.2 levels on
  average. ❓ Not yet seen in game. Profiles without a chart (`q_M48_foggy_no_rain`) stay vanilla; `dream_lut` is untouched.
- The comparison chart `ml_vanilla` is `lut_02`: in weathers with `lut_03` the real vanilla is more colourful in deep shadows (no black lift).
- MoodyLab `snap.py` now stores the look at the moment of the picture; the json of these 14 shots still hold wrong names in 8 cases.

## 17. The game has a state without any colour chart ✅ / ❓ (2026-12-19, 17 F10 snapshots 19:43-19:53, `hdr_chain.py` in reverse)
- **After `r_ColorGradingChartImage 0` there is no chart at all**, not the weather's chart (the help text says "neutral"). Snapshot
  19:47:13 (built-in `photo`, after command 0) to 19:47:22 (`fix`, same view): calculated back without a chart the pixel error is 11 %,
  with the built-in `photo` 42 %; saturation 0.174 against 0.083 with `fix`. §14's "back to the weather's charts" is wrong.
- After a fast travel (19:43:31, 2125 m, 3 h) and after waiting (19:46:06) the weather charts are active and the built-in `photo`
  shows: error 9 % with it, 16-18 % with any other chart; noon foliage 0.093 against 0.109 with `photo_green`.
- ❌ Wrong, see §25 (a load brings the weather charts back): After loading a save most likely no chart either ❓ (bakery 19:49:58, no command in that session: saturation 0.280; forest 19:43:04:
  foliage 0.150, 2 minutes before 0.093 after the fast travel). No same-view pair yet.
- So "vanilla" in §14 and §15 was the game without a chart. It explains why every look was 5-6 % darker at noon there: that is
  the mid darkening of `lut_02`, which all looks keep (§10: up to 11 %).
- Fix: the script sets `ml_photo` after every load and for look 0, and never sends 0; after a fast travel the replaced weather
  charts take over. Confirmed in game except the fast travel with this build (§18).
- Interiors in these shots are very orange without a chart (0.15-0.28); not yet judged with `photo`.

## 18. Check run lut2: the look holds, fire light was pink ✅ (2026-12-19, 19:56-20:08, MoodyBot, three launches, saves unchanged)
Method as §15; "as is" = the picture before any command, compared with known charts in the same view.
- **After loading a save `photo` is on** (difference to `photo` 3.8 %, to the `lut_02` copy 7.5 %, to no chart 8.9 %), also after switching
  back from another look, after a teleport plus time jump, and after an instant weather change. No re-setting on a timer is needed.
- Real fast travel with this build: §19. Not checked: slow weather blends.
- Command 0 (no chart) stays without a chart after `BlendTimeOfDay` and after `SetWorldTime`: only a real fast travel / waiting
  brings the weather charts back.
- **Fire light turned pink** with the first `photo`: bakery, 0.02-0.4 nits, hue 28-32 against 38-40 without a chart. Cause: the green
  reduction reached into the yellows (Gaussian around hue 128, width 28). Now centre 120 with a narrow yellow side (18), `green` 0.55,
  and `fire_hue` 16 turns dark fire hues towards yellow. After it: bakery 46 / 44, inn 47 / 48, torch wall 45 / 44 (no chart 41 / 38,
  40 / 33, 38 / 40; `lut_02` 44 / 40, 46 / 39, 41 / 44): golden, slightly yellower than the game.
- Interiors, saturation: bakery 0.293 without a chart, 0.181 `lut_02`, 0.170 `photo`; inn 0.280 / 0.237 / 0.201; torch yard 0.174 / 0.108 / 0.076.
- The start place of the pool save (save276) flickers (seen by the user, a rare game bug): do not use it for pictures.

## 19. `photo` holds over real fast travels ✅ (2026-12-19, two F10 snapshots of the user, 20:16:57 and 20:17:53)
- No same-view pair, so read from the pixels: 0-1.1 % of the coloured pixels lie above the saturation the `photo` chart can give at
  their brightness and hue (two daylight shots without it: 26-28 %); foliage 0.089 and 0.073 (without: 0.136-0.151).
- The mod logs nothing during a fast travel. The user saw a short loading bar on both; a picture render and downloads ran on the same
  machine at that time, cause open ❓.

## 20. Survey with the user ✅ / ❓ (2026-12-19, 80 of 81 answers: sliders on game frames, photo pairs, photo ratings; raw data in `notes/survey/`)
- **Photos (normal SDR pictures, reliable):** calmer wins. 26 photos rated 1-5: median Oklab C / L for grades 4-5 against 2-3: foliage 0.088 /
  0.138, strong colours (p90) 0.108 / 0.168, overall 0.053 / 0.067, blue 0.050 / 0.052; rank correlation with the grade p90 -0.64, foliage -0.59.
  Pairs of different photos: the paler one won 17 of 21. Same photo, one property changed: less green (2 of 2), less fire
  colour, less evening glow, wood towards yellow instead of red, fog neutral instead of bluish preferred, mostly "rather".
- **Sliders (HDR AVIF in the app's browser pane) not usable as they are** ❓: a screenshot of the pane shows 0.11-0.12 where the file has
  0.19-0.22 (x0.57), hue +20 degrees towards green and raised shadows. The user's notes fit that. The raw choices ask for 1.2-1.9 times
  more colour; times 0.57 they ask for 0.7-1.1, in line with the photos. Not proven that the screen showed the same as the screenshot.
  Round 2 repeats 12 sliders with true-colour SDR pictures.
- Words: "everything oversaturated"; night as dark as possible but outlines always visible (now "pitch black"); strong contrast of
  fire to dark; rather beautiful than strictly real; the look should change with the weather (rain and fog cooler and paler, sun warmer).
- **`photo` now `green` 0.45, `sat` 0.93** (before 0.55 / 0.97). Modelled: noon foliage 0.104 -> 0.090, p90 0.111 -> 0.101, dusk foliage 0.087 ->
  0.076, inn 0.230 -> 0.222. Not yet seen in game ❓. The former one stays as `photo_v1` to compare; `photo_green` is gone.

## 21. Survey round 2 and shadow depth ✅ (2026-12-19, 12 sliders with true-colour SDR pictures; F8 tried live by the user at night)
- The choices are 0.4-1.0 of round 1's (median about 0.6): the pane did show the HDR pictures too pale (§20), round 1's sliders stay unused.
- Chosen factors on the look each frame had: grass noon 0.8, grass grey day 0.6, sky 1.0 (half a step more) and 8 degrees towards turquoise, evening
  glow 1.0, inn light 0.8 (a little more) and 6 degrees towards red, bakery 1.0, skin 0.6 and 12 degrees towards yellow, moon blue 1.0, dark
  forest 1.0. Both dark scenes were called overexposed and hardly usable for a verdict.
- **`photo` now:** green 0.38 (0.30 for dim greens), sky 0.98 and -8 degrees (moonlight 0.87), warm hues 0.88 and -3 degrees. Modelled
  against the version before: foliage noon 0.090 -> 0.080, grey day 0.056 -> 0.045, sky 0.094 -> 0.102, inn 0.222 -> 0.198. Skin asked for more
  than that; skin and fire light share the hue range, so it is a compromise. Not yet seen in game ❓. `photo_v2` = the version before.
- **Shadow depth:** the user picks the deepest step live (`ShadowWH` 1.3) and wants to try deeper. 1.3 is now the mod's own value, F8 goes
  on to 1.4, 1.5, 1.6, 1.1 (vanilla), 1.2. That overrules the slider and the note "pitch black, outlines always visible" of §20 until tested.
- Displays (DXGI minimum): the user's OLED 0.005 nits, their IPS 0.5 nits. Night scenes have medians of 0.1-0.2 nits: an IPS cannot
  show them. `ShadowWH` acts in the HDR branch only (§1, §10).

## 22. Shadow depth in game, and a curve that keeps the lights ✅ / ❓ (2026-12-19, 14 F10 snapshots 21:50-21:55, user verdict)
- User: 1.6 is the favourite, vanilla afterwards looks "like a grey veil"; from 1.3 hay bales in a dark barn are gone, and that is
  wanted: blind without light or potion, with the night vision potion just the outlines (from 1.5 on). The step 1.5 to 1.6 felt very
  large; lights seemed to go down too.
- **The lights do go down.** Same view (barn, 1.1 to 1.6), brightness left: 0.2-0.3 nits 0.14, 0.6-1.2 nits 0.28, 1.2-2.5 nits 0.38, 2.5-5
  nits 0.52, 5-12 nits 0.64. Area with 1-17 nits: 24.6 % -> 2.6 % of the picture. The model (§10) says the same except above 5 nits (0.95
  against 0.64, few pixels, flickering flames).
- Deeper shadows also raise dark saturation (the curve runs per channel): 1.1 -> 1.6 about 1.25-1.55x, 0.031-0.037 -> 0.042-0.058 in the dark; still
  in the range of the liked night photos, so not corrected.
- **"Lights kept":** `LinearStartWH` 0.08 instead of 0.22 (the toe ends at 6.4 instead of 17.6 nits), `ContrastWH` 1.1, and the exponent
  that gives the same deep shadows: 1.5 / 1.55 / 1.6 / 1.65 / 1.7 -> 1.61 / 1.67 / 1.73 / 1.78 / 1.84. Modelled share of vanilla, 1.6 plain against
  lights kept: 0.07 nits 0.08 / 0.08, 0.26 nits 0.15 / 0.18, 1.2 nits 0.31 / 0.50, 2.6 nits 0.47 / 0.85, 5 nits 0.69 / 1.07, 47 nits 1.00 / 1.09.
  Monotone. By day it also lifts mids and highlights by about 8-10 %.
- 1.60 with lights kept is now the mod's own value. Page Up / Down step lighter / deeper through 1.10 (vanilla), 1.50, 1.55, 1.60, 1.65, 1.70; End toggles lights kept. Not yet seen in
  game ❓, also whether the potion still shows "just the outlines" with it.
- After about half an hour of play with lights kept (dusk to morning) the user settled on **1.55 with lights kept** as the mod's own value
  (2026-12-19 23:03; "wow" on two morning snapshots taken with it).
- **User verdict in a cave by torch light (2026-12-20)**: at 1.55 with lights kept the far hall still shows outlines and even
  colours, "passt hier auf jeden Fall", the rock looks really good. The signal there: median 0.06 nits, 47 % of the picture
  below 0.05 nits (MoodyBot FINDINGS §45, test place `cave`, view `cave_far`). So a share of almost half the picture under
  0.05 nits is fine on this OLED as long as the rest carries the shapes; not tested on the IPS.

## 23. Morning mist was turquoise: look field `mist` ✅ (2026-12-20, 6 F10 snapshots 02:13-02:14, HDR frames from the user's recording)
- User, riding through mist after a quest cutscene (day 93, 06:00, world time paused): "der ist sehr zu blau". The cutscene just before
  has grey-blue haze (hue ~252), the mist in play is turquoise (hue 227-229, saturation C/L 0.054-0.060, median 15-43 nits).
- **It comes from the game**: calculated back, the vanilla chart gives 0.060-0.072 at hue 221-228; `photo` only took 10-15 % off. The
  profiles' volumetric fog albedo (atmosphere) is blue at 06:00, e.g. `cloudy_no_rain` 0.016 / 0.027 / 0.055. Which profile the quest
  set is unknown ❓ (the director had handed off; the stored sun colour does not identify a profile, checked on shots with a known one).
- **A 16^3 chart cannot pick out the mist by hue**: next to grey it has only two blue nodes (hue ~200 and ~264), mist at ~232 is a mix
  of both. A narrow hue band at 232 did little to the mist (0.060 -> 0.048) and hit the sky as much. Brightness separates them: day sky
  sits at chart input 1.0, mist at 0.32-0.91, moonlight at 0.31-0.54.
- New field `mist` in `tools/make_lut.py`: factor on hue 225 ± 45, fading in at input 0.34-0.52 and out at 0.92-1.0. Modelled C/L:

| | vanilla | before | `mist` 0.5 | **0.3** | 0.15 |
|---|---|---|---|---|---|
| mist (4 views) | 0.060-0.072 | 0.054-0.060 | 0.035-0.045 | **0.028-0.039** | 0.022-0.033 |
| grey-blue haze in the cutscene | 0.071 | 0.065 | 0.047 | **0.041** | 0.036 |
| blue day sky (2 views) | 0.057-0.085 | 0.048-0.070 | 0.045-0.069 | **0.044-0.069** | 0.043-0.069 |
| blue by night, ~6 nits (3 views) | 0.097-0.139 | 0.078-0.117 | 0.070-0.105 | **0.065-0.100** | 0.063-0.098 |

- `photo` now has `mist` 0.3; the look before is `photo_v3` (F6 list). Installed 2026-12-20 02:22.
- **Confirmed in game** ✅: the user rode through the same scene again (F10 02:32:30 and 02:32:37, after loading a save): mist C/L median 0.030 and
  0.029 at 14-15 nits, where the model said 0.028-0.039; pictures grey with a hint of green-blue, sky and faces unchanged. No verdict of the user yet.
- Side effects to watch: dusk haze and blue shade at 15 nits lose about a quarter of their blue (0.079 -> 0.058), nights 13-20 %.

## 24. Release 1.0.0: HDR only, and what happens without HDR ✅ script test / ❓ in game (2026-12-20)
- User decision: no SDR version until it has really been tested. The chart holds the HDR shadow repair (§10), which would lift the
  shadows on SDR, so the look must not show there.
- HDR is read from `r_HDROutput` (1 on the dev machine; stored in the profile's `attributes.xml`). ❓ That it reads 0 with the menu's HDR switch off has not been
  seen. `System.IsHDRSupported()` returns 1 here; what it says with HDR off in Windows is unknown, so it is only logged (`ml`).
- ❌ Replaced by §25 (two bugs in the game test): The pak's weather charts come back after a fast travel whether HDR is on or not (§17). While the look is off (no HDR, `ml_off`) the
  script therefore puts `ml_vanilla` (copy of `lut_02`) over them after every clock jump over 0.25 h, and once more 5 s later. Up to about 5 s of the look can show.
- Poll 5 s (one cvar, the clock). Before, the dev build read a file once a second; that is now only in the dev part (`src/dev/`).
- `tools/test_mod.py` runs the script against a fake game: 66 checks (loads, jumps, HDR off / on, commands, 80 columns). The charts in the release pak are byte-identical to
  those the user played with from 02:31 to 03:14.
- HDR off and on in the real game, warning text and dream profile: done, §25.

## 25. Game test of 1.0.0: HDR off / on, loads, waiting, dream; two bugs fixed ✅ (2026-12-20, 12:55-13:16, MoodyBot, save276, OBS shots)
Measured as mean chroma (max - min channel) and green excess (g - (r + b) / 2) of the 8-bit review image, always against the charts set by hand in the same view.
- **HDR switch of the game menu**: `r_HDROutput` reads 0 with it off and 1 with it on, live, without a restart; it is saved in `attributes.xml`. `System.IsHDRSupported()` stays 1
  with the game's HDR off (says nothing about the setting). The warning text shows and is readable; switching HDR back on brings the look back at the next poll.
- **Every load brings the weather charts back** (the pak's, so with the look), after a fresh start and from the pause menu alike, even when command 0 (no chart) was
  active before. Corrects §17. Fresh start, HDR off: after the load chroma / green 11.1 / 1.4, `ml_photo` 11.4 / 1.4, `ml_vanilla` 19.6 / 7.8, no chart 20.7 / 6.3.
  - **Bug 1**: without HDR (or after `ml_off`) the look therefore stayed in the picture after a load, although the status said off. The script skipped the chart on a load.
- **Waiting (key T, 1 h)** brings the weather charts back too; `Calendar.SetWorldTime` does not (no valid test for this).
  - **Bug 2**: the clock already runs during the black wait screen, the charts change at its end. The script saw the jump too early and the look stayed (> 14 s, until checked).
- **Fix**: while the look is off the script sets `ml_vanilla` on a load and with every poll (5 s); no clock logic any more. After the wait the game's colours were back within
  2 s (at most 5 s). Cost of the repeated command: none measurable (frame time max 16.3 ms with, 16.5 ms without; 50 calls).
- **Dream profile** (`q_dream` set by `BlendTimeOfDay`; nearly black at the test place, read from the brightest 1500 pixels): a chart set by command covers the dream's own
  chart. The old script set `ml_photo` on every load, so a dream before the next fast travel would have lost its look. Now the script sets nothing on a load with
  HDR on, the pak does it: dream (17.0, 1.2, 1.0) = `dream_lut` set by hand (16.9, 1.2, 1.0), with `ml_photo` (10.4, 4.3, 1.6). The normal picture after a load is unchanged (chroma
  11.5 against 11.3 before). Left over: after `ml_off` / `ml_on` or an HDR switch in game the set chart stays until the next load, fast travel or wait.
- `ml`, `ml_on`, `ml_off`, `ml_shadows` with value / lighter / deeper / nonsense work in the game as in `tools/test_mod.py` (67 checks).
- Not tested: a real dream sequence, a real fast travel with HDR off (only waiting), HDR on in the game but off in Windows, other displays.

## 26. Interiors: why some corners go black ✅ offline / ❓ in game (2026-12-20, vanilla shaders, `system.cfg`, cvar dump, 4 frames of 2026-12-19)
Trigger: user after 1.0.0: the darkening overall is great, some indoor corners feel too dark. No snapshot of such a corner yet
(the F10 script was not running), so the frames are older ones shot with the game's own curve and re-toned.
- **The tone curve** (1.55, lights kept) leaves this share of the game's brightness: 0.05 nits 0.09, 0.1 nits 0.13, 0.2 nits 0.18, 0.4 nits 0.27, 0.8 nits 0.41,
  1.6 nits 0.65, 3.2 nits 0.96. The curve is the last step and works per channel, so re-toning is exact apart from grain and UI. Check
  against same-view shots: median 0.057 / 0.058 nits (step 1.73) and 0.285 / 0.292 (step 1.78), model / shot.
- Picture below 0.05 nits, by day: house 11.6 % (game) -> 44.6 %, barn 29 -> 63 %, bakery 25 -> 82 %.

| step | house: below 0.05 nits / median | barn | bakery | village night |
|---|---|---|---|---|
| game 1.10 | 12 % / 0.296 | 29 % / 0.115 | 25 % / 0.091 | 11 % / 0.184 |
| **1.55 (1.0.0)** | 45 % / 0.073 | 63 % / 0.016 | 82 % / 0.013 | 63 % / 0.033 |
| 1.45 (`ShadowWH` 1.52) | 38 % / 0.107 | 58 % / 0.027 | 73 % / 0.022 | 48 % / 0.053 |
| 1.35 (1.38) | 30 % / 0.154 | 51 % / 0.046 | 60 % / 0.037 | 31 % / 0.083 |
| 1.55, never below 35 % of the game (needs a shader) | 33 % / 0.111 | 54 % / 0.040 | 67 % / 0.032 | 37 % / 0.066 |

- **The game itself already cuts ambient light in corners to zero.** `TiledShading.cfi`: ambient x `saturate(1 - a * amount)^2`, `a` = SSDO occlusion,
  `r_ssdoAmountAmbient` **2.3** (`system.cfg`). Left over at a = 0.2 / 0.3 / 0.4 / 0.45: 0.29 / 0.10 / 0.006 / 0. With 1.6: 0.46 / 0.27 / 0.13 / 0.08. Bright
  surfaces are spared a little (`r_ssdoColorBleeding` 0.8). The voxel GI below it already holds its own occlusion, so corners are darkened twice, and
  the toe of the tone curve then deepens that a third time.
- **The game turns its bounce light down while the camera is indoors**: `e_svoTI_IndoorSkyMultiplier` **0.2** and `e_svoTI_IndoorSunMultiplier` **0.3** (injection of sky
  and sun light into the voxels, fades over 2 / 5 s). Help texts in `WHGame.dll`; the effect has not been seen in game ❓.
- ❌ Corrected the same evening by a game run (three rooms, one save): the two indoor multipliers do next to nothing there, and switching the SSDO off altogether lifts the dark parts only 1.3-1.5x.
  The tone curve is the largest single part: step 1.45 lifts them 1.6-2.0x, 1.35 2.6-3.3x.
- None of these cvars is in a quality group (`Config/CVarGroups`), so the graphics menu should not touch them. Whether they can be set from mod Lua while playing ❓
  (eight other `e_svoTI_*` look cvars can: MoodyWeather findings §13).
- The SSDO pass and the place where it is applied sit in one shader, `DeferredShading.cfx` (with `TiledShading.cfi`). No Moody pak patches it.
- `e_svoTI_RT_Active` (mesh tracing of the old CryEngine) is dead: the shader code is commented out, "We don't support mesh tracing".
- Script and sheet: `notes/indoor/curves.py`, `curves.png` (local).

## 27. Nighthawk with the release depth: outlines, the night stays ✅ (2026-12-20, 21:21-21:39, user's F10 pairs, `photo`, shadows 1.55 lights kept)
- Answers the open point of §22: with 1.55 lights kept the potion still gives "just the outlines". Pairs from the same camera, potion off / on
  (MoodyLab snap 2026-12-20):
  - Kutná Hora market at 00:12 / 00:17 (`212148`, `212216`): median 0.03 -> 0.65 nits, p90 0.27 -> 5.4, p99 1.0 -> 19; above 400 nits
    0.002 % -> 0.10 % (torches). Clock tower, facades and market stall come back; sky stays night blue.
  - Ovens outside Kutná Hora at 00:14 / 00:17 (`212825`, `212847`): median 0.02 -> 0.41 nits, above 400 nits 0.006 % -> 0.15 %.
    White plaster in moonlight turns lilac-blue with the potion.
  - A third pair (02:47, `213921` / `213949`, dark lane by a wall): median 0.00 -> 0.07 nits; even with the potion almost black.
- So the potion lifts the median about 20x; light sources keep their peak (market: max 576 / 573 nits).
- Page: the market pair is the seamless split `lut_nighthawk` (left half off, right half on), the oven frame with the potion is `lut_ovens`.

## 28. A first SDR version: `photo_sdr`, lighter depth steps, the depth in the save ✅ model + script test / ❓ on an SDR screen (2026-12-21, night 14, user request)
User: an SDR version if it can be tested fairly with little effort; "the dark part maybe out"; Page Up / Down steps from 1.10
to about 1.4 as a feature (console, AutoHotkey for keys), the value kept in the player's save.
- **Why `photo` cannot go to SDR** (SDR model `hdr_chain.sdr`, grey at scene 0.005 / 0.03 / 0.2): vanilla codes 11.4 / 30.9 / 72.5,
  the HDR chart 17.1 / 35.5 / 73.3: the HDR repair (gamma 2.2 encoding, black lift) lifts the shadows by up to 50 % on SDR.
- **`photo_sdr`** = `photo` with `hdr_fix` 0, `dark_sat` 1 and black 3. Black 0 / 2 / 3 / 4 / 5 give grey at 0.005 of 8.5 /
  10.5 / 11.4 / 12.4 / 13.4 against vanilla 11.4: **black 3 = the game's own shadows exactly** (0.001 to 0.2), so SDR keeps the
  game's brightness and only the colours change (grass at 0.2: saturation 0.78 -> 0.37, the same calm greens as on HDR).
- The shadow depth stays HDR only: `r_HDRTonemapping*WH` act in the HDR branch (§21). On SDR the script puts `ml_photo_sdr`
  over the weather charts with every poll (one chart for all weathers, built on `lut_02`; 1.0.0 put `ml_vanilla` there).
- SDR previews from tonight's PQ frames (inverted with the `photo` chart and the 1.55 lights-kept curve, then the SDR branch;
  `notes/sdr_preview.py`, sheets in `notes/sdr/`): medians equal to vanilla within 0.002 in all 12 views. Blind review (Fable,
  shuffled): `photo_sdr` preferred 3, vanilla 1 (misty morning: "slightly more orange haze"), equal 8; interiors and night
  "practically identical"; "nothing bothersome on SDR, at most slightly grey grass in drizzle", no banding or crushed blacks.
- **Depth steps**: 1.20 / 1.30 / 1.40 added between 1.10 and 1.50, lights-kept exponents from the model (the same fit that
  gives the list of §22 exactly): ShadowWH 1.25 / 1.37 / 1.49 (steps 0.15 / 0.27 / 0.39). Base 1.55 unchanged.
- **Depth in the save**: script global `ml_depth` = value x 100 (155), read at every load; a save without it gets 1.55
  (the save mechanism of MoodyWeather FINDINGS §23). Script test 83 checks (`tools/test_mod.py`).
- **In game with HDR on** (2026-12-21 10:08, MoodyBot `notes/night14/lut_check.py`, build installed): loaded, `ml_shadows`
  1.20 / 1.30 / 1.40 / 1.55 set ShadowWH 1.250 / 1.370 / 1.490 / 1.670 exactly, `Variables.GetGlobal("ml_depth")` = 155, the chart
  `ml_photo_sdr` loads by command (no error or missing-texture line, picture not pink; through the HDR branch it reads a little
  lifted, as expected), `ml_on` brings `photo` back. HDR behaviour as in 1.0.0.
- Not seen yet: the SDR picture on a real SDR screen (HDR off in the game menu: a user setting, not switched by the bot), and the
  depth coming back from a real save (the bot never saves).
- **User on SDR (2026-12-21 18:40, OLED with HDR off, playing)**: shadows OK; the greens too pale. On HDR the darker
  shadow round every leaf makes the green read stronger (the look was tuned with it), SDR lacks that.
  Model (`hdr_chain`, a leaf sRGB 70/100/40 at scene 0.03 / 0.1 / 0.3 / 1.0, saturation = Oklab C / L of the shown
  colour): HDR `photo` at 1.55 0.103 / 0.095 / 0.096 / 0.092; `photo_sdr` (green 0.38, green_low 0.30) 0.056 / 0.077 /
  0.074 / 0.070, i.e. about 20 % paler, 45 % in the darkest leaves. Candidates (`notes/sdr_green_looks.json`, dev build
  `--looks`): green / green_low 0.50 / 0.40 = 0.064 / 0.088 / 0.086 / 0.085; **0.62 / 0.50 = 0.072 / 0.099 / 0.099 / 0.100
  (matches HDR from scene 0.1 up)**; 0.75 / 0.60 = 0.080 / 0.109 / 0.112 / 0.115. Dev mod: a look named `*_sdr*` picked
  with `mld` becomes the SDR chart (`moodylut_dev.lua`, dev only). Live pick by the user pending.
- **User pick (2026-12-21 18:56, live with `mld`, HDR off)**: `g62` fits best, `g75` already too colourful (partly the
  scene), the old 0.38 looked OK in another scene; "62 is the win for SDR". Adopted: `photo_sdr` green 0.62,
  green_low 0.5 (`src/looks.json`), 83 script checks pass, unreleased build `b87e5edc` (zip
  `MoodyLUT-1.0.0-unreleased.zip`), to be installed with the game closed; the 1.0.0 zip untouched.
- MoodyLight review clips (MoodyLight FINDINGS §22, 2026-12-21): the new `ml_shadows 1.40` alone was the user's best pick
  in 5 of 13 inside views by day (game depth 1.55: 3), with the light shader in 2 more: the lighter steps are wanted.

## 29. `ml_off` is not a clean vanilla half for the showcase tool (2026-12-23, night 16, MoodyLUT 1.1.0, HDR, files of the render)
- The first vanilla halves of the A/B shots were taken with `ml_off` before the shot. The log said "look off", the curve was vanilla, but the colours of `photo` stayed: grass at
  Suchdol R 71 G 72 B 44 nits (vanilla of 2026-12-11 without the mod: 78 / 83 / 35; Moody 77 / 78 / 47), oak meadow G / R 1.11 (vanilla 1.40, Moody 1.16).
- Likely cause (not tested apart): the tool holds the weather with `BlendTimeOfDay` every 1.5 s, each call brings the pak's charts back (§25), the mod's poll puts `ml_vanilla` over them only
  every 5 s. In normal play weather changes once and the next poll corrects it.
- Rule: a vanilla half needs the mod's folder out of `Mods\` (the halves were taken again that way).

## 30. The 5 s poll can die at a load (2026-12-23, in game, 1.1.0) ✅ fixed in 1.2.0 (script test)
- With ten Lua mods loaded (dev mods too) MoodyLUT's timer had id 6 from the load on and never moved: the poll was dead. Script timer ids start again at 1 on a load, and a mod that kills
  its old id in `OnGameplayStarted` hits another mod's new timer. After MoodyShot and MoodyLight's play build stopped doing that, the poll ran again in the next session.
  So it needs a second mod with such a kill; the released Moody mods carry the pattern themselves (`M.Arm`, MoodyWeather `startTimer`).
- Effect: none with HDR on. With HDR off or after `ml_off` the pak's charts would stay after a fast travel, a wait or a weather change (§25), and an HDR switch in the menu
  would not be noticed.
- Fix in 1.2.0 (2026-12-24): no `KillTimer` any more, every timer belongs to one load (`M.gen`) and does nothing afterwards; 8 and 13 s after a load the script looks whether the
  poll has run and starts it again (log line `timer lost, started again`). Script tests with a stolen timer: 1.1.0 stays dead, 1.2.0 goes on with one poll. In game (23:47, the user,
  one load): `status: on`, no lost timer; the stolen timer itself was not provoked there.

## 31. Greener steps for players who find our greens too pale ✅ model / ❓ in game (2026-12-24, player feedback on Nexus, `notes/green_2026-12-24/`)
- Feedback: vanilla vegetation too vivid, ours too washed out, wanted "halfway"; the nights "look perfect on an OLED". The player's output
  (HDR or SDR) and version are not known. User decision: `photo` stays the main look, a greener choice comes on top.
- Measured on HDR frames of the showcase (inverted with the chart and curve they were taken with, median Oklab C / L of foliage, hue 100-160):
  by day `photo` keeps about 55 % of vanilla's green (Suchdol meadow 0.073 against 0.132 dim and 0.121 lit, Zdar 0.053 / 0.108, rain under the oak 0.086 / 0.166).
  Check: the Moody and the vanilla recording of Suchdol give the same numbers within 0.004.
- **New look field `green_night`** (`tools/make_lut.py`; missing = `green_low`, all present looks stay byte-identical): greens below chart input 0.14
  keep the old factor, from 0.27 on the new ones apply. Without it a greener `green_low` also colours moonlit woods (28 % of the way at step 50).
- Steps = share of the way from our green back to vanilla (day scenes 24-26 / 48-51 / 73-77 % before rounding, rain and dusk 19-26 / 38-50 / 55-76, both night scenes 0):

  | step | HDR `green` / `green_low` | SDR `green` / `green_low` |
  |---|---|---|
  | ours | 0.38 / 0.30 | 0.62 / 0.50 |
  | 25 | 0.56 / 0.55 | 0.75 / 0.75 |
  | **50** | **0.75 / 0.80** | **0.90 / 1.00** |
  | 75 | 0.95 / 1.05 | 1.05 / 1.15 |

  `green_night` stays 0.30 (HDR) / 0.50 (SDR). Factors near 1 are not yet vanilla: `sat` 0.93, the shadow repair and the removed green tint also calm.
- **Built as a file of its own** (user, 2026-12-24): `build_mod.py --variant Green` = step 50 as looks `photo_green` / `photo_green_sdr`, zip
  `MoodyLUT-1.1.0-Green.zip` (the pak hash changes with every build, the contents do not). Not a console switch: with HDR a chart set by command covers the chart of a dream (§25).
  Checked: greys and the darkest inputs equal the main version, largest change 60 of 255 in neon yellow-green; the main build still equals the
  released 1.1.0 file by file; 88 script checks.
- **First look in game** (2026-12-24 23:02-23:04, HDR, OBS stills, tour build with both looks): village edge and meadow at noon clearly greener than the main
  look, wood and sky the same; at the night stop both looks give the same picture. Rain and dusk not seen, no verdict of the user yet.
  Tour: MoodyBot `showcase/green_tour.toml` (six stops, time stands still, F7 = green or main), build `notes/green_2026-12-24/build_tour.py`.
- **User's verdict after the compare tour** (2026-12-24 23:14, HDR OLED, all six stops, MoodyBot FINDINGS 53): in the direct comparison the "washed out" call
  is understandable; the main look may get "a very little" stronger greens; step 50 is already too strong for the user but may be released as its own
  file; at night no difference at all.
- Candidates for the main look (HDR; share of the way to vanilla by day, saturation of noon foliage against today's 0.067): `green` / `green_low` 0.45 / 0.41 = 11 %, 0.072;
  **0.48 / 0.45 = 14-16 %, 0.074 (+10 %)**; 0.52 / 0.50 = 20 %, 0.077 (+15 %); step 50 = 0.092. Night 0 in all. SDR stays: its greens are at 0.62 / 0.50 since the
  user's live pick (section 28) and keep 67 % of vanilla by day, HDR 57 %. Mini tour ready: `build_tour.py plus`, MoodyBot `showcase/plus_tour.toml` (F7 = 0.48 against today, F6 also 0.52).
- **Main look changed** (2026-12-24 23:42): after a fine tour (main, +3, 5, 7, 10, 12, 15 %, `build_ladder.py`, MoodyBot `showcase/fine_tour.toml`) the user picked
  **+10 %**: `photo` = `green` 0.474, `green_low` 0.435, `green_night` 0.30. The log agrees: 107 s on +10 against 5-18 s on every other step, back on it at
  each stop (noon, morning, rain, dusk). The night was not visited this time, its greens are unchanged by the model. Before: `photo_v4`. `photo_sdr` stays.
- Steps 25 and 75 seen as a sheet only (`green_steps.jpg`). Open: the look in game, a forest at noon, and whether the step at dusk is smooth. Looks for the dev build:
  `python -I tools/build_mod.py --dev --looks notes/green_2026-12-24/looks.json`, then `mld photo_green50`.

## 32. Steam Workshop, and what `mod_order.txt` really does ✅ read and seen in logs / ✅ Workshop loading tested up to the main menu (2026-12-26, player question on Nexus)
Sources: Warhorse modding wiki KM-A-56 (installing), KM-A-58 / KM-A-85 (publishing), the Deep Silver modding page, names inside
`SteamWorkshopUploader.dll`, 1060 old `kcd.log` files. Upload folders and test plan: [WORKSHOP.md](WORKSHOP.md).
- **`mod_order.txt` is a list of what may load.** With the file the game loads only the ids in it, in that order, **Workshop mods too** (wiki). Without it
  everything loads: Workshop first, then `Mods\` by name. Logs agree: 26 starts without the file (`mod_order.txt not found`) opened the paks of
  every mod found, starts with it enabled only the listed ones (e.g. 49 found, 47 on; 28 found, 0 on in one start; what the file held then is not known).
- **So our install step was wrong for some players:** "create it if it does not exist, add this line". Whoever has other mods and no such file switches
  all of them off by creating it with one line. Right: add the line only if the file is there, otherwise do nothing. The step is in the pages,
  READMEs and zip texts of MoodyLUT and MoodyWeather (online), MoodyLight, and in `AGENT_INSTALL.md` of four repos. **Corrected in all texts on 2026-12-26**
  (GitHub and the four Nexus pages); the zips on Nexus (MoodyLUT 1.2.0, MoodyWeather 1.2.0) keep the old README.txt until the next release. `luamod.install` (building from
  source) created it too until 2026-12-28; now it leaves a missing file alone and warns when the Workshop holds a copy of the same mod id.
- MoodyLUT fits the Workshop: only `mod.manifest` + `Data\moodylut.pak`. Rain, Clouds and Light do not (file in `Engine\`, line in `pak.cfg`).
- Uploader (in the Mod Tools, `Tools\SteamWorkshopUploader\`): mod id only `a-z` and `_`, name, text and folder are required, cover at most 1 MB, tags from a
  fixed list. A new item is hidden until its owner changes that in Steam. No call for visibility, change notes or the long text in the program:
  so the text comes back cut to 255 characters when an item is updated (read through the Steam client, MoodySuite `docs/STEAM_API.md`).
- The wiki asks for uncompressed zips as paks; ours are deflated and load fine from `Mods\` (all releases).
- **Tested with the first hidden upload** (item 3863956144, 2026-12-26 23:14-23:20, game 1.5.6, five starts to the main menu, the Green build in `Mods\moodylut` as a marker, main on
  the Workshop; logs in MoodyBot `notes/workshop_2026-12-26/`): Steam delivers the release files byte for byte.

  | `Mods\moodylut` | `mod_order.txt` | loaded |
  |---|---|---|
  | there | with the line | Workshop only |
  | gone | with the line | Workshop |
  | gone | without the line | **nothing** |
  | gone | no file | Workshop |
  | there | no file | both paks, **the one in `Mods\` wins**, the script runs once |

  **For our own work: while MoodyLUT is subscribed, the Workshop copy wins over every build in `Mods\moodylut`** (the line is in our `mod_order.txt`). Unsubscribe before testing a build.
  So an old Nexus copy can hide a newer Workshop version: the page says to delete the folder first. Two copies do no harm otherwise.
  In a save with the Workshop version `ml` says on (user, 23:25).

## 33. Frame time: no measurable difference ✅ measured (2026-12-28 03:31-03:49, 1.2.0 main file, HDR, player question on Nexus)
- Four launches in turns, with and without the mod (folder and line in `mod_order.txt` gone; `kcd.log` checked each time), RTX 5070 Ti, 2560 × 1440, 13 h, clear sky, 11 windows of 4 s per place:
  dark attic 10.407 / 10.362 ms with, 10.382 / 10.368 without: **+0.01 ms**; empty country road 12.014 / 12.007 with, 11.932 / 12.018 without: **+0.04 ms**. Two launches of the same kind differ by up to 0.09 ms.
- As expected: the game reads its colour charts anyway, the mod only swaps them and sets three values of the curve.
- Not measured: SDR, the Green file (same script, other charts).
