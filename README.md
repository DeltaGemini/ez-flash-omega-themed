# Starship Panels kernel for the EZ-Flash Omega

A restyled kernel (menu software) for the original **EZ-Flash Omega** GBA flash cart, using the
Starship Panels look from RetroManager and, later, reading game data that RetroManager writes to the
SD card.

It is a fork of the official EZ-Flash Omega kernel **K1.10**. It is **not** for the Omega
Definitive Edition, which uses a different kernel.

## Status

- Starship Panels artwork and colours on every screen (tried on the cart).
- **Covers:** the SD list sits beside a panel showing the selected game's box art, for GBA, GB,
  GBC and NES (tried on the cart).
- **Themes:** L+SELECT picks a theme from the card's `THEMES` folder: three after RetroManager's
  starship palettes, and Legend, a fantasy-adventure theme that browses as a carousel of covers.
  Not yet tried on the cart.
- Everything else is K1.10's, unchanged.

## Building

Needs devkitPro's `gba-dev` group (devkitARM and libgba).

```bash
./build.sh
```

This leaves `ezkernel.bin` in this folder. `./build.sh clean` removes the cached build.

The script builds in `~/.cache/starship-kernel-build` because devkitARM's Makefile can't cope with
the space in this project's path ("EZ Flash").

## Artwork

The screens are drawn by code, not by hand, so the look can be tuned and redrawn:

```bash
python3 tools/make_art.py   # draws art/*.png and source/theme_palette.h for the default theme
python3 tools/preview.py    # mocks up the screens with sample lists: preview/sheet.png
./build.sh                  # converts art/*.png to source/images/*.h and builds
```

- Colours, fonts and shapes come from the theme in `tools/themes.py`. `make_art.py` draws the
  pictures and writes the colours the kernel uses for text, selection bars and buttons into
  `source/theme_palette.h`, so the two always match. `art/` and `theme_palette.h` in the repo
  are the default theme, Starship Panels.
- Each picture's size is fixed by where the kernel draws it; `tools/png2h.py` refuses a PNG of the
  wrong size. `make_art.py`'s opening comment lists where the kernel draws text over each one.
- List icons use magenta (`#ff00ff`) as their see-through colour. Draw icons with hard edges, so
  no in-between colours appear around them.
- Any PNG in `art/` can also be replaced with a hand-drawn one of the same size.

Requires Pillow (`python-pillow`).

## Covers

With covers on (the default; **SELECT** in the SD list turns them on and off), the list keeps to
the left and the selected item's cover shows on the right, with its system and size on the panel
and its name, without the "(USA, Europe)"-style tags, underneath.

The kernel can't decode PNGs, so covers are converted ahead of time from the box art on the card:

```bash
python3 tools/make_covers.py /run/media/daryl/boot      # add --dry-run to see what it would do
```

For each folder of ROMs it writes one file, `<folder>/media/omega/pictures.pak`, holding for
every ROM whatever art it finds (next to the ROM, then in the folders above):

| Picture | From | Size | Used by |
| --- | --- | --- | --- |
| cover | `media/box2d/`, then `box2dfront/` | 100×100 | the cover panel |
| small cover | the same | 44×44 | a carousel's strip of covers |
| logo | `media/wheel/` | 160×60, magenta see-through | the middle of a carousel |

One file per folder because finding a file by name among hundreds of long names is slow on the
GBA: the kernel opens the pack once per folder and keeps its index, so a picture is a seek and a
read. The format is described at the top of `make_covers.py`. Run it again after adding games or
art; packs that are up to date are skipped. It lists the ROMs it found no box art for.
`--remove-old` deletes the separate `.cov`/`.cvs`/`.whl` files earlier versions wrote. Folders
named `media` are hidden from the GBA's browser.

This replaces K1.10's thumbnails (120×80 `.bmp` files in `/IMGS`, GBA only, found by game code).

## Themes

A theme is a whole kernel, so changing it means installing another kernel; the kernel can stage
one for you from the GBA:

1. Put Omega kernel files (`.bin`) in the card's `THEMES` folder.
2. In the SD list, press **L+SELECT**, pick a theme, and confirm with A.
3. Switch off, then hold **R** while switching on: the cart installs it.

