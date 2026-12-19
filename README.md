# MoodyLUT

Colour grading for *Kingdom Come: Deliverance II*, part of the Moody suite ([MoodyWeather](https://github.com/BaCheetah/MoodyWeather), [MoodyRain](https://github.com/BaCheetah/MoodyRain), [MoodyClouds](https://github.com/BaCheetah/MoodyClouds)).

**Status: development build**, nothing to install yet. Plan: [docs/PLAN.md](docs/PLAN.md), measured facts: [docs/FINDINGS.md](docs/FINDINGS.md).

> **Warning: made for OLED displays with HDR switched on.** Nights are graded down to the black level of an OLED: large parts of the picture lie below 0.2 nits. An IPS or VA display cannot show that range, there the night is likely to turn into a black or grey area without detail. The look is tuned for HDR output only; with SDR output the shadow depth does nothing and the colours are not the intended ones.

The idea: stay close to the vanilla look and make it a little more believable per weather, built as the game's own weather colour charts (a plain data mod, no scripts). Later, optionally, colour moods that follow the time of day and the situation.

No Warhorse game files are stored here: the build reads the vanilla charts from your game install.
