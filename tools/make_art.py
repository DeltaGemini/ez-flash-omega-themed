#!/usr/bin/env python3
"""Draw the Starship Panels artwork into art/*.png.

Everything is drawn from code (flat colour blocks, round ends, Antonio capitals) so the
look can be tuned here and regenerated. tools/png2h.py then turns the PNGs into the
headers the kernel is built with. Colours match source/theme.h.

Where the kernel draws on top of each picture (so the art keeps out of the way):
  SD / NOR / SET / HELP  tabs x0-79 y0-19 (the page's own tab lit); status text x90-180 y2-15;
                         game count x185-239 y3-15; list rows from y20, 14px apart, full width
  RECENTLY               title centred at y4; rows from y20
  MENU (at 56,25)        items from x4 y5, 14px apart; two buttons at y92-106, x4-59 and x69-124
  COVERPANEL             covers on: SD rows stop at x125, the cover panel is on the right
                         (see coverpanel())
  NOCOVER, COVERDIR      80x50, centred in the cover area: no cover / a folder is selected
  splash                 shown at power-on; firmware-update messages can be written over it

Usage: tools/make_art.py [art_dir]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "art" / "fonts" / "Antonio.ttf"

# RetroManager "panels" palette (frontend/common/header.css)
ORANGE = (0xFF, 0x99, 0x00)
LILAC = (0xCC, 0x99, 0xCC)
PERI = (0x99, 0x99, 0xFF)
PEACH = (0xFF, 0xCC, 0x99)
RED = (0xCC, 0x66, 0x66)
VIOLET = (0x99, 0x99, 0xCC)
DIM = (0x66, 0x66, 0x99)
DEEP = (0x33, 0x33, 0x66)
BLACK = (0, 0, 0)
KEY = (0xFF, 0x00, 0xFF)  # see-through colour for list icons (ICON_KEY in theme.h)

W, H = 240, 160


def font(size, weight=700):
    f = ImageFont.truetype(str(FONT), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def pill(d, box, fill, left=True, right=True):
    """A bar with fully round ends (radius = half its height) on the chosen sides."""
    x0, y0, x1, y1 = box
    r = (y1 - y0 + 1) // 2
    d.rectangle((x0 + (r if left else 0), y0, x1 - (r if right else 0), y1), fill=fill)
    if left:
        d.ellipse((x0, y0, x0 + 2 * r - 1, y1), fill=fill)
    if right:
        d.ellipse((x1 - 2 * r + 1, y0, x1, y1), fill=fill)


def elbow(d, x0, y0, x1, y1, bar_w, bar_h, fill, corner="tl", outer=16, inner=6):
    """The panel 'elbow': a side bar bar_w wide bending into a bar bar_h tall.

    (x0,y0)-(x1,y1) is the whole L's bounding box; corner says where the bend is
    (tl, tr, bl, br). outer and inner are the radii of the bend's outside and inside.
    """
    w, h = x1 - x0 + 1, y1 - y0 + 1
    m = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(m)
    md.rounded_rectangle((0, 0, w - 1, h - 1), radius=outer, fill=255, corners=(True, False, False, False))
    md.rounded_rectangle((bar_w, bar_h, w - 1 + inner, h - 1 + inner), radius=inner, fill=0)
    if corner in ("tr", "br"):
        m = m.transpose(Image.FLIP_LEFT_RIGHT)
    if corner in ("bl", "br"):
        m = m.transpose(Image.FLIP_TOP_BOTTOM)
    d._image.paste(fill, (x0, y0), m)


def label(d, xy, text, size, fill=BLACK, anchor="rs", weight=700):
    d.text(xy, text, font=font(size, weight), fill=fill, anchor=anchor)


# --- the four tabbed pages -----------------------------------------------------------

TABS = ["SD", "NOR", "SET", "HELP"]


def page(active):
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    for i, name in enumerate(TABS):
        x0, x1 = i * 20, i * 20 + 18
        col = ORANGE if i == active else (PERI if i % 2 == 0 else LILAC)
        if i == 0:
            pill(d, (x0, 0, x1, 15), col, left=True, right=False)
        else:
            d.rectangle((x0, 0, x1, 15), fill=col)
        label(d, (x1 - 1, 14), name, 9, weight=600)
    # the rule under the header, joined to the tabs
    d.rectangle((0, 17, W - 1, 18), fill=LILAC)
    d.rectangle((active * 20, 16, active * 20 + 18, 18), fill=ORANGE)
    # small blocks either side of the status text, and a cap at the right end
    d.rectangle((81, 0, 86, 15), fill=PEACH)
    d.rectangle((W - 5, 17, W - 1, 18), fill=ORANGE)
    return im


def recently():
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    pill(d, (0, 0, 49, 15), LILAC, left=True, right=False)
    label(d, (47, 14), "HISTORY", 10)
    pill(d, (190, 0, W - 1, 15), PERI, left=False, right=True)
    d.rectangle((52, 0, 57, 15), fill=PEACH)
    d.rectangle((182, 0, 187, 15), fill=PEACH)
    d.rectangle((0, 17, W - 1, 18), fill=ORANGE)
    return im


def menu():
    w, h = 128, 110
    im = Image.new("RGB", (w, h), BLACK)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=6, fill=LILAC)
    d.rounded_rectangle((3, 3, w - 4, h - 4), radius=3, fill=BLACK)
    d.rectangle((0, 0, w - 1, 2), fill=ORANGE)
    d.rounded_rectangle((0, 0, w - 1, 6), radius=6, fill=ORANGE)
    d.rectangle((3, 3, w - 4, 6), fill=BLACK)
    d.rectangle((0, h - 3, w - 1, h - 1), fill=PERI)
    d.rounded_rectangle((0, h - 7, w - 1, h - 1), radius=6, fill=PERI)
    d.rectangle((3, h - 7, w - 4, h - 4), fill=BLACK)
    # tidy the inner corners back to black
    d.rounded_rectangle((3, 3, w - 4, h - 4), radius=3, fill=BLACK)
    return im


def coverpanel():
    """The cover panel's elbow, drawn at (128,20) when covers are on (112x41).

    The kernel writes the system and size in black on its top bar (y21-32 on screen,
    x140-236), and draws the bar below it itself: periwinkle y63-110, red y113-124,
    peach y127-159 (Show_cover_frame in ezkernel.c). The 100x100 cover goes at (137,35),
    the title on two lines at y136 and y148.
    """
    im = Image.new("RGB", (112, 41), BLACK)
    d = ImageDraw.Draw(im)
    elbow(d, 0, 0, 111, 40, 6, 13, LILAC, "tl", outer=10, inner=4)
    return im


def nocover():
    """No cover for this game: 80x50, centred in the cleared 100x100 cover area."""
    w, h = 80, 50
    im = Image.new("RGB", (w, h), BLACK)
    d = ImageDraw.Draw(im)
    pill(d, (8, 2, 71, 9), PERI)
    label(d, (w // 2, 32), "NO COVER", 20, fill=PEACH, anchor="ms")
    label(d, (w // 2, 46), "FOR THIS GAME", 11, fill=VIOLET, anchor="ms", weight=400)
    return im


def coverdir():
    """A folder is selected: 80x50, centred in the cover area."""
    w, h = 80, 50
    im = Image.new("RGB", (w, h), BLACK)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 2, 38, 14), radius=5, fill=ORANGE)   # the tab
    d.rounded_rectangle((10, 8, 69, 47), radius=7, fill=ORANGE)   # the folder
    d.rectangle((18, 18, 61, 20), fill=BLACK)
    return im


def splash():
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    elbow(d, 0, 0, W - 1, 44, 34, 12, ORANGE, "tl", outer=22, inner=8)
    elbow(d, 0, 120, W - 1, H - 1, 34, 12, LILAC, "bl", outer=22, inner=8)
    d.rectangle((0, 47, 33, 80), fill=PERI)
    d.rectangle((0, 83, 33, 92), fill=RED)
    d.rectangle((0, 95, 33, 117), fill=PEACH)
    label(d, (31, 78), "K1.10", 10)
    label(d, (31, 115), "OMEGA", 10)
    label(d, (W - 4, 10), "STARSHIP PANELS", 10)
    label(d, (W - 4, H - 2), "EZ-FLASH OMEGA KERNEL", 10)
    label(d, (44, 80), "RETROMANAGER", 30, fill=ORANGE, anchor="ls")
    label(d, (47, 104), "GAME LIBRARY", 17, fill=LILAC, anchor="ls", weight=400)
    return im


# --- list icons (16x14, magenta is see-through) -----------------------------------------

GLYPHS = {  # 3x5 capitals
    "A": ["010", "101", "111", "101", "101"], "B": ["110", "101", "110", "101", "110"],
    "E": ["111", "100", "110", "100", "111"], "G": ["011", "100", "101", "101", "011"],
    "N": ["101", "111", "111", "111", "101"], "O": ["010", "101", "101", "101", "010"],
    "R": ["110", "101", "110", "101", "101"], "S": ["011", "100", "010", "001", "110"],
    "?": ["110", "001", "010", "000", "010"],
}


def tiny(d, x, y, text, fill=BLACK):
    for ch in text:
        for r, row in enumerate(GLYPHS[ch]):
            for c, bit in enumerate(row):
                if bit == "1":
                    d.point((x + c, y + r), fill=fill)
        x += 4


def icon_pill(col, text):
    im = Image.new("RGB", (16, 14), KEY)
    d = ImageDraw.Draw(im)
    # hard-edged pill (no smoothing: the edge colour must stay exactly the key colour)
    d.rectangle((2, 3, 13, 11), fill=col)
    d.rectangle((1, 4, 14, 10), fill=col)
    d.rectangle((0, 5, 15, 9), fill=col)
    tw = len(text) * 4 - 1
    tiny(d, (16 - tw) // 2, 5, text)
    return im


def folder():
    im = Image.new("RGB", (16, 14), KEY)
    d = ImageDraw.Draw(im)
    d.rectangle((1, 2, 6, 3), fill=ORANGE)
    d.rectangle((1, 4, 14, 11), fill=ORANGE)
    d.rectangle((2, 11, 13, 11), fill=ORANGE)
    d.rectangle((3, 6, 12, 6), fill=BLACK)
    return im


def icons():
    im = Image.new("RGB", (16, 42), KEY)
    im.paste(folder(), (0, 0))
    im.paste(icon_pill(LILAC, "GBA"), (0, 14))
    im.paste(icon_pill(DIM, "?"), (0, 28))
    return im


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "art"
    out.mkdir(parents=True, exist_ok=True)
    pics = {
        "SD": page(0), "NOR": page(1), "SET": page(2), "HELP": page(3),
        "RECENTLY": recently(), "MENU": menu(), "splash": splash(),
        "COVERPANEL": coverpanel(), "NOCOVER": nocover(), "COVERDIR": coverdir(),
        "icons": icons(), "icon_GB": icon_pill(PEACH, "GB"), "icon_FC": icon_pill(RED, "NES"),
        "nor_icon": icon_pill(PERI, "NOR"),
    }
    for name, im in pics.items():
        im.save(out / f"{name}.png")
    print(f"make_art: {len(pics)} pictures -> {out}")


if __name__ == "__main__":
    main()
