# Starship Panels kernel for the EZ-Flash Omega

A restyled kernel (menu software) for the original **EZ-Flash Omega** GBA flash cart, using the
Starship Panels look from RetroManager and, later, reading game data that RetroManager writes to the
SD card.

It is a fork of the official EZ-Flash Omega kernel **K1.10**. It is **not** for the Omega
Definitive Edition, which uses a different kernel.

## Status

- Builds on Linux from the K1.10 source, with no changes to how it works yet.
- Not yet tried on the cart.

## Building

Needs devkitPro's `gba-dev` group (devkitARM and libgba).

```bash
./build.sh
```

This leaves `ezkernel.bin` in this folder. `./build.sh clean` removes the cached build.

The script builds in `~/.cache/starship-kernel-build` because devkitARM's Makefile can't cope with
the space in this project's path ("EZ Flash").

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
| `source/images/*.h` | Screen artwork as raw 15-bit (RGB555) arrays: 240×160 screens, `MENU` is 128×110 |
| `source/setwindow.c` | Settings screen |
| `source/lang.c` | English and Chinese text |
| `source/goomba.h`, `jagoombacolor.h`, `pocketnes.h` | Built-in GB/GBC and NES emulators, as binary blobs |
| `source/newomega_top.bin` | Cart firmware v9, flashed by the kernel when the cart has an older one |

## Changes from the official K1.10 source

See [CHANGES.md](CHANGES.md).

## Licence and credits

- The EZ-Flash Omega kernel is © EZ-Flash and published under the Apache License 2.0
  ([LICENSE](LICENSE)). This fork is under the same licence.
- FatFs by ChaN ([source/ff15](source/ff15)), under its own licence.
- The built-in emulators (Goomba, Jagoomba Color, PocketNES) belong to their authors and are included
  as the official kernel includes them.
- "Starship Panels" is RetroManager's name for this style of interface. This project isn't connected
  with or endorsed by EZ-Flash or any TV or film studio.

The official source is at <https://github.com/ez-flash/omega-kernel>. It's set up as the `upstream`
remote, and the starting point is tagged `upstream-k1.10`.
