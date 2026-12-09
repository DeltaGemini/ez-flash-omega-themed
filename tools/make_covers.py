#!/usr/bin/env python3
"""Make the kernel's game library file on an SD card from the ROMs and art already on it.

Writes one file, /media/omega/library.pak, for the whole card. It holds:
  pictures for every ROM (.gba .gb .gbc .nes), from whatever art it has:
    a 100x100 cover   beside the list (list themes, covers on)
    a 44x44 cover     the carousel's strip (carousel themes)
    a 160x60 logo     the middle of the carousel; magenta is see-through
    a 64x64 cover     the home screen's selected row
    a 20x20 cover     the home screen's other rows
  the home screen's rows: GBA, GB/GBC and NES (only rows that have games), each game with
    its path on the card and its title (the file name without "(USA, Europe)"-style tags),
    in title order. A game in more than one folder appears once, from its system's own folder.
One file, read by position, because finding files by name among hundreds of long names is
slow on the GBA: the kernel opens it once and keeps its index.

Where art is looked for, first match wins:
  covers  <ROM's folder>/media/box2d/, then box2dfront/
  logos   <ROM's folder>/media/wheel/
  then the same in each folder above the ROM's, then in each --art folder given for the ROM's
  file type, in order. Art named exactly like the ROM wins; failing that, art whose name matches
  with the tags taken off both. A picture that can't be read whole (empty or cut short, as a
  damaged card leaves them) is skipped and listed, so the next place is tried.

The file (all numbers little-endian; names and paths in code page 936, GBK, as the kernel
sees them, characters it can't hold as "?"):
  b"RMLB", u16 version (2), u16 pictures, u16 rows, u16 games, u32 0
  pictures x 24 bytes, sorted by hash: u32 hash, u32 offsets of the 100x100 cover, 44x44
    cover, logo, 64x64 cover and 20x20 cover (0: none). hash: 32-bit FNV-1a of the ROM's file
    name, extension included, first 99 bytes (what the kernel keeps).
  rows x 16 bytes: char label[8] (NUL-padded), u16 first game, u16 games, u32 0
  games x 12 bytes: u32 hash (as above), u32 offset of its path, u32 offset of its title
  NUL-terminated strings, then the pictures: each b"RMCV", width and height (u16), then the
    pixels as 15-bit GBA colour (x1b5g5r5), row by row; fitted keeping their shape, covers on
    black, logos on magenta.

Writes only /media/omega/library.pak (and library.lst beside it: what it was made from), and
only when that changed: ROMs added or removed, or art added, removed or replaced (or --force).
Art is compared by name, size and date, not by "newer than the library": copied files often
keep their old dates. --remove-old deletes picture files earlier versions wrote
into media/omega/ folders (.cov, .cvs, .whl and per-folder pictures.pak), nothing else.

Usage: tools/make_covers.py CARD_ROOT [--art EXTS=MEDIA_FOLDER ...] [--dry-run] [--force] [--remove-old]
  --art gba="/path/media/Game Boy Advance" looks in that folder's box2d/, box2dfront/ and
  wheel/ for .gba ROMs' art; --art gb,gbc=FOLDER for several types.
"""
import argparse
import os
import re
import struct
import sys
from pathlib import Path

from PIL import Image

ROM_EXTS = {".gba", ".gb", ".gbc", ".nes"}
ART_EXTS = (".png", ".jpg", ".jpeg")
SKIP_DIRS = {"media", "system", "themes", "system volume information"}
KEY_555 = 31 | (31 << 10)  # magenta: see-through in logos
LIBRARY = Path("media") / "omega" / "library.pak"
MAX_PICTURES = 512           # what the kernel's index space holds (RC_INDEX in ezkernel.h)
MAX_GAMES = 512
MAX_PATH = 250               # the kernel's path buffer is 256 bytes

COVERS, LOGOS = ("box2d", "box2dfront"), ("wheel",)
# the pictures, in the order of an entry's offsets: art folders, size, see-through background
KINDS = [
    (COVERS, (100, 100), False),
    (COVERS, (44, 44), False),
    (LOGOS, (160, 60), True),
    (COVERS, (64, 64), False),
    (COVERS, (20, 20), False),
]
# home rows: label, extensions, the folder name a game "belongs" in
ROWS = [("GBA", {".gba"}, "gba"), ("GB/GBC", {".gb", ".gbc"}, ("gb", "gbc")), ("NES", {".nes"}, "nes")]


def fnv1a(data: bytes) -> int:
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def gbk(s: str) -> bytes:
    return s.encode("gbk", errors="replace")


def name_hash(filename: str) -> int:
    return fnv1a(gbk(filename)[:99])


def strip_tags(name: str) -> str:
    return re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", name).strip()


def title_of(rom: Path) -> str:
    return strip_tags(rom.stem) or rom.stem


BROKEN = {}  # art path -> why it can't be read; each file is checked once


