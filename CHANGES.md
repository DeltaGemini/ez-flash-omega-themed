# Changes from the official K1.10 source

The Apache License 2.0 asks forks to say which files they changed. Starting point: tag
`upstream-k1.10` (ez-flash/omega-kernel commit `ea5cc4e`).

## Building on Linux with current devkitARM

- `Makefile`: the output is always named `ezkernel`, whatever the folder is called, so the ROM header
  carries the same name as the official file. `-fpermissive` added, because GCC 14 and newer reject
  implicit declarations and loose pointer types that the original GCC only warned about.
- `source/draw.c`: includes `HZK12.h` with the file's real capitalisation (Windows ignores case,
  Linux doesn't).
- `build.sh` added: builds in a cache folder with no spaces in its path and copies `ezkernel.bin` back.
- `README.md` rewritten for this fork, `CHANGES.md` added.

## Starship Panels look

- `source/theme.h` added: the palette, the list icons' see-through colour (`ICON_KEY`, magenta) and
  `ROW_COLOR`.
- `source/ezkernel.c`: the `gl_color_*` colours set from the palette; new `gl_color_list_sel_text`.
  In the SD and NOR lists the selected row's text is drawn black on the selection bar
  (`ROW_COLOR`), and list icons are drawn with `ICON_KEY` as see-through instead of the text colour.
- `source/ezkernel.h`: declares `gl_color_list_sel_text`, includes `theme.h`.
- `source/showcht.c`: cheat window background from the palette.
- `source/images/*.h`: all artwork replaced except the two manual QR codes (`English_manual.h`,
  `Chinese_manual.h`), generated from `art/*.png` by `tools/png2h.py`.
- `art/` (artwork, Antonio font and its licence) and `tools/` (`make_art.py`, `png2h.py`,
  `preview.py`) added; `build.sh` runs `png2h.py` before building.

## Covers

- `source/ezkernel.c`: the thumbnail feature replaced by a cover panel. With the setting on
  (`gl_show_Thumbnail`, still saved in the same place and toggled with SELECT), every SD list row
  is `COVER_LIST_CHARS` (18) characters wide and sizes are hidden, and `Show_cover_panel` draws the
  frame, the system and size, the 100x100 cover read from `media/omega/<name>.cov` (`Load_cover`),
  or a no-cover / folder picture, and the title on two lines. Works for every file type, not just
  GBA. `Load_Thumbnail` and `gImage_NOTFOUND` removed. Covers default to on when the setting has
  never been saved. The long-name scroller draws in the selection text colour.
- `source/theme.h`: `COVER_LIST_CHARS`, `COVER_LIST_W`.
- `source/lang.c`: the SELECT help line reads "Covers on/off".
- New pictures `COVERPANEL`, `NOCOVER`, `COVERDIR`; `NOTFOUND` removed.
- `tools/make_covers.py` added; `tools/preview.py` shows the cover screen (and real `.cov` files).

## Themes

- `source/themes.c` added: the theme picker, opened with L+SELECT in the SD list. Lists the
  `.bin` files in `/THEMES`, checks the chosen one is an Omega kernel (size, "ezkernel" title,
  0x96 byte, header check byte), copies it to `/ezkernel.tmp`, then renames: the old
  `/ezkernel.bin` to `/ezkernel_prev.bin`, the copy to `/ezkernel.bin`. The cart's boot loader
  installs it when the GBA is switched on with R held.
- `source/ezkernel.c`: L+SELECT opens the picker (SELECT alone still toggles covers); the Help
  page lists it. `source/ezkernel.h` declares `Theme_picker`.
- Colours renamed by role (`SP_PRIMARY`, `SP_FRAME1`, `SP_TEXT`, ...) and moved to the generated
  `source/theme_palette.h`, which `theme.h` includes; `THEME_NAME` added.
- `tools/themes.py` added (Starship Panels, Starship Panels Blue, Starship Bridge 1960s);
  `tools/make_art.py` draws any of them (`--theme`, `--art`, `--header`) and writes the palette
  header; `tools/preview.py` takes `--art`, `--palette`, `--out`; `./build.sh themes` builds
  every theme into `themes/`. Michroma font added to `art/fonts`.
- `art/RECENTLY.png` no longer has the "HISTORY" label, as the theme picker uses it too.

## Carousel and the Legend theme

- `source/carousel.c` added: carousel themes (`THEME_CAROUSEL`) show the SD list as the selected
  item's wheel logo (`.whl`, drawn see-through) or its name at twice the font size, its system
  and size, and a strip of five 44x44 covers (`.cvs`) with the selected one framed. A five-slot
  cache in pReadCache means a step reads one cover. `source/ezkernel.c` calls it instead of the
  list, skips the cover panel and name scroller, and swaps left/right with up/down while in the
  SD list (`Swap_arrows`).
