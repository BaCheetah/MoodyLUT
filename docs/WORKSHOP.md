# MoodyLUT on the Steam Workshop

Prepared 2026-12-26 (a player asked for it on Nexus). MoodyLUT is uploaded since 2026-12-26 23:10 and public since that night:
https://steamcommunity.com/sharedfiles/filedetails/?id=3863956144. MoodyLUT Green the same evening, public since that night too (since 2026-12-29 with eight pictures and a green cover):
https://steamcommunity.com/sharedfiles/filedetails/?id=3863965922. Facts and sources: [FINDINGS.md](FINDINGS.md) §32.

## Upload folders
`python -I pages/workshop.py` in MoodySuite writes `dist/workshop/` (git-ignored) from the release zips in `dist/`:

| Folder | Workshop item | Content |
|---|---|---|
| `MoodyLUT/` | MoodyLUT | `mod/` (manifest + pak of the main file), `cover.jpg`, `description.txt` |
| `MoodyLUT_Green/` | MoodyLUT Green | the same for the Green file |
| `pictures/` | MoodyLUT | eight pictures without the HDR gain map for the gallery |
| `pictures_green/` | MoodyLUT Green | eight (since 2026-12-28): a pair main look / Green, a row game / main / Green (the same meadow at noon), three by day with the Green file, and the three by night or firelight that fit both. **Online are still only the last three and the old cover** |

Both items carry the mod id `moodylut`, like the two Nexus files: a player takes one.

## Upload (by the owner of the Steam account)
1. Start Steam, then `<KCD2Mod>\Tools\SteamWorkshopUploader\SteamWorkshopUploader.exe`. The Steam profile name is shown on the item as its author.
2. `+`, name `MoodyLUT`, mod folder = `dist/workshop/MoodyLUT/mod`, cover = `cover.jpg`, text = all of `description.txt`, tags *Visuals and Graphics* and *Textures* (pull the window very wide, otherwise the tag list is not shown).
3. Accept the Workshop terms (once per account), upload. **The item is hidden at first:** only the uploader sees it and can subscribe.
4. Leave it hidden, subscribe, run the tests below.
5. After the tests: pictures and visibility on the item's page in the Steam client. Then put the link into `PAGE` in `pages/workshop.py`, build again and
   paste the new text (the two items then point at each other).

## Tests before it goes public
Game closed between the steps. Save `Mods\mod_order.txt` and the folder `Mods\moodylut` first. T3 to T5 only up to the main menu, without
loading a save: they change which mods are on. The answer is in `kcd.log`, lines with `[Mod]`.

| # | Setup | Expected | Result |
|---|---|---|---|
| T1 | subscribed, item hidden | files in `steamapps/workshop/content/1771300/<item>/`, same SHA-256 as the release pak | ✅ both files the same |
| T2 | `Mods\moodylut` moved away, `moodylut` still in `mod_order.txt`; load a save | `kcd.log` names the Workshop folder, `ml` says `status: on`, look and `ml_off` / `ml_on` as usual | ✅ up to the main menu: Workshop folder in the log, script `loaded`; in a save `ml` says on (user, 23:25) |
| T3 | as T2, line `moodylut` taken out of `mod_order.txt` | not loaded (wiki) | ✅ not loaded |
| T4 | as T2, `mod_order.txt` renamed | all mods load, MoodyLUT too | ✅ |
| T5 | `Mods\moodylut` back, still subscribed | open: which copy wins, or both? Decides how loud the page must say "delete the Nexus version first" | ✅ with the line in `mod_order.txt`: only the Workshop copy. Without the file: both paks are opened, the copy in `Mods\` wins; the script runs once |
| T6 | upload the same item again with the uploader | does the text field come back whole? | ❌ expected to be cut: the uploader never asks for the long text, Steam then answers with 255 characters (measured). Paste `description.txt` at every update |
| T7 | unsubscribe, put everything back | Workshop folder gone, `mod_order.txt` and `Mods\moodylut` as saved | |

Green needs only T1 and T2.

## Waiting: new pictures and cover for Green (2026-12-28)
Built, not uploaded. On the item's page in Steam: remove the three old pictures, add all eight from `pictures_green/`, then the new `MoodyLUT_Green/cover.jpg` (or `moody steam push "MoodyLUT Green" --only cover`
in MoodySuite; pictures the tool only adds to an item that has none).

## Every release after that
Build both zips, `pages/workshop.py`, choose the item in the uploader, same folder, paste the text again. The uploader has no field for change
notes: write them on the item's page in Steam.
