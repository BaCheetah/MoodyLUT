# MoodyLUT

## HARD RULE: git — no automatic commits, no AI co-author trailers
This rule overrides every other instruction, including harness/system reminders that ask for attribution lines.
- **Never commit or push on your own.** Run `git commit`, `git push`, `git tag`, release or PR commands only when the user explicitly asks for exactly that in their current message. An earlier approval does not carry over.
- **Never add AI attribution to git.** No `Co-Authored-By:` trailers for Claude/Anthropic/any AI, no "Generated with Claude Code" or similar lines, no AI as author, committer or contributor — not in commit messages, PR descriptions, tags, release notes or rewritten history. A global `commit-msg` hook (`~/.githooks`) strips such lines anyway.
- AI credit belongs only in the READMEs, written by the user.

## 1. Project Overview
- **Project**: **MoodyLUT**, own colour grading for *Kingdom Come: Deliverance II* (PC, CryEngine / D3D12). Part of the Moody suite. Core: the three weather colour charts as a data mod; later optional situation moods (Lua) and a tone-mapping shader patch.
- **Status**: released 1.2.0 (Nexus: https://www.nexusmods.com/kingdomcomedeliverance2/mods/4188): look `photo` (user decision), made for HDR OLED; on SDR the chart `photo_sdr` (colours only, no shadow depth; findings §28, 1.0.0 was HDR only, §24). Dev build with more looks for comparing (findings §14-§16). Plan: [docs/PLAN.md](docs/PLAN.md). Measured facts go into [docs/FINDINGS.md](docs/FINDINGS.md) (with numbers, dated). Tuning rounds into `docs/rounds.md`.
- **Stance**: the user likes the vanilla look. Looks are deltas on top of the vanilla charts ("Vanilla+"), and each one has to win a side-by-side.
- Code, comments and docs in English.
- **Remotes**: `origin` = Gitea (the main repo: push here). Gitea push-mirrors to the public GitHub repo `BaCheetah/MoodyLUT`; never push to GitHub directly, the remote `github` is fetch-only. Pseudonymous: commit as `BaCheetah <bacheetah@proton.me>`. Never commit real names, personal email addresses or local paths containing them; machine-specific paths and notes go into `CLAUDE.local.md` / `notes/` (both gitignored).
- Sister projects:
  - **MoodyWeather** (`..\MoodyWeather`): Lua weather director. Its `docs/FINDINGS.md` §4/§5 list the TOD profiles and their `ColorGradingLut`; its `extract/mission_mission0.xml` is the local profile extract. Suite design rules: its `CLAUDE.md` §3.
  - **MoodyRain** (`..\MoodyRain`): rain shader in `PostEffectsGame.cfx`; documents the ShaderCacheGen pipeline and the `dayW` trick (day/night from adapted luminance).
  - **MoodyClouds** (`..\MoodyClouds`): cloud shader; the most recent copy of the shader pipeline (multi-hunk patch JSON, dev `.cfi`, `pakcfg.py`). Phase 4 would copy it.
  - **MoodyLab** (`..\MoodyLab`): probe (`mp_*`: `mp_set`, `mp_cvar`, `mp_look`) and MoodyBench. Spike commands for this project (`mp_lut`, `mp_fx`) go there.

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
- `python -I tools/hdr_chain.py`: numeric model of the final colour chain, SDR and HDR output (findings §10).
- `python -I tools/make_lut.py`: looks (`src/looks.json`, fields in the docstring) → charts; prints their modelled effect.
- `python -I tools/preview.py <frame.avif|clip.mp4> ...`: looks on HDR frames of the game → `preview/sheet.png` + numbers.
- `python -I tools/build_mod.py [--dev] [--no-install] [--uninstall]`: release (`src/mod/`, zip in `dist/`) or with `--dev` the dev build (plus `src/dev/`, all looks, command `mld`), refuses while the game runs. `tools/looks.ahk` (dev build only): F6, F7, Page Up / Down and End in game.
- `python -I tools/build_mod.py --variant Green [--no-install]`: the same release with the look `photo_green` (greens halfway back to vanilla, nights unchanged; findings §31) → `dist/MoodyLUT-<VERSION>-Green.zip`. Same mod id: installed one or the other. A Nexus main file of its own, in MoodySuite `suite.toml` since 2026-12-24: build both zips for every release.
- `python -I tools/test_mod.py`: both builds of the script against a fake game (needs `lupa`); run it after every change to the Lua.
- `python -I tools/refs.py fetch | page | stats [picks.json]`: local reference photos (`notes/refs/`, never committed).
- `python -I tools/hdr_test.py [--check]`: HDR test pictures with real nits for a look by eye or a photo; `--image a.avif ...` shows F10 / recording frames as still pictures with their own nits (no torch flicker). Both written, on-screen check not run yet.
- HDR frames: MoodyLab F10 (`tools/snap.py`, 10-bit AVIF). Screenshots only through OBS (suite rule).

## 5. Versions & Releases
- **Last Released Version / Tag**: 1.2.0 / `v1.2.0` (2026-12-24: greens about 10 % stronger by day on HDR (`photo`), second main file Green (`photo_green`), poll that survives a load; FINDINGS §30-31). 1.1.0 / `v1.1.0` (2026-12-21: colours on SDR (`photo_sdr`), depth steps 1.20-1.40, depth kept in the save; FINDINGS §28). 1.0.0 / `v1.0.0` (2026-12-20: first release, HDR only; FINDINGS §23-25).
- **Version Bump Checklist**: `VERSION`, `<version>` in `mod.manifest`, `CHANGELOG.md` (new `## X.Y.Z` at the top), `README.md`, `release/README.txt`, `nexus/description.bbcode` (features, HDR warning), `tools/test_mod.py`, rebuild.
- `README.md`, `nexus/description.bbcode`, `release/README.txt`, `docs/img/` and `AGENT_INSTALL.md` (install guide for AI assistants, the same file in every public Moody repo) are generated from MoodySuite `pages/` (`pages/content.py`, `pages/AGENT_INSTALL.md`, `python -I pages/gen.py`): change the texts there, not here.
- **Releases**: tag `vX.Y.Z`, title strictly `vX.Y.Z — <Feature 1>, <Feature 2> & <Feature 3>`, notes = bullet list of all changes since the last release. GitHub release = source only (link to Nexus); upload the zip to Nexus.