- `source/ezkernel.c`: `Load_pic` (any make_covers.py picture), `Clean_title`, `Split_title`,
  `System_label` and `Copy_text` shared through `ezkernel.h`. Folders named `media` are hidden
  from the SD browser. pReadCache's use while browsing is documented in `ezkernel.h`.
- `SP_BG` (background colour) and `THEME_CAROUSEL` added to the generated palette; the theme
  picker clears to `SP_BG`.
- `tools/themes.py`: the Legend theme (style "legend", layout "carousel") and the `layout` and
  `bg` settings. `tools/make_art.py`: the legend style, the carousel's SD background and the
  `THUMBDIR`/`THUMBNONE` tiles. `tools/make_covers.py` also makes `.cvs` and `.whl` files.
  `tools/preview.py --carousel FOLDER` mocks up the carousel. Noto Serif Bold added to `art/fonts`.

## Picture packs (speed)

- Moving through the carousel was slow: each step opened files by name in a folder of
  hundreds of long names, and FatFs compares every name. `tools/make_covers.py` now writes one
  `media/omega/pictures.pak` per ROM folder (covers, small covers and logos, with an index sorted
  by a hash of the ROM's name) instead of separate files; `--remove-old` deletes those.
- `source/pictures.c` added: opens the current folder's pack once and keeps its index in
  pReadCache (`RC_INDEX`), checked by checksum and read again if something wrote over it, so a
  picture is a seek and a read. The cover panel and the carousel load from it (`Pictures_load`);
  `Load_pic` removed.
- The carousel's cover cache now lasts until the folder changes (every step past the first ten
  is a full redraw, which used to empty it); each cached cover is checked by checksum.
  `Pictures_forget` and `Carousel_forget` run when the folder is read again and after the theme
  picker.
- Carousel themes leave out the cover panel and its pictures (about 25 KB): Legend is 1.37 MB.

## Home screen and the card-wide library

