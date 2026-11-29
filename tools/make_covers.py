#!/usr/bin/env python3
"""Make the kernel's picture files on an SD card from the art already on it.

For every folder of ROMs (.gba .gb .gbc .nes) on the card, writes one file,
<folder>/media/omega/pictures.pak, holding for each ROM:
  a 100x100 cover    beside the list (list themes, covers on)
  a 44x44 cover      the carousel's strip (carousel themes)
  a 160x60 logo      the middle of the carousel; magenta is see-through
One file, read by position, because finding a file by name among hundreds of long names is
slow on the GBA: the kernel opens the pack once per folder and keeps its index.

Where art is looked for, first match wins:
  covers  <ROM's folder>/media/box2d/, then box2dfront/
  logos   <ROM's folder>/media/wheel/
  then the same in each folder above the ROM's. Art named exactly like the ROM wins; failing
  that, art whose name matches with the "(USA, Europe)"-style tags taken off both.

The pack (all numbers little-endian):
  b"RMPK", u16 version (1), u16 count
  count entries, sorted by hash: u32 hash, then u32 offsets of the cover, small cover and logo
    (0: none). hash is 32-bit FNV-1a of the ROM's file name, extension included, as the kernel
    sees it: in code page 936 (GBK), characters it can't hold as "?".
  the pictures, each b"RMCV", width and height (u16), then the pixels as 15-bit GBA colour
    (x1b5g5r5), row by row; fitted keeping their shape, covers on black, logos on magenta.

Writes only media/omega/pictures.pak files. A pack is remade only when a ROM or its art is
newer than it (or --force). --remove-old deletes the separate .cov, .cvs and .whl files that
earlier versions of this tool wrote into media/omega/ (nothing else).

Usage: tools/make_covers.py CARD_ROOT [--dry-run] [--force] [--remove-old]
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
PACK = "pictures.pak"
MAX_ENTRIES = 576            # what the kernel's index space holds (RC_INDEX in ezkernel.h)

# the pictures, in the order of an entry's offsets: art folders, size, see-through background
KINDS = [
    (("box2d", "box2dfront"), (100, 100), False),
    (("box2d", "box2dfront"), (44, 44), False),
    (("wheel",), (160, 60), True),
]


def fnv1a(data: bytes) -> int:
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def name_hash(filename: str) -> int:
    # the kernel keeps the first 99 bytes of a name (FM_FILE_FS.filename)
    return fnv1a(filename.encode("gbk", errors="replace")[:99])


def build_pack(entries):
    """entries: [(filename, [art path or None per kind])] -> the pack's bytes"""
    rows = sorted(((name_hash(f), arts) for f, arts in entries), key=lambda r: r[0])
    data = bytearray()
    base = 8 + 16 * len(rows)
    index = bytearray()
    for h, arts in rows:
        offs = []
        for art, (subdirs, size, keyed) in zip(arts, KINDS):
            if art is None:
                offs.append(0)
                continue
            offs.append(base + len(data))
            data += encode(art, size, keyed)
        index += struct.pack("<IIII", h, *offs)
    return b"RMPK" + struct.pack("<HH", 1, len(rows)) + bytes(index) + bytes(data)


def read_pack(path: Path):
    """{hash: [picture bytes or None per kind]}: for checking and previews"""
    d = path.read_bytes()
    assert d[:4] == b"RMPK", f"{path}: not a pack"
    n = struct.unpack_from("<H", d, 6)[0]
    out = {}
    for i in range(n):
        h, *offs = struct.unpack_from("<IIII", d, 8 + 16 * i)
        pics = []
        for off in offs:
            if not off:
                pics.append(None)
                continue
            w, hh = struct.unpack_from("<HH", d, off + 4)
            pics.append(d[off:off + 8 + w * hh * 2])
        out[h] = pics
    return out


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
    ap.add_argument("--force", action="store_true", help="remake packs that are up to date")
    ap.add_argument("--remove-old", action="store_true",
                    help="delete the separate .cov/.cvs/.whl files earlier versions wrote")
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

    folders = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part.lower() in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if p.is_file() and p.suffix.lower() in ROM_EXTS:
            folders.setdefault(p.parent, []).append(p)

    made = fresh = 0
    no_cover, no_logo, unreadable_names = [], [], []
    for folder, roms in folders.items():
        entries, newest = [], 0.0
        for rom in roms:
            try:  # the kernel sees names in code page 936 (GBK)
                rom.name.encode("gbk")
            except UnicodeEncodeError:
                unreadable_names.append(rom.relative_to(root))
            arts = [find_art(rom, subdirs) for subdirs, _, _ in KINDS]
            if arts[0] is None:
                no_cover.append(rom.relative_to(root))
            if arts[2] is None:
                no_logo.append(rom.relative_to(root))
            if any(arts):
                entries.append((rom.name, arts))
            newest = max([newest, rom.stat().st_mtime] + [x.stat().st_mtime for x in arts if x])
        hashes = [name_hash(f) for f, _ in entries]
        if len(set(hashes)) != len(hashes):
            sys.exit(f"{folder}: two ROM names give the same hash; rename one")
        if len(entries) > MAX_ENTRIES:
            sys.exit(f"{folder}: {len(entries)} ROMs with art; the kernel holds {MAX_ENTRIES} per folder")
        out = folder / "media" / "omega" / PACK
        if not entries:
            continue
        if out.exists() and not a.force and out.stat().st_mtime >= newest:
            fresh += 1
            continue
        if not a.dry_run:
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".tmp")
            tmp.write_bytes(build_pack(entries))
            tmp.replace(out)
        made += 1

    removed = 0
    if a.remove_old:
        for folder in folders:
            omega = folder / "media" / "omega"
            if omega.is_dir():
                for f in omega.iterdir():
                    if f.is_file() and f.suffix.lower() in (".cov", ".cvs", ".whl"):
                        if not a.dry_run:
                            f.unlink()
                        removed += 1

    verb = "would make" if a.dry_run else "made"
    total = sum(len(r) for r in folders.values())
    print(f"{total} ROMs in {len(folders)} folders: {verb} {made} packs, {fresh} up to date"
          + (f"; {'would remove' if a.dry_run else 'removed'} {removed} old picture files" if a.remove_old else ""))
    print(f"  without box art: {len(no_cover)}; without a logo: {len(no_logo)}")
    for m in no_cover:
        print(f"  no box art: {m}")
    for m in unreadable_names:
        print(f"  name has characters the kernel can't show (pictures may not load): {m}")


if __name__ == "__main__":
    main()
