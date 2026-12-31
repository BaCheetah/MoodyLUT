MoodyLUT
========
The same game, with the neon wiped off.

********************************************************************************************
MADE FOR HDR OLED. THE COLOURS ON SDR TOO.
  - The deep nights need HDR, switched on in Windows and in the game. On SDR you get the
    colours only: the same calm look at the game's own brightness, the shadows stay as in
    the game. SDR was tested on the same OLED with HDR switched off, not on an SDR monitor.
  - Made on and for an OLED. Nights go down to black. On IPS or VA displays it is untested:
    dark places are likely to turn into a black or grey area without detail.
********************************************************************************************

INSTALL
-------
  1. For the deep nights switch on HDR in Windows and in the game's settings. On SDR nothing
     needs to be set.
  2. Extract the zip into your game folder, the one that contains Bin, Data and Mods.
     Everything lands in Mods\moodylut.
  3. Only if you have a file mod_order.txt in the folder Mods: open it in Notepad, add this
     line and save. No such file? Skip this step and do not create one, or the game stops
     loading your other mods.

         moodylut

  4. Start the game and load a save.
  Not sure it runs? Open the console with ~ and type ml. Other mods gone since you installed
  this one? An older version of this page told you to create mod_order.txt. The game then
  loads only the mods listed in it. If you have the file only because of that, delete it.

TWO FILES
---------
  - Main file: calm greens, the look I play with
  - Green: the same mod with greener grass and leaves. Take one of the two, not both

GOOD TO KNOW
------------
  - One colour mod at a time. Does not work together with mods that replace the game's
    weather colour charts or set its HDR tone curve.
  - Too dark for you? Check the game's own brightness settings first, then type ml_shadows
    lighter in the console. Since 1.1.0 there are three lighter steps (1.20, 1.30, 1.40),
    and the step you pick is kept in your save.
  - A few quest scenes use a weather without a colour chart. In them the colours are the
    game's own; the deep shadows stay.
  - Tested on one display: an OLED with HDR10 and about 520 nits (SDR: the same OLED with
    HDR off), NVIDIA RTX 5070 Ti, 2560x1440, game 1.5.
  - Works with mods that change rain, clouds, sky or weather, and with regular Mods folder
    mods.

UNINSTALL
---------
  Delete the folder Mods\moodylut and, if you have a mod_order.txt, its line in there
  (nothing left in the file? Delete it). Nothing is written into your settings. Your saves
  keep one number, the shadow step you picked, which the game ignores without the mod. So
  you can add or remove it at any time.

UPDATE
------
  - Updating or switching files: extract the new zip over the old one, nothing else to do.

CONSOLE (optional, open it with ~)
----------------------------------
  ml                  what is on
  ml_off / ml_on      the vanilla picture / the look again, handy for comparing
  ml_shadows lighter  one step lighter shadows
  ml_shadows deeper   one step deeper shadows
  ml_shadows <value>  a fixed step: 1.10 (as in the game), 1.20, 1.30, 1.40, 1.50, 1.55
                      (MoodyLUT), 1.60, 1.65, 1.70
  The shadow step is kept in your save (HDR only; on SDR it waits for HDR). ml_off / ml_on
  last until you quit the game. The mod logs to kcd.log with the tag [MoodyLUT].

LINKS
-----
  MoodyLUT      https://www.nexusmods.com/kingdomcomedeliverance2/mods/4188
  Source        https://github.com/BaCheetah/MoodyLUT
  MoodyRain     https://www.nexusmods.com/kingdomcomedeliverance2/mods/4064
  MoodyClouds   https://www.nexusmods.com/kingdomcomedeliverance2/mods/4106
  MoodyWeather  https://www.nexusmods.com/kingdomcomedeliverance2/mods/4108
  MoodyLight    https://www.nexusmods.com/kingdomcomedeliverance2/mods/4319