- `source/home.c` added: home themes (`THEME_HOME`) open on rows of covers (NOR from the cart,
  the library's GBA, GB/GBC and NES rows, SYSTEM). `source/ezkernel.c` runs it where the browser
  loop restarts (`re_showfile`), so every Back and cancelled menu returns to it, and does what
  was picked with K1.10's own code: a game is launched by path through the Recently-played
  branch (`HOME_PLAY`, `home_path`), a NOR game through the NOR list, Settings and Help as pages,
  Files as the folder browser (B in its top folder returns home, `home_files`).
- Fix: `play_re` is reset at `re_showfile`. K1.10 never reset it, so after cancelling a game
  opened from Recently played, the next game picked in the list launched the recent one.
- `tools/make_covers.py` writes one `/media/omega/library.pak` for the whole card (pictures in
  five sizes, plus the home rows with each game's path and title) instead of a pack per folder;
  `source/pictures.c` reads it (`Library_rows`, `Library_string`, `Pictures_load_hash`).
  pReadCache's layout reworked for it (ezkernel.h).
- `THEME_HOME`, `THEME_ROUND` and `THEME_LIST` added; the cover panel is for list themes only.
- `tools/themes.py`: the Starship themes and Legend use the home layout; the Pocket theme added
  (style "pocket", the kernel's own font). `tools/make_art.py` draws the home screen's header,
  row labels and SYSTEM icons and the Pocket style; `tools/preview.py --home CARD` mocks up the
  home screen from a card's library.
- Fix (`source/draw.c`): `DrawPic` copied a picture's whole width even when part of it was off
  the right edge, so the rest wrapped onto the left of the next line (stock screens never draw
  past the edge; the home screen's covers do).
- The RetroManager name is no longer shown: the home screen's header has a small plain shape
  in its place, and each splash screen is titled with the theme's name.
- Fix (`source/draw.c`): `Clear`, `ClearWithBG` and `DrawPic` draw nothing when asked to start
  off the screen. Starting right of x=239 made the width negative, which as a u16 copied about
  128 KB of scratch memory into the screen per line: the garbled home screen on the SYSTEM row,
  where the third tile's outline starts at x=245.
- Fix (`tools/make_covers.py`): the library is remade when art is added, removed or replaced,
  judged by each art file's name, size and date (recorded in `library.lst`), not by being newer
  than the library: copied art keeps its old date, so new covers were missed.
- Fix (`Split_title`): titles break at the last space that fits (it only looked near the end of
  the line, so "Final Fantasy" became "Final Fant / asy" on the no-cover tiles).

## Saves and other files under /SYSTEM

- Saves (`.sav`, `.esv`, `.mde`), real-time saves (`.rts`), cheats, patches and the
  Recently-played list now live under `/SYSTEM` (`/SYSTEM/SAVER`, `/SYSTEM/RTS`,
  `/SYSTEM/CHEAT`, `/SYSTEM/PATCH`), where the DS Style kernels keep them, instead of K1.10's
  `/SAVER`, `/RTS`, `/CHEAT` and `/PATCH` at the card's root. Every kernel on the card then
  shares one set of saves. Before this, games started without their saves on a card set up by
  DS Style (the kernel made new blank ones in `/SAVER`). `/SYSTEM` is created if missing.

## Save backups

- `source/ezkernel.c`: `Backup_save` runs when a game starts with an existing save: the save is
  copied to `/SYSTEM/SAVER/BACKUP/<save name>.1`, the older copies move up to `.5`, the oldest
  goes. Blank saves and saves the same as `.1` aren't copied. The copy is written to `.new` in
  full before anything is renamed.

## Backdrops: Zelda 40th Anniversary and Pokemon Generations

- `tools/themes.py`: the `backdrop` setting (a picture in `../official-art`, outside the
  repository, with its fit, fades and panning) and two themes that use it; `backdrop_path`.
- `tools/make_art.py`: `HOMEBG` (the home screen's backdrop, 144 rows high, 256 colours), the
  pages, Recently played and the splash drawn over the faded backdrop, slim row labels on a
  plate; `THEME_BG`, `THEME_BG_W` and `THEME_BG_SCROLL` in the palette header. The pocket
  splash puts a long theme name's last words on the small line.
- `tools/png2h.py`: `HOMEBG` is written as a byte a pixel plus its 256 colours.
- `source/home.c`: with a backdrop, the rows are drawn into Vcache with `BG_KEY` (bit 15, which
  no picture or colour uses) where the background shows, and `Compose` puts them on the screen
  with the backdrop in those pixels, so redraws no longer flicker. A backdrop wider than the
  screen pans a pixel every `THEME_BG_SCROLL` frames, to its end and back, rewriting only its
  own pixels. The selected game's title goes on a plate. Themes without one draw as before.
- `build.sh`: `themes` skips a theme whose backdrop picture is missing.
- `tools/preview.py`: the home screen mock-up draws the backdrop.

## Highlight colour

- `tools/themes.py`: a `highlight` colour for highlighted text (the chosen item in menus and
  settings, Help's key names, the theme picker's chosen theme, the carousel's big name); the
  primary colour unless a theme gives one. Pocket and Pokemon Generations give red: their
  yellow primary couldn't be read as text on cream. `SP_HIGHLIGHT` in the generated palette;
  `gl_color_selected` uses it.

## Save states: a 7-second wait

- `source/gba_rts_only.s`, `source/gba_rts_patch.s` (the code patched into a game for save
  states, cheats, sleep and reset): `Save_fade`. After a save state is written, the game stays
  frozen and the screen fades from dark back to normal over 7 seconds (`SAVE_FADE_FRAMES`, 420
  frames), with sound muted. The cart copies the state to the `.rts` file on the SD card by
  itself and the game can't tell when that's done, so this is a wait to switch off after, not a
  check. Windows are off during the fade; `DISPCNT`, `BLDCNT` and the sound enables are put back,
  `BLDY` (which can't be read) is left at 0. Replaces the full patch's short delay loop.
  A game in NOR has the patch from when it was written there.
- `source/home.c`: the home screen starts on the NOR row (it started on the first library row).

## Favourites

- `source/home.c`: SELECT on a GBA, GB or GBC game in a library row adds it to the NOR row's
  end, after the games in NOR, or takes it off; SELECT on a favourite in the NOR row takes it
  off. Favourites are kept in `/SYSTEM/SAVER/Favourites.txt` (a path a line, at most 32) and
  started from the SD card by path, as library games are. Their covers, in the NOR row and in
  their own rows, get a corner tag (`SP_ALERT`), matched by file name hash. The header shows
  what SELECT did until the next move. The empty NOR row reads "No NOR games or favourites".
- Work RAM had only 408 bytes free, so the favourites' paths are kept in `pReadCache` at
  `RC_FAVS` (0x1D900-0x1F8FF, after the theme picker's area; `source/ezkernel.h`), and read
  from the file again each time the home screen opens, as other screens use that buffer. The
  file is read and written with the kernel's `gfile`.
- A failed open, write or close when saving shows "NOT SAVED: ... ERROR n" in the header, and a
  failed read when the home screen opens "FAVOURITES: ERROR n". A trial build also read the file
  back after saving to compare it; that went once SD writes reported their failures (below).

## make_covers.py: an empty library is made again

- `tools/make_covers.py`: a `library.pak` that is empty or shorter than its index promises no
  longer counts as up to date, even when `library.lst` matches (a card taken out before the
  computer finished writing left a 0-byte library and a whole list, so the home screen had only
  the NOR and SYSTEM rows and the script kept saying "up to date"). Both files are written with
  `fsync`, then `os.sync()`, and the library is checked after writing.
- `tools/library_from_list.py` added: makes `library.pak` from `library.lst` alone, without
  covers, for when there's no computer to run `make_covers.py` on the card.

- `tools/make_covers.py`: art that can't be decoded whole is skipped and listed instead of
  stopping the script (the card had 168 covers and logos left empty or cut to 128 KB
  multiples). `--art EXTS=FOLDER` adds media folders on the computer (holding `box2d/`,
  `wheel/`), for those ROM types, tried after the card's own art.

## Users

- `source/users.c` added: users, each with their own saves, save backups and save states. The
  first user keeps `/SYSTEM/SAVER` and `/SYSTEM/RTS`; others are folders `/SYSTEM/USERS/<name>/`
  with `SAVER` and `RTS`. `/SYSTEM/users.txt` holds `first=` and `active=`; a user whose folder
  is gone falls back to the first. `User_chdir` makes the playing user's folder current. The
  users screen (A plays as, SELECT renames, a last line for a new user) and an on-screen
  keyboard (`Keyboard`) for names; names are checked for blanks, end spaces and clashes
  (ignoring case). Its list borrows `pReadCache` at `RC_THEMES` while open.
- `source/ezkernel.c`: `Users_init` after the card is mounted; a game's save is opened in
  `User_chdir("SAVER")` instead of `/SYSTEM/SAVER`; Recently played is written to
  `/SYSTEM/SAVER/Recently play.txt` by its full path, so it stays the cart's.
- `source/GBApatch.c`: save states are opened in `User_chdir("RTS")`. Save types (`.mde`)
  stay in `/SYSTEM/SAVER`.
- `source/home.c`: Users is the SYSTEM row's first tile (its title says who is playing) and
  opens the users screen; the playing user's name is at the header's left; the first user is
  asked for a name the first time the home screen opens.
- `tools/make_art.py`: a Users icon (two figures) first in `HOMEICONS` and `HOMEICONS2`;
  `tools/png2h.py` and `tools/preview.py` know the sixth icon.

## SD reads and writes that fail are reported

- `source/Ezcard_OP.c`: `Read_SD_sectors` and `Write_SD_sectors` try a transfer the cart doesn't
  confirm (`Wait_SD_Response` times out) up to 5 times, then answer FatFs with an error. K1.10
  tried a read twice and then copied the cart's buffer anyway, and never checked writes; both
  always answered "done". On a card here that let FatFs take a failed read's leftovers (NOR
  flash contents) for a sector of `/SYSTEM/SAVER`, put a second `Favourites.txt` in what looked
  like free entries, and write the sector back: three sectors of junk over the folder's
  entries, one save's name lost, and about 40 saves' clusters shown as free in the allocation
  bitmap. Now a failed read makes the FatFs call fail (FatFs drops the sector rather than
  writing it back), so the kernel's own error messages appear instead.

## README screenshots

- `docs/screenshots/`: the home screen in the five themes whose art is ours, drawn by
  `tools/preview.py` from a demo card of made-up games (`tools/make_demo_card.py`, covers drawn
  by the script), so no real game's box art is in the repository.
- `tools/preview.py`: `--nor "A.gba,B.gba"` sets the NOR row's games for `--home`.
- README: screenshots, a quick start, the status of everything tried on the cart, and example
  paths that aren't one computer's.

## Licence notices

- Each file changed from K1.10 now starts with a notice that it was modified for this project,
  pointing here (Apache License 2.0, section 4b): `Makefile`, `source/Ezcard_OP.c`,
  `GBApatch.c`, `draw.c`, `ezkernel.c`, `ezkernel.h`, `lang.c`, `showcht.c`, `gba_rts_only.s`
  and `gba_rts_patch.s`. `tools/png2h.py` writes one into every picture header it makes, as
  several replace K1.10's headers of the same name. Comments only: the kernel built is the same,
  byte for byte.
- Releases carry `LICENSE` beside the kernel, and inside `THEMES.zip`.