def readable(p: Path) -> bool:
    if p not in BROKEN:
        try:
            with Image.open(p) as im:
                im.load()
            BROKEN[p] = None
        except Exception as e:  # PIL raises many kinds for a cut-short file
            BROKEN[p] = f"{p.stat().st_size} bytes, {type(e).__name__}"
    return BROKEN[p] is None


class ArtIndex:
    """The readable art in some folders of one media folder, by exact name and by name
    without tags."""

    def __init__(self, media: Path, subdirs):
        self.exact, self.loose = {}, {}
        for sub in subdirs:  # earlier folders win
            d = media / sub
            if not d.is_dir():
                continue
            for p in sorted(d.iterdir()):
                if p.suffix.lower() in ART_EXTS and p.is_file() and readable(p):
                    self.exact.setdefault(p.stem, p)
                    self.loose.setdefault(strip_tags(p.stem).lower(), p)

    def find(self, stem):
        return self.exact.get(stem) or self.loose.get(strip_tags(stem).lower())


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


def library_ok(path):
    """Whether path holds a whole library: its header, and as many bytes as its index
    promises. A card pulled out before the computer finished writing can leave it empty."""
    try:
        with open(path, "rb") as f:
            head = f.read(16)
            size = os.fstat(f.fileno()).st_size
    except OSError:
        return False
    if len(head) < 16 or head[:4] != b"RMLB" or struct.unpack_from("<H", head, 4)[0] != 2:
        return False
    pics, nrows, games = struct.unpack_from("<HHH", head, 6)
    return size >= 16 + 24 * pics + 16 * nrows + 12 * games


