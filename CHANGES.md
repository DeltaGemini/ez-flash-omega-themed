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
