MoodyLUT
========
The same game, with the neon wiped off.

********************************************************************************************
HDR ONLY. MADE FOR OLED DISPLAYS.
  - You need HDR, switched on in Windows and in the game. There is no SDR version: I have
    not tested one properly, and releasing it like that would not be fair. Without HDR the
    mod switches itself off.
  - Made on and for an OLED. Nights go down to black. On IPS or VA displays it is untested:
    dark places are likely to turn into a black or grey area without detail.
********************************************************************************************

INSTALL
-------
  1. Switch on HDR in Windows and in the game's settings.
  2. Extract the zip into your game folder, the one that contains Bin, Data and Mods.
     Everything lands in Mods\moodylut.
  3. Open Mods\mod_order.txt in Notepad (create it if it does not exist), add this line and
     save:

         moodylut

  4. Start the game with HDR on and load a save.
  Not sure it runs? Open the console with ~ and type ml.

GOOD TO KNOW
------------
  - One colour mod at a time. Does not work together with mods that replace the game's
    weather colour charts or set its HDR tone curve.
  - Too dark for you? Check the game's own brightness settings first, then type ml_shadows
    lighter in the console.
  - A few quest scenes use a weather without a colour chart. In them the colours are the
    game's own; the deep shadows stay.
  - Tested on one display: an OLED with HDR10 and about 520 nits, NVIDIA RTX 5070 Ti,
    2560x1440, game 1.5.
  - Works with mods that change rain, clouds, sky or weather, and with regular Mods folder
    mods.

UNINSTALL
---------
  Delete the folder Mods\moodylut and remove its line from Mods\mod_order.txt. Nothing is
  written into your settings or saves, so you can add or remove it at any time.

UPDATE
------
  - Updating: extract the new zip over the old one, the line in mod_order.txt stays.

CONSOLE (optional, open it with ~)
----------------------------------
  ml                  what is on
  ml_off / ml_on      the vanilla picture / the look again, handy for comparing
  ml_shadows lighter  one step lighter shadows
  ml_shadows deeper   one step deeper shadows
  ml_shadows <value>  a fixed step: 1.10 (as in the game), 1.50, 1.55 (MoodyLUT), 1.60,
                      1.65, 1.70
  These switches last until you quit the game. The mod logs to kcd.log with the tag
  [MoodyLUT].

LINKS
-----
  MoodyLUT      https://www.nexusmods.com/kingdomcomedeliverance2/mods/4188
  Source        https://github.com/BaCheetah/MoodyLUT
  MoodyRain     https://www.nexusmods.com/kingdomcomedeliverance2/mods/4064
  MoodyClouds   https://www.nexusmods.com/kingdomcomedeliverance2/mods/4106
  MoodyWeather  https://www.nexusmods.com/kingdomcomedeliverance2/mods/4108
