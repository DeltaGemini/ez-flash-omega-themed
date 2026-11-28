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
