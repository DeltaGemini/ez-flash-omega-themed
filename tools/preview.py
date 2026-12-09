#!/usr/bin/env python3
"""Mock up the kernel's screens from art/*.png, for checking the look without a cart.

Draws sample lists, the selection bar, the popup menu and so on where the kernel draws
them, with the kernel's own 6x12 font (source/asc126.h) and the colours in source/theme.h.
Writes preview/*.png at 1x and preview/sheet.png (all screens at 2x).

It is an approximation of what the kernel draws, not an emulator.
With covers on, the SD list is shown beside a cover panel. Pass .cov files (made by
tools/make_covers.py) to see real covers there; without them the no-cover picture shows.

For carousel themes, --carousel FOLDER (a ROM folder on the card, made by make_covers.py)
draws the carousel with that folder's ROMs, logos and small covers.

Usage: tools/preview.py [--art DIR --palette FILE --out DIR] [--carousel FOLDER]
                         [--home CARD [--nor "A.gba,B.gba"]] [cover.cov ...]
       (another theme: draw it with make_art.py --art/--header first)
"""
import struct
import sys
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
def _opt(name, default):
    if name in sys.argv:
        i = sys.argv.index(name)
        v = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return Path(v)
    return default


ART = _opt("--art", ROOT / "art")
PALETTE = _opt("--palette", ROOT / "source" / "theme_palette.h")
OUT = _opt("--out", ROOT / "preview")
CAROUSEL = _opt("--carousel", None)
HOME = _opt("--home", None)       # a card's root: the home screen from its library.pak
NOR = None                        # --nor "A.gba,B.gba": the NOR row's games (the PC can't read NOR)
if "--nor" in sys.argv:
    _i = sys.argv.index("--nor")
    NOR = [n for n in sys.argv[_i + 1].split(",") if n]
    del sys.argv[_i:_i + 2]


