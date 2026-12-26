# MoodyLUT on the Steam Workshop

Prepared 2026-12-26 (a player asked for it on Nexus), nothing uploaded yet. Facts and sources: [FINDINGS.md](FINDINGS.md) §32.

## Upload folders
`python -I pages/workshop.py` in MoodySuite writes `dist/workshop/` (git-ignored) from the release zips in `dist/`:

| Folder | Workshop item | Content |
|---|---|---|
| `MoodyLUT/` | MoodyLUT | `mod/` (manifest + pak of the main file), `cover.jpg`, `description.txt` |
| `MoodyLUT_Green/` | MoodyLUT Green | the same for the Green file |
| `pictures/` | both | eight pictures without the HDR gain map for the gallery |

Both items carry the mod id `moodylut`, like the two Nexus files: a player takes one.

## Upload (by the owner of the Steam account)
1. Start Steam, then `<KCD2Mod>\Tools\SteamWorkshopUploader\SteamWorkshopUploader.exe`. The Steam profile name is shown on the item as its author.
2. `+`, name `MoodyLUT`, mod folder = `dist/workshop/MoodyLUT/mod`, cover = `cover.jpg`, text = all of `description.txt`, tags *Visuals and Graphics* and *Textures*.
3. Accept the Workshop terms (once per account), upload. **The item is hidden at first:** only the uploader sees it and can subscribe.
4. Leave it hidden, subscribe, run the tests below.
5. After the tests: pictures and visibility on the item's page in the Steam client. Then put the link into `PAGE` in `pages/workshop.py`, build again and
   paste the new text (the two items then point at each other).

## Tests before it goes public
Game closed between the steps. Save `Mods\mod_order.txt` and the folder `Mods\moodylut` first. T3 to T5 only up to the main menu, without
loading a save: they change which mods are on. The answer is in `kcd.log`, lines with `[Mod]`.

| # | Setup | Expected | Result |
|---|---|---|---|
| T1 | subscribed, item hidden | files in `steamapps/workshop/content/1771300/<item>/`, same SHA-256 as the release pak | |
| T2 | `Mods\moodylut` moved away, `moodylut` still in `mod_order.txt`; load a save | `kcd.log` names the Workshop folder, `ml` says `status: on`, look and `ml_off` / `ml_on` as usual | |
| T3 | as T2, line `moodylut` taken out of `mod_order.txt` | not loaded (wiki) | |
| T4 | as T2, `mod_order.txt` renamed | all mods load, MoodyLUT too | |
| T5 | `Mods\moodylut` back, still subscribed | open: which copy wins, or both? Decides how loud the page must say "delete the Nexus version first" | |
| T6 | upload the same item again with the uploader | open: does the text field come back whole? If not, paste `description.txt` at every update | |
| T7 | unsubscribe, put everything back | Workshop folder gone, `mod_order.txt` and `Mods\moodylut` as saved | |

Green needs only T1 and T2.

## Every release after that
Build both zips, `pages/workshop.py`, choose the item in the uploader, same folder, paste the text again. The uploader has no field for change
notes: write them on the item's page in Steam.
