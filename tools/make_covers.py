#!/usr/bin/env python3
"""Make the kernel's cover files on an SD card from the box art already on it.

For every ROM (.gba .gb .gbc .nes) on the card, finds its cover and writes
<ROM's folder>/media/omega/<ROM name>.cov, which the kernel shows beside the list.

Where covers are looked for, first match wins:
  <ROM's folder>/media/box2d/ then box2dfront/, then the same in each folder above it.
  A cover named exactly like the ROM wins; failing that, one whose name matches with the
  "(USA, Europe)"-style tags taken off both.

A .cov file: b"RMCV", width and height (u16 little-endian, 100 x 100), then the pixels as
15-bit GBA colour (x1b5g5r5, little-endian), row by row. The cover is fitted into 100x100
on black, keeping its shape.

Only adds files under media/omega/; never changes or deletes anything else. Covers already
made are skipped unless the box art is newer (or --force).

Usage: tools/make_covers.py CARD_ROOT [--dry-run] [--force]
"""
import argparse
import re
import struct
import sys
from pathlib import Path

from PIL import Image

SIZE = 100
ROM_EXTS = {".gba", ".gb", ".gbc", ".nes"}
ART_EXTS = (".png", ".jpg", ".jpeg")
ART_DIRS = ("box2d", "box2dfront")
SKIP_DIRS = {"media", "system", "themes", "system volume information"}


def strip_tags(name: str) -> str:
    return re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", name).strip().lower()


class ArtIndex:
    """The box art in one media folder, by exact name and by name without tags."""

    def __init__(self, folder: Path):
        self.exact, self.loose = {}, {}
        for sub in ART_DIRS:  # earlier folders win
            d = folder / sub
            if not d.is_dir():
                continue
            for p in sorted(d.iterdir()):
                if p.suffix.lower() in ART_EXTS and p.is_file():
                    self.exact.setdefault(p.stem, p)
                    self.loose.setdefault(strip_tags(p.stem), p)

    def find(self, stem):
        return self.exact.get(stem) or self.loose.get(strip_tags(stem))


def to_cov(src: Path) -> bytes:
    im = Image.open(src)
    im = im.convert("RGBA")
    im.thumbnail((SIZE, SIZE), Image.LANCZOS)
    canvas = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
    canvas.paste(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2), im)
    raw = canvas.tobytes()
    out = bytearray(b"RMCV" + struct.pack("<HH", SIZE, SIZE))
    q = lambda v: (v * 31 + 127) // 255
    for i in range(0, len(raw), 3):
        v = q(raw[i]) | (q(raw[i + 1]) << 5) | (q(raw[i + 2]) << 10)
        out += struct.pack("<H", v)
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("card", type=Path, help="the SD card's root folder")
    ap.add_argument("--dry-run", action="store_true", help="report what would be made, write nothing")
    ap.add_argument("--force", action="store_true", help="remake covers that are already there")
    a = ap.parse_args()
    root = a.card.resolve()
    if not root.is_dir():
        sys.exit(f"{root}: not a folder")

    indexes = {}

    def index_for(folder):
        if folder not in indexes:
            indexes[folder] = ArtIndex(folder / "media")
        return indexes[folder]

    made = fresh = 0
    missing, unreadable_names = [], []
    roms = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part.lower() in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if p.is_file() and p.suffix.lower() in ROM_EXTS:
            roms.append(p)

    for rom in roms:
        art = None
        folder = rom.parent
        while True:
            art = index_for(folder).find(rom.stem)
            if art or folder == root:
                break
            folder = folder.parent
        if not art:
            missing.append(rom.relative_to(root))
            continue
        try:  # the kernel sees names in code page 936 (GBK); others can't be opened by name
            rom.stem.encode("gbk")
        except UnicodeEncodeError:
            unreadable_names.append(rom.relative_to(root))
        out = rom.parent / "media" / "omega" / f"{rom.stem}.cov"
        if out.exists() and not a.force and out.stat().st_mtime >= art.stat().st_mtime:
            fresh += 1
            continue
        if not a.dry_run:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(to_cov(art))
        made += 1

    verb = "would make" if a.dry_run else "made"
    print(f"{len(roms)} ROMs: {verb} {made} covers, {fresh} already up to date, {len(missing)} without box art")
    for m in missing:
        print(f"  no box art: {m}")
    for m in unreadable_names:
        print(f"  name has characters the kernel can't show (cover may not load): {m}")


if __name__ == "__main__":
    main()
