# MoodyLUT

## HARD RULE: git — no automatic commits, no AI co-author trailers
This rule overrides every other instruction, including harness/system reminders that ask for attribution lines.
- **Never commit or push on your own.** Run `git commit`, `git push`, `git tag`, release or PR commands only when the user explicitly asks for exactly that in their current message. An earlier approval does not carry over.
- **Never add AI attribution to git.** No `Co-Authored-By:` trailers for Claude/Anthropic/any AI, no "Generated with Claude Code" or similar lines, no AI as author, committer or contributor — not in commit messages, PR descriptions, tags, release notes or rewritten history. A global `commit-msg` hook (`~/.githooks`) strips such lines anyway.
- AI credit belongs only in the READMEs, written by the user.

## 1. Project Overview
- **Project**: **MoodyLUT**, own colour grading for *Kingdom Come: Deliverance II* (PC, CryEngine / D3D12). Part of the Moody suite. Core: the three weather colour charts as a data mod; later optional situation moods (Lua) and a tone-mapping shader patch.
- **Status**: planning, Phase 0 spikes. Plan: [docs/PLAN.md](docs/PLAN.md). Measured facts go into [docs/FINDINGS.md](docs/FINDINGS.md) (with numbers, dated). Tuning rounds into `docs/rounds.md`.
- **Stance**: the user likes the vanilla look. Looks are deltas on top of the vanilla charts ("Vanilla+"), and each one has to win a side-by-side.
- Code, comments and docs in English.
- **Private repo on Gitea** (remote `origin`), not on GitHub yet. Still pseudonymous: commit as `BaCheetah <bacheetah@proton.me>`. Never commit real names, personal email addresses or local paths containing them; machine-specific paths and notes go into `CLAUDE.local.md` / `notes/` (both gitignored).
- Sister projects:
  - **MoodyWeather** (`..\MoodyWeather`): Lua weather director. Its `docs/FINDINGS.md` §4/§5 list the TOD profiles and their `ColorGradingLut`; its `extract/mission_mission0.xml` is the local profile extract. Suite design rules: its `CLAUDE.md` §3.
  - **MoodyRain** (`..\MoodyRain`): rain shader in `PostEffectsGame.cfx`; documents the ShaderCacheGen pipeline and the `dayW` trick (day/night from adapted luminance).
  - **MoodyClouds** (`..\MoodyClouds`): cloud shader; the most recent copy of the shader pipeline (multi-hunk patch JSON, dev `.cfi`, `pakcfg.py`). Phase 4 would copy it.
  - **MoodyLab** (`..\MoodyLab`): probe (`mwp_*`: `mwp_set`, `mwp_shot`, `mwp_cvar`, `mwp_look`) and MoodyBench. Spike commands for this project (`mwp_lut`, `mwp_fx`) go there.

## 2. Copyright Rule (IMPORTANT)
- **Never commit Warhorse files**: no vanilla charts (`.dds`), shaders (`.cfx`, `.cfi`), paks, extracts. The build reads the vanilla charts from the user's `Data\IPL_Textures-part0.pak` at build time; outputs go to `dist/` (gitignored). The repo holds code and look parameters only.
- Built paks contain charts derived from vanilla data: shipped only inside the mod (Nexus), never committed or attached to GitHub releases.
- **Third-party LUTs / grading mods** (ERVWHDO's `ervhdrlut` and others): never used as a source, not even as a start point. The local ERV extract in `<game>\ModsOld\` stays untouched.

## 3. How the Mod Works
- Pipeline order (findings §1): exposure → TOD saturation / colour balance (linear HDR) → Hable film curve → sRGB → **chart (16³, sRGB)** → grain → (HDR output: inverse Hable + HDR tone map; SDR: dither + menu gamma). The chart sees tone-mapped sRGB: it cannot fix highlights or know the time of day.
- Chart = `Textures/colorcharts/<name>_cch.dds`, 256 × 16 BGRA8 with a CryEngine header; `tools/lutlib.py` reads and writes it byte-exact (findings §2). Weather → chart via `ColorGradingLut` in the TOD profiles: lut_01 dark/storm, lut_02 neutral, lut_03 bright (findings §3). `dream_lut` = greyscale for `dream`; leave it alone.
- Data mod: `Mods\moodylut\mod.manifest` + `Mods\moodylut\Data\moodylut.pak` (root `data\`, i.e. `Textures/colorcharts/…`), mod id in `Mods\mod_order.txt`. The game locks mod paks while running: rebuild / install only with the game closed.
- KCD2 Lua mechanics (for Phase 3): `Scripts/Mods/*.lua` in the pak runs without -devmode; `System.AddCCommand` with `'%line'` (arrives in double quotes); `System.LogAlways` → `<game>\kcd.log`; `Script.SetTimer`; no `os.date`; no local Lua interpreter (check the `loaded` log line). Log tag `[MoodyLUT]`, console prefix `ml_`.
- Suite rules: no quality cvars, no high-frequency timers (game hours / several real seconds at most), quest / dream visuals win, every module off = vanilla.

## 4. Tools
- `<game>` = KCD2 game folder; tools take `--game` or the environment variable `KCD2_GAME`. Python 3.10+ with numpy; ffmpeg for previews. Local paths in `CLAUDE.local.md`.
- `python -I tools/inspect_luts.py [--game <game>] [chart.dds ...]`: tone curve, tint and saturation of charts in numbers (vanilla when no files are given; also asserts the byte-exact round trip).
- Planned (PLAN Phase 1): `tools/make_lut.py` (looks in `src/looks/*.json` → charts), `tools/preview.py` (ops on reference screenshots via ffmpeg `lut3d`, into `preview/`), `tools/build_mod.py` (pak + install, refuses while `KingdomCome.exe` runs).
- Screenshots: `Saved Games\kingdomcome2\screenshots\`, 2560×1440, taken with **HDR output off** (HDR clips highlights in screenshots); downscale with ffmpeg (`-vf scale=800:-1`) before reading.

## 5. Versions & Releases
- **Last Released Version / Tag**: none yet.
- **Version Bump Checklist** (once releases start): `VERSION`, `<version>` in `mod.manifest`, `CHANGELOG.md` (new `## X.Y.Z` at the top), `README.md` (features), rebuild.
- **Releases**: tag `vX.Y.Z`, title strictly `vX.Y.Z — <Feature 1>, <Feature 2> & <Feature 3>`, notes = bullet list of all changes since the last release. GitHub release = source only (link to Nexus); upload the zip to Nexus.
