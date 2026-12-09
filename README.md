# Starship Panels kernel for the EZ-Flash Omega

A restyled kernel (menu software) for the original **EZ-Flash Omega** GBA flash cart, using the
Starship Panels look from RetroManager and, later, reading game data that RetroManager writes to the
SD card.

It is a fork of the official EZ-Flash Omega kernel **K1.10**. It is **not** for the Omega
Definitive Edition, which uses a different kernel.

![The home screen: the GBA row selected, NOR above, GB/GBC and SYSTEM below](docs/screenshots/home-gba.png)

## Status

Everything below has been tried on an EZ-Flash Omega.

- **Home screen:** rows of covers, NOR, GBA, GB/GBC and SYSTEM, instead of folders.
- **Favourites:** SELECT puts any GBA, GB or GBC game on the card into the NOR row.
- **Users:** each with their own saves and save states, named on an on-screen keyboard.
- **Themes:** seven, picked on the GBA from the card's `THEMES` folder.
- **Covers** from the card's own box art, converted ahead of time on a computer.
- **Safer SD card access:** a failed read or write is reported instead of being taken for good
  data (K1.10 could write junk into the card's folders after one; see CHANGES.md).
- Everything else is K1.10's: the game menu, save types, cheats, NOR writing, settings.

## Screenshots

| | |
| --- | --- |
| ![NOR row: games in NOR, then favourites](docs/screenshots/home-nor.png) | ![GB/GBC row](docs/screenshots/home-gbgbc.png) |
| NOR row: the games in NOR, then favourites | GB/GBC row |
| ![SYSTEM row: Users, Recently played, Themes, Settings, Help, Files](docs/screenshots/home-system.png) | ![Starship Panels Blue](docs/screenshots/theme-panels-blue.png) |
| SYSTEM row | Starship Panels Blue |
| ![Starship Bridge 1960s](docs/screenshots/theme-bridge-1960s.png) | ![Legend](docs/screenshots/theme-legend.png) |
| Starship Bridge 1960s | Legend |
| ![Pocket](docs/screenshots/theme-pocket.png) | |
| Pocket | |

The screens are drawn by `tools/preview.py` from each theme's own art, font and colours, as the
kernel draws them (the GBA can't take screenshots); the games are made-up demo titles with
made-up covers, standing in for your own. On the cart the playing user's name also shows at the
header's left. The Zelda 40th Anniversary and Pokemon Generations themes aren't shown, as their
backdrops aren't ours (below).

## Quick start

1. **Back up your SD card's `/SYSTEM` folder** (your saves are in `/SYSTEM/SAVER` and
   `/SYSTEM/RTS`). This kernel keeps them where K1.10 does, but a copy costs nothing.
2. Download `ezkernel.bin` and `THEMES.zip` from the
   [latest release](https://github.com/DeltaGemini/ez-flash-omega-themed/releases/latest), or
   build them yourself ([Building](#building)).
3. Run `tools/make_covers.py` on the card from a computer, so the home screen has its rows and
   covers ([Covers](#covers)).
4. Copy `ezkernel.bin` to the card's root, and unzip `THEMES.zip` there (it holds a `THEMES`
   folder of theme `.bin` files).
5. Hold **R** while switching the GBA on ([Installing](#installing-on-the-cart)). The first time
   the home screen opens it asks for your name.

## Home screen

All seven themes open on a home screen instead of the folder list:

| Row | Holds |
| --- | --- |
| NOR | the games in the cart's NOR flash, then your favourites; free space in the header and as a bar in the label |
| GBA, GB/GBC (NES) | every game on the card for those systems, subfolders included, by title |
| SYSTEM | Users, Recently played, Themes, Settings, Help, Files (the folder browser) |

The home screen starts on the NOR row. The selected row is large (64×64 covers, the chosen one framed, its title underneath); the
others are strips of small covers. Rows run off the screen as you move. ↑/↓ change row, ←/→
move along it, L/R jump four, **A** opens the usual game menu, **START** opens Recently played,
**SELECT** adds or removes a favourite (below). In Files, **B** in the top folder comes back to
the home screen.

### Users

Each user has their own game saves, save backups and save states; favourites, Recently played
and each game's save type belong to the cart. The playing user's name is at the left of the
header.

- The first time the home screen opens, it asks for the first user's name.
- **SYSTEM → Users** lists them: **A** plays as that user, **SELECT** renames, **+ New user**
  makes one, **B** goes back. Users are deleted on a computer (below).
- Names are typed on the keyboard: the D-pad moves, **A** types, **B** deletes the last letter
  (and, with nothing typed, cancels), **SELECT** switches between capitals and small letters,
  **START** or **OK** finishes. Up to 12 letters, digits, spaces and `- _ & !`.

The first user's saves are where they always were, `/SYSTEM/SAVER/` and `/SYSTEM/RTS/`, so
nothing moves and an older kernel still finds them. Each other user is a folder,
`/SYSTEM/USERS/<name>/`, holding its own `SAVER` and `RTS`; deleting that folder deletes the
user. `/SYSTEM/users.txt` holds the first user's name and who is playing. A game's save is fixed
when it starts, so switching user can't send a save to the wrong folder.
Tried on the cart: naming the first user (whose saves were all still found), making a new user,
switching between users, renaming, and the keyboard.

### Favourites

Press **SELECT** on a game in the GBA or GB/GBC row to make it a favourite: it's added to the NOR
row, after the games in NOR, and its cover gets a tag in the top right corner (in its own row
too). **SELECT** on the game again, or on it in the NOR row, takes it off. Favourites are still
started from the SD card, not written to NOR (the kernel can't put GB/GBC games in NOR), so they
take no NOR space. They're kept in `/SYSTEM/SAVER/Favourites.txt`, one path a line, up to 32;
a favourite whose file has moved says "NOT ON THE CARD": add it again from its new place
and take the old one off.
Tried on the cart: they are saved and survive switching off. If the file can't be written or
read, the header says so ("NOT SAVED: ... ERROR n", "FAVOURITES: ERROR n", FatFs's error number).

The rows come from the card's library file (below), so run `make_covers.py` after adding or
removing games. Games are launched through K1.10's own code, by path, the way Recently played
launches them. (`source/home.c`)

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

The README's screenshots are drawn the same way, from a demo card of made-up games (after
`./build.sh themes`, which leaves each theme's art in the build cache):

```bash
python3 tools/make_demo_card.py /tmp/demo && python3 tools/make_covers.py /tmp/demo
B=~/.cache/starship-kernel-build/theme-legend/src
python3 tools/preview.py --art $B/art --palette $B/source/theme_palette.h --out /tmp/legend \
    --home /tmp/demo --nor "Sky Pirates.gba,Starfall Tactics.gba,Pixel Ranch.gbc"
```

Requires Pillow (`python-pillow`).

## Covers

With covers on (the default; **SELECT** in the SD list turns them on and off), the list keeps to
the left and the selected item's cover shows on the right, with its system and size on the panel
and its name, without the "(USA, Europe)"-style tags, underneath.

The kernel can't decode PNGs, so covers are converted ahead of time from the box art on the card:

```bash
python3 tools/make_covers.py /path/to/sdcard      # add --dry-run to see what it would do
```

It writes one file for the whole card, `/media/omega/library.pak`, holding the home screen's
rows (each game's path and its title without "(USA, Europe)"-style tags; a game in several
folders appears once) and, for every ROM, whatever art it finds next to the ROM or in the
folders above:

| Picture | From | Size | Used by |
| --- | --- | --- | --- |
| cover | `media/box2d/`, then `box2dfront/` | 100×100 | the cover panel (list themes) |
| small cover | the same | 44×44 | a carousel's strip |
| logo | `media/wheel/` | 160×60, magenta see-through | the middle of a carousel |
| home cover | `media/box2d/`, then `box2dfront/` | 64×64 | the home screen's selected row |
| strip cover | the same | 20×20 | the home screen's other rows |

One file because finding files by name among hundreds of long names is slow on the GBA: the
kernel opens it once and keeps its index, so a picture is a seek and a read. The format is
described at the top of `make_covers.py`. Run it again after adding games or art; it only
rewrites the file when something changed. It lists the ROMs it found no box art for. It checks the library it wrote is whole, and makes it again if
it finds one that's empty or cut short (as a card pulled out too soon leaves it). Eject the card
before taking it out.

Art the script can't read whole (empty or cut short, as a damaged card leaves it) is
skipped and listed. To take art from another place, such as a frontend's media folders on the
computer, give `--art` with the ROM types it's for; those folders are tried after the card's:

```bash
M=~/RetroArch/media      # a frontend's media folders, one per system
python3 tools/make_covers.py /path/to/sdcard --art gba="$M/Game Boy Advance" \
    --art gb,gbc="$M/Game Boy Color" --art gb,gbc="$M/Game Boy"
```

No computer to hand? `tools/library_from_list.py library.lst` makes `library.pak` again from
the list beside it (copied off the card with a phone, say), without covers: the games come
back with their titles in tiles. Put it back in `media/omega/` and run `make_covers.py` later.
`--remove-old` deletes picture files earlier versions wrote. Folders named `media` are hidden
from the GBA's browser.

This replaces K1.10's thumbnails (120×80 `.bmp` files in `/IMGS`, GBA only, found by game code).

## Themes

A theme is a whole kernel, so changing it means installing another kernel; the kernel can stage
one for you from the GBA:

1. Put Omega kernel files (`.bin`) in the card's `THEMES` folder.
2. On the home screen pick **SYSTEM → Themes** (or press **L+SELECT** in a folder list), pick a
   theme, and confirm with A.
3. Switch off, then hold **R** while switching on: the cart installs it.

The picker checks the file is an Omega kernel (size, "ezkernel" header and its check byte; the
Omega DE's kernel is refused), copies it to `/ezkernel.bin`, and keeps the old one as
`/ezkernel_prev.bin`. Any Omega kernel can be a theme, the DS Style ones included, but only
kernels from this project have the picker to switch back from the GBA.

Our themes (`tools/themes.py`), all with the home screen:

| Theme | Look |
| --- | --- |
| Starship Panels | orange, lilac and periwinkle; round ends and elbows; Antonio |
| Starship Panels Blue | blues with amber highlights; round ends and elbows; Antonio |
| Starship Bridge 1960s | red, gold, blue and green; square; striped rule; Michroma |
| Legend | forest green and gold; gold-trimmed boxes; Noto Serif |
| Pocket | a bright handheld-RPG look: light background, rounded outlined boxes, red, blue and yellow; the kernel's pixel font |
| Zelda 40th Anniversary | the Legend style over a gold-to-green triangle backdrop |
| Pokemon Generations | the Pocket style over a pixel-art panorama that pans slowly behind the home screen |

The last two use a **backdrop** (the `backdrop` setting in `tools/themes.py`): a picture behind
the home screen's rows, faded behind the list pages, and on the splash screen. Their pictures
aren't ours, so they live in `../official-art/` (beside this project, outside the repository) and
the kernels built from them are for your own cart only. `./build.sh themes` skips a theme whose
picture is missing. The home screen's backdrop is stored with 256 colours, a byte a pixel: the
1008-pixel-wide panorama adds about 145 KB, and the Pokemon kernel is 1.54 MB of the 2 MB the
cart's kernel area holds (the Omega manual's NOR layout).

Themes can also use the older layouts: `"list"` (the folder list with the cover panel) or
`"carousel"` (the selected game's logo in the middle and a strip of covers along the bottom,
`source/carousel.c`).

```bash
./build.sh themes                                     # themes/<Theme name>.bin
cp themes/*.bin /path/to/sdcard/THEMES/
```

To add one, add an entry to `tools/themes.py` (colour roles, styles and layouts are described
at its top). A carousel theme uses the small covers and logos in `make_covers.py`'s packs.

## Save backups

Each time a game starts, the kernel first copies its save to `/SYSTEM/SAVER/BACKUP/` as
`<save name>.1` (for example `Pokemon - Lazarus.sav.1`), moving the older copies up to `.2` ...
`.5` and dropping the oldest. It copies nothing when the save is blank (all `0xFF` or all `0x00`,
as a new save is) or the same as `.1`, so starting a game with an empty save, or several times
without playing, never pushes the good copies out. The new copy is written in full before the
old ones move, so a full card loses nothing. To restore one, copy it back to `/SYSTEM/SAVER/`
and rename it to end in `.sav` (`.esv` for Game Boy and NES games).

## Save states

With save states on (ADDON), saving a state freezes the game and fades the screen from dark back
to normal over 7 seconds. Switch off only once the game is moving again: the cart copies the
state to `/SYSTEM/RTS/<game>.rts` on the SD card in the background, and the game can't tell when
that has finished, so the 7 seconds are a safe margin rather than a check. Change
`SAVE_FADE_FRAMES` in `source/gba_rts_only.s` and `source/gba_rts_patch.s` (60 a second) to make
it longer or shorter. Tried on the cart: the fade shows and the state is kept.

Games in NOR get this code when they're written to NOR, so a game written by an older build
keeps the old one (a short freeze, no fade) until it's deleted from NOR and written again.
Games started from the SD card get it every time.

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
| `source/home.c` | The home screen, for home themes |
| `source/users.c` | Users: whose saves are used, the users screen and the keyboard |
| `source/pictures.c` | Reading the card's library file |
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
- Legend and Pocket are original themes in the spirit of fantasy-adventure and handheld-RPG games;
  they use no game's names, logos or art of their own. The covers and logos they show are the
  ones on your card.
- FatFs by ChaN ([source/ff15](source/ff15)), under its own licence.
- The built-in emulators (Goomba, Jagoomba Color, PocketNES) belong to their authors and are included
  as the official kernel includes them.
- "Starship Panels" is RetroManager's name for this style of interface. This project isn't connected
  with or endorsed by EZ-Flash or any TV or film studio.

The official source is at <https://github.com/ez-flash/omega-kernel>. It's set up as the `upstream`
remote, and the starting point is tagged `upstream-k1.10`.
