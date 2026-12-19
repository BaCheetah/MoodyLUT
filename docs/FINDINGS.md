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

## 9. Third-party look reference: KCD II Enhanced 0.13.255 ✅ / ❓ (2026-12-18, static look at the Nexus installer, not run)
- What it is: a ReShade-based package (ReShade 6.8.0 add-on build as `dxgi.dll`, own add-on `KCD2Enhanced.addon64`, RenoDX DLSS 5 add-on, MFG Unlocker as `version.dll`, DLSS SR 310.9.16 swapped in). Its look ("less saturated, more real") comes from a **post-render HDR10 grade** applied before the UI (exposure, contrast, saturation, black level, CMY balance, "author's preferred look" preset), a ReShade preset `KCD2 by Alonz.ini`, and the optional DLSS 5 neural rendering filter. It also sets "hidden" GI / shadow / shadow-pool / async-compute cvars (quality cvars, suite rule 2) and forces HDR10 output.
- Installer: unsigned custom C++ exe (~1 MB) + 333 MB payload in its own format (footer `TWLRPAK1`, ChaCha20-encrypted, key not stored in plain in `.rdata` / `.data`): neither 7-Zip nor static scanners see the payload. Downloads ReShade from reshade.me with a SHA-256 check and MFG Unlocker from GitHub; asks for an unofficial NVIDIA `nvngx_dlssnr.dll` from a third-party GitHub repo on RTX 20-40.
- Conflict on this machine: it brings its own DLSS / FSR frame generation and hooks the same swapchain as the installed frame-generation mod (`KCD2FrameGeneration` + `d3d12.dll` proxy, which the Moody mods are developed with). KCD2 1.5 itself ships no frame generation (`Bin\Win64Shared`: DLSS SR, FSR upscaler, XeSS only).
- → For MoodyLUT the useful part is only the target look: a desaturated, less contrasty grade can be done inside the game's own `HDRPostProcess` chain (§1), without a swapchain hook, and stays visible to OBS / MoodyBench like the rest of the Moody look. Nothing from the package is used (suite rule: third-party files never; ideas from scratch).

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
- After loading a save most likely no chart either ❓ (bakery 19:49:58, no command in that session: saturation 0.280; forest 19:43:04:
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
- Not checked here: a real fast travel with this build (the built-in charts did take over in §17's snapshots), slow weather blends.
- Command 0 (no chart) stays without a chart after `BlendTimeOfDay` and after `SetWorldTime`: only a real fast travel / waiting
  brings the weather charts back.
- **Fire light turned pink** with the first `photo`: bakery, 0.02-0.4 nits, hue 28-32 against 38-40 without a chart. Cause: the green
  reduction reached into the yellows (Gaussian around hue 128, width 28). Now centre 120 with a narrow yellow side (18), `green` 0.55,
  and `fire_hue` 16 turns dark fire hues towards yellow. After it: bakery 46 / 44, inn 47 / 48, torch wall 45 / 44 (no chart 41 / 38,
  40 / 33, 38 / 40; `lut_02` 44 / 40, 46 / 39, 41 / 44): golden, slightly yellower than the game.
- Interiors, saturation: bakery 0.293 without a chart, 0.181 `lut_02`, 0.170 `photo`; inn 0.280 / 0.237 / 0.201; torch yard 0.174 / 0.108 / 0.076.
- The start place of the pool save (save276) flickers (seen by the user, a rare game bug): do not use it for pictures.