def write_synced(path, data):
    with open(path, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def build_library(pictures, rows):
    """pictures: {hash: [art path or None per kind]}; rows: [(label, [(hash, path, title)])]"""
    games = [g for _, gs in rows for g in gs]
    pic_rows = sorted(pictures.items())
    head = 16
    index_size = 24 * len(pic_rows) + 16 * len(rows) + 12 * len(games)
    strings = bytearray()

    def string(s):
        off = head + index_size + len(strings)
        strings.extend(gbk(s) + b"\0")
        return off

    game_bytes = bytearray()
    row_bytes = bytearray()
    first = 0
    for label, gs in rows:
        row_bytes += gbk(label)[:7].ljust(8, b"\0") + struct.pack("<HHI", first, len(gs), 0)
        for h, path, title in gs:
            game_bytes += struct.pack("<III", h, string(path), string(title))
        first += len(gs)
    while len(strings) % 4:
        strings.append(0)
    data = bytearray()
    base = head + index_size + len(strings)
    pic_index = bytearray()
    for h, arts in pic_rows:
        offs = []
        for art, (_, size, keyed) in zip(arts, KINDS):
            if art is None:
                offs.append(0)
                continue
            offs.append(base + len(data))
            data += encode(art, size, keyed)
        pic_index += struct.pack("<IIIIII", h, *offs)
    header = b"RMLB" + struct.pack("<HHHHI", 2, len(pic_rows), len(rows), len(games), 0)
    return header + bytes(pic_index) + bytes(row_bytes) + bytes(game_bytes) + bytes(strings) + bytes(data)


def read_library(path: Path):
    """(pictures {hash: [bytes or None per kind]}, rows [(label, [(hash, path, title)])])"""
    d = path.read_bytes()
    assert d[:4] == b"RMLB", f"{path}: not a library file"
    _, npic, nrow, ngame, _ = struct.unpack_from("<HHHHI", d, 4)
    cstr = lambda off: d[off:d.index(b"\0", off)].decode("gbk", errors="replace")
    pics = {}
    p = 16
    for _ in range(npic):
        h, *offs = struct.unpack_from("<IIIIII", d, p)
        p += 24
        pics[h] = [d[o:o + 8 + struct.unpack_from("<H", d, o + 4)[0] * struct.unpack_from("<H", d, o + 6)[0] * 2]
                   if o else None for o in offs]
    rows_raw = []
    for _ in range(nrow):
        label = d[p:p + 8].rstrip(b"\0").decode("gbk")
        first, count = struct.unpack_from("<HH", d, p + 8)
        rows_raw.append((label, first, count))
        p += 16
    games = []
    for _ in range(ngame):
        h, po, to = struct.unpack_from("<III", d, p)
        games.append((h, cstr(po), cstr(to)))
        p += 12
    return pics, [(label, games[f:f + c]) for label, f, c in rows_raw]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("card", type=Path, help="the SD card's root folder")
    ap.add_argument("--dry-run", action="store_true", help="report what would be made, write nothing")
    ap.add_argument("--force", action="store_true", help="remake the library even if up to date")
    ap.add_argument("--remove-old", action="store_true",
                    help="delete picture files earlier versions wrote into media/omega folders")
    ap.add_argument("--art", action="append", default=[], metavar="EXTS=FOLDER",
                    help="more art: a media folder (holding box2d/, wheel/) for these ROM types")
    a = ap.parse_args()
    extra = []  # (extensions, ArtIndex per kind)
    for spec in a.art:
        exts, sep, folder = spec.partition("=")
        folder = Path(folder).expanduser()
        if not sep or not folder.is_dir():
            sys.exit(f"--art {spec}: expected EXTS=FOLDER, an existing folder")
        extra.append(({"." + e.strip().lstrip(".").lower() for e in exts.split(",")}, folder))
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
            if art:
                return art
            if folder == root:
                break
            folder = folder.parent
        for exts, media in extra:
            if rom.suffix.lower() in exts:
                key = (media, subdirs)
                if key not in indexes:
                    indexes[key] = ArtIndex(media, subdirs)
                art = indexes[key].find(rom.stem)
                if art:
                    return art
        return None

    roms = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part.lower() in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if p.is_file() and p.suffix.lower() in ROM_EXTS:
            roms.append(p)

    pictures = {}
    no_cover, no_logo, problems = [], [], []
    rows = []
    for label, exts, home in ROWS:
        chosen = {}
        for rom in roms:
            if rom.suffix.lower() not in exts:
                continue
            rel = rom.relative_to(root)
            path = "/" + rel.as_posix()
            try:
                rom.name.encode("gbk")
            except UnicodeEncodeError:
                problems.append(f"name has characters the kernel can't show: {rel}")
            if len(gbk(path)) > MAX_PATH:
                problems.append(f"path too long for the kernel, left out: {rel}")
                continue
            title = title_of(rom)
            own = rel.parts[0].lower() in ((home,) if isinstance(home, str) else home)
            key = title.lower()
            if key in chosen and not (own and not chosen[key][3]):
                continue              # already have it (from its own folder, or first found)
            chosen[key] = (name_hash(rom.name), path, title, own, rom)
        games = sorted(chosen.values(), key=lambda g: g[2].lower())
        for h, path, title, own, rom in games:
            if h not in pictures:
                arts = [find_art(rom, subdirs) for subdirs, _, _ in KINDS]
                pictures[h] = arts
                if arts[0] is None:
                    no_cover.append(rom.relative_to(root))
                if arts[2] is None:
                    no_logo.append(rom.relative_to(root))
        if games:
            rows.append((label, [(h, path, title) for h, path, title, _, _ in games]))
    pictures = {h: arts for h, arts in pictures.items() if any(arts)}
    ngames = sum(len(g) for _, g in rows)
    if len(pictures) > MAX_PICTURES or ngames > MAX_GAMES:
        sys.exit(f"{ngames} games, {len(pictures)} with art: the kernel holds {MAX_GAMES} and {MAX_PICTURES}")

    out = root / LIBRARY
    manifest = out.with_suffix(".lst")        # what the library was made from, to notice changes

    def art_note(h):
        notes = []
        for x in pictures.get(h, [None] * len(KINDS)):
            if x is None:
                notes.append("-")
            else:
                st = x.stat()
                name = x.relative_to(root).as_posix() if x.is_relative_to(root) else x.as_posix()
                notes.append(f"{name}:{st.st_size}:{int(st.st_mtime)}")
        return "|".join(notes)

    listing = "\n".join(f"{label}\t{p}\t{art_note(h)}" for label, gs in rows for h, p, _ in gs)
    current = library_ok(out) and manifest.exists() and manifest.read_text(errors="replace") == listing
    if out.exists() and not library_ok(out):
        print(f"{out} is empty or cut short: making it again")
    made = False
    if a.force or not current:
        if not a.dry_run:
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".tmp")
            write_synced(tmp, build_library(pictures, rows))
            tmp.replace(out)
            write_synced(manifest, listing.encode())
            os.sync()                          # the rename too, before the card comes out
            if not library_ok(out):
                sys.exit(f"{out} didn't come out whole: is the card full?")
        made = True

    removed = 0
    if a.remove_old:
        for omega in root.rglob("omega"):
            if omega.is_dir() and omega.parent.name.lower() == "media":
                for f in omega.iterdir():
                    if f.is_file() and (f.suffix.lower() in (".cov", ".cvs", ".whl") or f.name == "pictures.pak"):
                        if not a.dry_run:
                            f.unlink()
                        removed += 1

    verb = ("would make" if a.dry_run else "made") if made else "up to date:"
    print(f"{len(roms)} ROMs -> {ngames} games in rows "
          + ", ".join(f"{label} {len(g)}" for label, g in rows)
          + f"; {verb} {LIBRARY}"
          + (f"; {'would remove' if a.dry_run else 'removed'} {removed} old picture files" if a.remove_old else ""))
    print(f"  without box art: {len(no_cover)}; without a logo: {len(no_logo)}")
    for m in no_cover:
        print(f"  no box art: {m}")
    for m in problems:
        print(f"  {m}")
    broken = sorted(p for p, why in BROKEN.items() if why)
    if broken:
        print(f"  unreadable pictures, skipped: {len(broken)}")
        for p in broken:
            name = p.relative_to(root).as_posix() if p.is_relative_to(root) else p.as_posix()
            print(f"  unreadable: {name} ({BROKEN[p]})")


if __name__ == "__main__":
    main()
