#!/usr/bin/env python3
"""Make the kernel's picture files on an SD card from the art already on it.

For every ROM (.gba .gb .gbc .nes) on the card, writes into <ROM's folder>/media/omega/:
  <ROM name>.cov   100x100 cover, beside the list (Starship themes, covers on)
  <ROM name>.cvs   44x44 cover, the carousel's strip (carousel themes)
  <ROM name>.whl   160x60 wheel logo, the middle of the carousel; magenta is see-through

Where art is looked for, first match wins:
  covers  <ROM's folder>/media/box2d/, then box2dfront/
  logos   <ROM's folder>/media/wheel/
  then the same in each folder above the ROM's. Art named exactly like the ROM wins; failing
  that, art whose name matches with the "(USA, Europe)"-style tags taken off both.

Each file: b"RMCV", width and height (u16 little-endian), then the pixels as 15-bit GBA
colour (x1b5g5r5, little-endian), row by row. Pictures are fitted in keeping their shape:
covers on black, logos on see-through magenta (#ff00ff, ICON_KEY in theme.h).

Only adds files under media/omega/; never changes or deletes anything else. Files already
made are skipped unless their art is newer (or --force).

Usage: tools/make_covers.py CARD_ROOT [--dry-run] [--force]
"""
import argparse
import re
import struct
import sys
from pathlib import Path

from PIL import Image

ROM_EXTS = {".gba", ".gb", ".gbc", ".nes"}
ART_EXTS = (".png", ".jpg", ".jpeg")
SKIP_DIRS = {"media", "system", "themes", "system volume information"}
KEY_555 = 31 | (31 << 10)  # magenta: see-through in logos

# what to make: suffix, art folders, size, see-through background
OUTPUTS = [
    (".cov", ("box2d", "box2dfront"), (100, 100), False),
    (".cvs", ("box2d", "box2dfront"), (44, 44), False),
    (".whl", ("wheel",), (160, 60), True),
]


def strip_tags(name: str) -> str:
    return re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", name).strip().lower()


class ArtIndex:
    """The art in some folders of one media folder, by exact name and by name without tags."""

    def __init__(self, media: Path, subdirs):
        self.exact, self.loose = {}, {}
        for sub in subdirs:  # earlier folders win
            d = media / sub
            if not d.is_dir():
                continue
            for p in sorted(d.iterdir()):
                if p.suffix.lower() in ART_EXTS and p.is_file():
                    self.exact.setdefault(p.stem, p)
                    self.loose.setdefault(strip_tags(p.stem), p)

    def find(self, stem):
        return self.exact.get(stem) or self.loose.get(strip_tags(stem))


def q(v):
    return (v * 31 + 127) // 255


def encode(src: Path, size, keyed) -> bytes:
    w, h = size
    im = Image.open(src).convert("RGBA")
    im.thumbnail((w, h), Image.LANCZOS)
    x0, y0 = (w - im.width) // 2, (h - im.height) // 2
    out = bytearray(b"RMCV" + struct.pack("<HH", w, h))
    if not keyed:
        canvas = Image.new("RGB", (w, h), (0, 0, 0))
        canvas.paste(im, (x0, y0), im)
        raw = canvas.tobytes()
        for i in range(0, len(raw), 3):
            out += struct.pack("<H", q(raw[i]) | (q(raw[i + 1]) << 5) | (q(raw[i + 2]) << 10))
        return bytes(out)
    # logos: a pixel is drawn (at full strength) or see-through, so cut at half alpha
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.paste(im, (x0, y0))
    raw = canvas.tobytes()
    for i in range(0, len(raw), 4):
        if raw[i + 3] < 128:
            v = KEY_555
        else:
            v = q(raw[i]) | (q(raw[i + 1]) << 5) | (q(raw[i + 2]) << 10)
            if v == KEY_555:
                v -= 1  # a real magenta pixel: nudge it so it isn't see-through
        out += struct.pack("<H", v)
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("card", type=Path, help="the SD card's root folder")
    ap.add_argument("--dry-run", action="store_true", help="report what would be made, write nothing")
    ap.add_argument("--force", action="store_true", help="remake files that are already there")
    a = ap.parse_args()
    root = a.card.resolve()
    if not root.is_dir():
        sys.exit(f"{root}: not a folder")

    indexes = {}

    def find_art(rom, subdirs):
        folder = rom.parent
        while True:
            key = (folder, subdirs)
            if key not in indexes:
                indexes[key] = ArtIndex(folder / "media", subdirs)
            art = indexes[key].find(rom.stem)
            if art or folder == root:
                return art
            folder = folder.parent

    roms = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part.lower() in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if p.is_file() and p.suffix.lower() in ROM_EXTS:
            roms.append(p)

    made = {s: 0 for s, *_ in OUTPUTS}
    fresh = 0
    missing = {s: [] for s, *_ in OUTPUTS}
    unreadable_names = []
    for rom in roms:
        try:  # the kernel sees names in code page 936 (GBK); others can't be opened by name
            rom.stem.encode("gbk")
        except UnicodeEncodeError:
            unreadable_names.append(rom.relative_to(root))
        for suffix, subdirs, size, keyed in OUTPUTS:
            art = find_art(rom, subdirs)
            if not art:
                missing[suffix].append(rom.relative_to(root))
                continue
            out = rom.parent / "media" / "omega" / f"{rom.stem}{suffix}"
            if out.exists() and not a.force and out.stat().st_mtime >= art.stat().st_mtime:
                fresh += 1
                continue
            if not a.dry_run:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(encode(art, size, keyed))
            made[suffix] += 1

    verb = "would make" if a.dry_run else "made"
    print(f"{len(roms)} ROMs: {verb} {made['.cov']} covers, {made['.cvs']} small covers, "
          f"{made['.whl']} logos; {fresh} files already up to date")
    print(f"  without box art: {len(missing['.cov'])}; without a logo: {len(missing['.whl'])}")
    for m in missing[".cov"]:
        print(f"  no box art: {m}")
    for m in unreadable_names:
        print(f"  name has characters the kernel can't show (pictures may not load): {m}")


if __name__ == "__main__":
    main()
