# Changelog

## 1.0.0
First public release. **HDR only, made for OLED displays.** There is no SDR version.
- **Calm, Realistic Colours**:
  - Greens lose their neon, skin and wood look natural, fire stays golden, blue skies stay blue.
  - Lit morning mist is pale instead of turquoise.
  - Dark colours no longer come out oversaturated on HDR output.
  - Built into the game's own colour charts for the weather, so it stays on through weather changes and fast travel.
- **Deep Nights That Keep Their Lights**:
  - Shadows go down to the black of an OLED: nights and cellars are dark, with outlines where there is a little light.
  - Torches, windows and fires keep their brightness.
  - `ml_shadows lighter` / `deeper` picks another depth.
- **Off Without HDR**: if HDR is off in the game's settings, MoodyLUT stays off and says so on the screen.
- **Clean & Light**: no `-devmode`, no helper mods, no graphics or quality settings touched, no extra render pass.
- **Console Commands**: `ml`, `ml_on`, `ml_off`, `ml_shadows`.
- **Tidy Install**: everything, readme and changelog included, sits in `Mods\moodylut\`; deleting that folder removes every file.
