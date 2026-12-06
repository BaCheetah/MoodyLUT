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
- Cvars: `r_ColorGrading [0/1]`, `r_ColorGradingCharts`, `r_ColorGradingChartImage [path | 0]` ("To reset to a neutral color chart, call r_ColorGradingChartImage 0"), `r_ColorGradingFilters`, `r_ColorGradingLevels`, `r_ColorGradingSelectiveColor`, `r_HDRVignetting`, `r_HDRGrainAmount`, `r_GrainEnableExposureThreshold`, `r_Sharpening`, `r_HDRPipeline [-1/0/1/2]`.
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