def theme():
    t = (ROOT / "source" / "theme.h").read_text() + PALETTE.read_text()
    cols = {}
    for name, r, g, b in re.findall(r"#define\s+(\w+)\s+RGB\(\s*(\d+),\s*(\d+),\s*(\d+)\)", t):
        cols[name] = tuple((int(v) * 255 + 15) // 31 for v in (r, g, b))
    return cols


C = theme()
TEXT, SEL_BG, SEL_TEXT = C["SP_TEXT"], C["SP_PRIMARY"], C["SP_BLACK"]
NOR_BG, MENU_BTN, KEY = C["SP_FRAME1"], C["SP_DEEP"], C["ICON_KEY"]

_t = (ROOT / "source" / "asc126.h").read_text(encoding="latin-1")
FONT = bytes(int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", _t[_t.index("{"):]))


def text(im, s, x, y, col):
    px = im.load()
    for ch in s:
        o = ord(ch) * 12
        for row in range(12):
            bits = FONT[o + row]
            for bit in range(8):
                if bits & (0x80 >> bit):
                    xx, yy = x + bit, y + row
                    if 0 <= xx < im.width and 0 <= yy < im.height:
                        px[xx, yy] = col
        x += 6


def rect(im, x, y, w, h, col):
    im.paste(col, (x, y, x + w, y + h))


def icon(im, pic, idx, x, y):
    src = Image.open(ART / f"{pic}.png").convert("RGB").crop((0, idx * 14, 16, idx * 14 + 14))
    px, sp = im.load(), src.load()
    for yy in range(14):
        for xx in range(16):
            # compare after the 5-bit rounding the kernel sees
            c = sp[xx, yy]
            if tuple(v >> 3 for v in c) != tuple(v >> 3 for v in KEY):
                px[x + xx, y + yy] = c


def art(name):
    return Image.open(ART / f"{name}.png").convert("RGB")


SD_ROWS = [("dir", "Hacks", "DIR"), ("dir", "Homebrew", "DIR"), ("gba", "Advance Wars.gba", "8M"),
           ("gba", "Golden Sun.gba", "8M"), ("gb", "Links Awakening DX.gbc", "1M"),
           ("gba", "Metroid Fusion.gba", "8M"), ("nes", "Super Mario Bros 3.nes", "384K"),
           ("gba", "Minish Cap.gba", "16M"), ("other", "readme.txt", "2K"), ("gba", "Tactics Ogre.gba", "16M")]


def list_screen(bg, rows, select, sel_bg, count, nor=False):
    im = art(bg)
    text(im, count, 185, 3, TEXT)
    for i, (kind, name, size) in enumerate(rows):
        y = 20 + i * 14
        if i == select:
            rect(im, 17, y, 240 - 17, 13, sel_bg)
        if nor:
            icon(im, "nor_icon", 0, 0, y)
        elif kind == "dir":
            icon(im, "icons", 0, 0, y)
        elif kind == "gba":
            icon(im, "icons", 1, 0, y)
        elif kind == "other":
            icon(im, "icons", 2, 0, y)
        else:
            icon(im, "icon_GB" if kind == "gb" else "icon_FC", 0, 0, y)
        col = SEL_TEXT if i == select else TEXT
        text(im, name[:32], 17, y, col)
        text(im, size, 221 if size == "DIR" else 208, y, col)
    return im


def with_menu(im):
    im.paste(art("MENU"), (56, 25))
    items = ["Clean boot", "Boot with addon", "Save type", "Write to NOR", "Cheats"]
    for i, s in enumerate(items):
        text(im, s, 60, 30 + i * 14, C["SP_HIGHLIGHT"] if i == 0 else TEXT)
    rect(im, 60, 117, 55, 14, MENU_BTN)
    rect(im, 125, 117, 55, 14, MENU_BTN)
    text(im, "  OK", 60, 118, TEXT)
    text(im, "CANCEL", 125, 118, TEXT)
    return im


def read_cov(path):
    d = Path(path).read_bytes()
    assert d[:4] == b"RMCV", f"{path}: not a cover file"
    w, h = struct.unpack_from("<HH", d, 4)
    im = Image.new("RGB", (w, h))
    px = im.load()
    for i in range(w * h):
        v = struct.unpack_from("<H", d, 8 + i * 2)[0]
        px[i % w, i // w] = tuple(((v >> s) & 31) * 255 // 31 for s in (0, 5, 10))
    return im, Path(path).stem


def covers_screen(rows, select, cover=None, title=None, label="GBA", size="8M", folder=False):
    """What the kernel draws with covers on (Show_ICON_filename + Show_cover_panel)."""
    im = art("SD")
    text(im, "[%03d/124]" % (select + 1), 185, 3, TEXT)
    for i, (kind, name, _) in enumerate(rows):
        y = 20 + i * 14
        if i == select:
            rect(im, 17, y, 18 * 6 + 1, 13, SEL_BG)
        icon(im, "icons", {"dir": 0, "gba": 1}.get(kind, 2), 0, y) if kind in ("dir", "gba", "other") \
            else icon(im, "icon_GB" if kind == "gb" else "icon_FC", 0, y)
        text(im, name[:18], 17, y, SEL_TEXT if i == select else TEXT)
    # Show_cover_frame
    im.paste(art("COVERPANEL"), (128, 20))
    rect(im, 128, 63, 6, 48, C["SP_FRAME2"])
    rect(im, 128, 113, 6, 12, C["SP_ALERT"])
    rect(im, 128, 127, 6, 33, C["SP_BLOCK"])
    text(im, "FOLDER" if folder else label, 140, 21, SEL_TEXT)
    if size and not folder:
        text(im, size, 236 - len(size) * 6, 21, SEL_TEXT)
    if cover is not None:
        im.paste(cover, (137, 35))
    else:
        im.paste(art("COVERDIR" if folder else "NOCOVER"), (137 + 10, 35 + 25))
    t = re.sub(r"\s*[\(\[].*$", "", title or rows[select][1].rsplit(".", 1)[0])
    first = t[:17]
    if len(t) > 17 and " " in first[6:]:
        first = first[:first.rindex(" ")]
    text(im, first, 137, 136, TEXT)
    text(im, t[len(first):].strip()[:17], 137, 148, TEXT)
    return im


def read_pic(path, key=None):
    """A make_covers.py picture (a file, or its bytes) as RGBA; with key, that 15-bit value
    is see-through."""
    d = path if isinstance(path, (bytes, bytearray)) else Path(path).read_bytes()
    w, h = struct.unpack_from("<HH", d, 4)
    im = Image.new("RGBA", (w, h))
    px = im.load()
    for i in range(w * h):
        v = struct.unpack_from("<H", d, 8 + i * 2)[0]
        px[i % w, i // w] = tuple(((v >> s) & 31) * 255 // 31 for s in (0, 5, 10)) + ((0,) if v == key else (255,))
    return im


def text2x(im, s, x, y, col):
    big = Image.new("RGBA", (len(s) * 6, 12), (0, 0, 0, 0))
    text(big, s, 0, 0, col + (255,))
    big = big.resize((big.width * 2, 24), Image.NEAREST)
    im.paste(big, (x, y), big)


def carousel_screen(folder, sel):
    """What carousel.c draws: logo or big name, system and size, the strip of covers."""
    import make_covers
    roms = sorted(p for p in folder.iterdir() if p.suffix.lower() in make_covers.ROM_EXTS)
    pack = folder / "media" / "omega" / make_covers.PACK
    pics = make_covers.read_pack(pack) if pack.exists() else {}
    get = lambda rom, kind: (pics.get(make_covers.name_hash(rom.name)) or [None] * 3)[kind]
    im = art("SD")
    text(im, "[%03d/%03d]" % (sel + 1, len(roms)), 185, 3, TEXT)
    rom = roms[sel]
    whl = get(rom, 2)
    if whl:
        logo = read_pic(whl, key=31 | (31 << 10))
        im.paste(logo, (40, 24), logo)
    else:
        title = re.sub(r"\s*[\(\[].*$", "", rom.stem)
        lines = [title[:18]] if len(title) <= 18 else [title[:title[:18].rindex(" ")], title[title[:18].rindex(" "):].strip()[:18]]
        for i, ln in enumerate(lines):
            text2x(im, ln, (240 - len(ln) * 12) // 2, (44 if len(lines) == 1 else 30 + i * 28), C["SP_PRIMARY"])
    info = f"{rom.suffix[1:].upper()}   8M"
    text(im, info, (240 - len(info) * 6) // 2, 90, C["SP_TEXT2"])
    for k in range(-2, 3):
        i = sel + k
        if not 0 <= i < len(roms):
            continue
        x = 98 + k * 46
        if k == 0:
            rect(im, x - 2, 109, 48, 48, C["SP_PRIMARY"])
        cvs = get(roms[i], 1)
        im.paste(read_pic(cvs).convert("RGB") if cvs else art("THUMBNONE"), (x, 111))
    return im


def home_screen(card, sel_row, sel_item, nor_names, bg_off=0):
    """What home.c draws, from the card's library (the NOR row from nor_names, as the PC can't
    read the cart's NOR flash). With a backdrop (HOMEBG), bg_off is how far it has panned."""
    import make_covers as M
    pics, lib_rows = M.read_library(card / M.LIBRARY)
    games = {g[0]: g for _, gs in lib_rows for g in gs}
    colours = {"NOR": C["SP_FRAME2"], "GBA": C["SP_PRIMARY"], "GB/GBC": C["SP_FRAME1"], "NES": C["SP_ALERT"], "SYSTEM": C["SP_BLOCK"]}
    labels = ["NOR", "GBA", "GB/GBC", "NES", "SYSTEM"]
    sysn = ["Users", "Recently played", "Themes", "Settings", "Help", "Files"]
    nor = [(M.name_hash(n), n, M.title_of(Path(n))) for n in nor_names]
    rows = [("NOR", nor)] + lib_rows + [("SYSTEM", [(None, None, s) for s in sysn])]
    radius = int(re.search(r"THEME_ROUND\s+(\d+)", PALETTE.read_text()).group(1))
    BIG, SLIM, BIG_H, SLIM_H = 64, 20, 81, 25
    im = Image.new("RGB", (240, 160), C["SP_BG"])
    backdrop = (ART / "HOMEBG.png").exists()
    if backdrop:
        bg = Image.open(ART / "HOMEBG.png").convert("RGB")
        im.paste(bg.crop((bg_off, 0, bg_off + 240, 144)), (0, 16))
    im.paste(art("HOMEHEAD"), (0, 0))
    lab_big, lab_slim = Image.open(ART / "HOMELABELS.png").convert("RGB"), Image.open(ART / "HOMELABELS2.png").convert("RGB")
    ic_big, ic_slim = Image.open(ART / "HOMEICONS.png").convert("RGB"), Image.open(ART / "HOMEICONS2.png").convert("RGB")
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)

    def keyed(src, box, at):
        part = src.crop(box)
        mask = Image.eval(part.convert("RGB"), lambda v: v).point(lambda v: 255)
        px = part.load()
        m = Image.new("L", part.size, 255)
        mp = m.load()
        for y in range(part.height):
            for x in range(part.width):
                if tuple(v >> 3 for v in px[x, y]) == tuple(v >> 3 for v in KEY):
                    mp[x, y] = 0
        im.paste(part, at, m)

    def frame(x, y, s):
        d.rectangle((x, y, x + s - 1, y + s - 1), fill=C["SP_DEEP"], outline=C["SP_BLOCK"])

    top = max(0, sel_row - 1)
    y = 17
    for r in range(top, len(rows)):
        if y >= 160:
            break
        name, gs = rows[r]
        big = r == sel_row
        col = colours.get(name, C["SP_FRAME1"])
        li = labels.index(name) if name in labels else None
        if big:
            d.rounded_rectangle((0, y, 40, y + BIG_H - 2), radius=radius, fill=col, corners=(True, False, False, True)) if radius else d.rectangle((0, y, 40, y + BIG_H - 2), fill=col)
            if li is not None:
                keyed(lab_big, (0, li * 14, 36, li * 14 + 14), (3, y + 3))
            if name != "SYSTEM":
                n = str(len(gs))
                text(im, n, 38 - len(n) * 6, y + BIG_H - 15, C["SP_BLACK"])
            if name == "NOR":
                d.rectangle((8, y + BIG_H - 22, 36, y + BIG_H - 19), fill=C["SP_BLACK"])
                d.rectangle((8, y + BIG_H - 22, 8 + 29 * 46 // 64, y + BIG_H - 19), fill=C["SP_TEXT"])
            sel = sel_item
            first = max(0, sel - 1)
            for k in range(4):
                i = first + k
                x = 46 + k * 68
                if i >= len(gs) or x >= 240:
                    break
                if i == sel:
                    d.rectangle((x - 2, y, x + BIG + 1, y + BIG + 3), fill=C["SP_PRIMARY"])
                h = gs[i][0]
                if name == "SYSTEM":
                    frame(x, y + 2, BIG)
                    keyed(ic_big, (0, i * 32, 32, i * 32 + 32), (x + 16, y + 18))
                elif h in pics and pics[h][3]:
                    im.paste(read_pic(pics[h][3]).convert("RGB"), (x, y + 2))
                else:
                    frame(x, y + 2, BIG)
                    words, line, lines = gs[i][2].split(), "", []
                    for w_ in words:
                        if len(line) + len(w_) + (1 if line else 0) <= 10:
                            line = (line + " " + w_).strip()
                        else:
                            lines.append(line); line = w_[:10]
                    lines.append(line)
                    for l, ln in enumerate(lines[:4]):
                        text(im, ln, x + (BIG - len(ln) * 6) // 2, y + 8 + l * 13, C["SP_TEXT"])
            if gs:
                t = gs[sel][2][:32]
                if backdrop:       # Plate_text in home.c
                    d.rectangle((43, y + BIG + 3, min(239, 43 + len(t) * 6 + 5), y + BIG + 17), fill=C["SP_DEEP"])
                    d.rectangle((43, y + BIG + 17, min(239, 43 + len(t) * 6 + 5), y + BIG + 17), fill=C["SP_BLOCK"])
                text(im, t, 46, y + BIG + 5, C["SP_TEXT"])
            y += BIG_H + 1
        else:
            d.rectangle((0, y + 2, 3, y + SLIM_H - 3), fill=col)
            if li is not None:
                im.paste(lab_slim.crop((0, li * 12, 36, li * 12 + 12)), (3, y + 4))
            if name == "NOR":
                d.rectangle((10, y + 18, 38, y + 20), fill=C["SP_DEEP"])
                d.rectangle((10, y + 18, 10 + 29 * 46 // 64, y + 20), fill=col)
            for k, g in enumerate(gs[:9]):
                x = 46 + k * 24
                if name == "SYSTEM":
                    d.rectangle((x, y + 3, x + 19, y + 22), fill=C["SP_DEEP"])
                    keyed(ic_slim, (0, k * 16, 16, k * 16 + 16), (x + 2, y + 5))
                elif g[0] in pics and pics[g[0]][4]:
                    im.paste(read_pic(pics[g[0]][4]).convert("RGB"), (x, y + 3))
                else:
                    frame(x, y + 3, SLIM)
            y += SLIM_H + 1
    name, gs = rows[sel_row]
    msg = (f"18M FREE  " if name == "NOR" else "") + f"{name} {sel_item + 1:02d}/{len(gs):02d}"
    text(im, msg, 238 - len(msg) * 6, 1, C["SP_TEXT2"])
    return im.crop((0, 0, 240, 160))


def main():
    OUT.mkdir(exist_ok=True)
    shots = {}
    shots["splash"] = art("splash")
    shots["sd"] = list_screen("SD", SD_ROWS, 3, SEL_BG, "[004/124]")
    nor_rows = [("nor", n, s) for n, s in [("Golden Sun.gba", "8M"), ("Advance Wars.gba", "8M"),
                                            ("Metroid Fusion.gba", "8M")]]
    shots["nor"] = list_screen("NOR", nor_rows, 1, NOR_BG, "[002/003]", nor=True)
    shots["menu"] = with_menu(list_screen("SD", SD_ROWS, 3, SEL_BG, "[004/124]"))
    rec = art("RECENTLY")
    t = "Recently played"
    text(rec, t, (240 - len(t) * 6) // 2, 4, TEXT)
    for i, (k, n, s) in enumerate(SD_ROWS[2:8]):
        if i == 0:
            rect(rec, 0, 20, 240, 13, SEL_BG)
        text(rec, n, 1, 20 + i * 14, SEL_TEXT if i == 0 else TEXT)
    shots["recently"] = rec
    help_ = art("HELP")
    for i, (k, v) in enumerate([("START  :", "Recently played"), ("SELECT :", "Settings"),
                                ("L + A  :", "Delete file"), ("L+START:", "Thumbnails")]):
        text(help_, k, 3, 20 + i * 15, C["SP_HIGHLIGHT"])
        text(help_, v, 52, 20 + i * 15, TEXT)
    shots["help"] = help_
    covs = [read_cov(p) for p in sys.argv[1:]]
    crow = [("gba", (c[1] if c else n), "8M") for c, n in
            zip(covs + [None] * 10, [r[1] for r in SD_ROWS if r[0] == "gba"] * 3)][:10]
    crow = [("dir", "Hacks", "DIR")] + crow[:9]
    for k, (im_, name) in enumerate(covs[:3]):
        shots[f"covers{k}"] = covers_screen(crow, k + 1, cover=im_, title=name)
    shots["covers_none"] = covers_screen(crow, 4 if len(crow) > 4 else 1, title="Pokemon - Lazarus")
    shots["covers_folder"] = covers_screen(crow, 0, folder=True)
    if CAROUSEL:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        roms = sorted(p for p in CAROUSEL.iterdir() if p.suffix.lower() in (".gba", ".gb", ".gbc"))
        names = [p.stem for p in roms]
        picks = [names.index(n) for n in names if n.startswith(("Advance Wars.", "Batman", "Pokemon - Lazarus"))]
        for k, s in enumerate(picks[:3] or [0]):
            shots[f"carousel{k}"] = carousel_screen(CAROUSEL, s)
    if HOME:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        nor = NOR or ["Golden Sun.gba", "Advance Wars.gba", "Metroid Fusion (U) [!].gba"]
        wide = Image.open(ART / "HOMEBG.png").width if (ART / "HOMEBG.png").exists() else 240
        for k, (r, i) in enumerate([(1, 6), (0, 0), (2, 3), (3, 1)]):
            shots[f"home{k}"] = home_screen(HOME, r, i, nor, (wide - 240) * k // 3)
    for n, im in shots.items():
        im.save(OUT / f"{n}.png")
    cols, s = 2, 2
    nrow = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (W := 240 * s) + 8 * (cols - 1), nrow * (160 * s + 8) - 8), (40, 40, 40))
    for i, im in enumerate(shots.values()):
        sheet.paste(im.resize((240 * s, 160 * s), Image.NEAREST),
                    ((i % cols) * (W + 8), (i // cols) * (160 * s + 8)))
    sheet.save(OUT / "sheet.png")
    print(f"preview: {len(shots)} screens -> {OUT}")


if __name__ == "__main__":
    main()