The picker checks the file is an Omega kernel (size, "ezkernel" header and its check byte; the
Omega DE's kernel is refused), copies it to `/ezkernel.bin`, and keeps the old one as
`/ezkernel_prev.bin`. Any Omega kernel can be a theme, the DS Style ones included, but only
kernels from this project have the picker to switch back from the GBA.

Our three themes, after RetroManager's starship palettes (`tools/themes.py`):

| Theme | Look |
| --- | --- |
| Starship Panels | orange, lilac and periwinkle; round ends and elbows; Antonio |
| Starship Panels Blue | blues with amber highlights; round ends and elbows; Antonio |
| Starship Bridge 1960s | red, gold, blue and green; square; striped rule; Michroma |
| Legend | forest green and gold, serif lettering; **carousel**: the game's logo (or its name, large) in the middle, a strip of covers along the bottom; ←/→ move, ↑/↓ jump ten |

```bash
./build.sh themes                                     # themes/<Theme name>.bin
cp themes/*.bin /run/media/daryl/boot/THEMES/
```

To add one, add an entry to `tools/themes.py` (colour roles, styles and layouts are described
at its top). A carousel theme uses the small covers and logos in `make_covers.py`'s packs.

## Installing on the cart

1. Copy `ezkernel.bin` to the root of the SD card.
2. Hold **R** while switching the GBA on, and let the update finish.

To go back, do the same with an official `ezkernel.bin` from EZ-Flash (or a copy of the one you had
before). The update is run by the cart's own boot loader, not by the kernel (the kernel source has
no update code), so a kernel that fails to start should still be replaceable this way. That hasn't
been tested yet.

## Where things are

| Path | What it is |
| --- | --- |
| `source/ezkernel.c` | Main menu loop, file browser, starting games |
| `source/draw.c` | Drawing: `DrawPic`, text, colours |
| `source/images/*.h` | Screen artwork as raw 15-bit (RGB555) arrays, generated from `art/*.png` |
| `source/theme.h`, `theme_palette.h` | Theme colours (the palette is generated) and layout constants |
| `source/themes.c` | The theme picker |
| `source/carousel.c` | The carousel, for carousel themes |
| `art/`, `tools/` | Artwork PNGs, fonts, the themes, and the scripts that draw, preview and convert them |
| `source/setwindow.c` | Settings screen |
| `source/lang.c` | English and Chinese text |
| `source/goomba.h`, `jagoombacolor.h`, `pocketnes.h` | Built-in GB/GBC and NES emulators, as binary blobs |
| `source/newomega_top.bin` | Cart firmware v9, flashed by the kernel when the cart has an older one |

## Changes from the official K1.10 source

See [CHANGES.md](CHANGES.md).

## Licence and credits

- The EZ-Flash Omega kernel is © EZ-Flash and published under the Apache License 2.0
  ([LICENSE](LICENSE)). This fork is under the same licence.
- Antonio font © The Antonio Project Authors, and Michroma font © The Michroma Project Authors, both under the SIL
  Open Font License ([Antonio-OFL.txt](art/fonts/Antonio-OFL.txt), [Michroma-OFL.txt](art/fonts/Michroma-OFL.txt));
  Noto Serif © The Noto Project Authors, under the same licence ([NotoSerif-OFL.txt](art/fonts/NotoSerif-OFL.txt)).
- Legend is an original theme in a fantasy-adventure spirit; it uses no game's names, logos or art
  of its own. The covers and logos it shows are the ones on your card.
- FatFs by ChaN ([source/ff15](source/ff15)), under its own licence.
- The built-in emulators (Goomba, Jagoomba Color, PocketNES) belong to their authors and are included
  as the official kernel includes them.
- "Starship Panels" is RetroManager's name for this style of interface. This project isn't connected
  with or endorsed by EZ-Flash or any TV or film studio.

The official source is at <https://github.com/ez-flash/omega-kernel>. It's set up as the `upstream`
remote, and the starting point is tagged `upstream-k1.10`.
