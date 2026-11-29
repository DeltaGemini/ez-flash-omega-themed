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
