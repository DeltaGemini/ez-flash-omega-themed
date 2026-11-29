#!/usr/bin/env python3
"""Draw a theme's artwork into art/*.png and its colours into source/theme_palette.h.

Everything is drawn from code (flat colour blocks, elbows, capitals in the theme's font) so
the look can be tuned here and regenerated. tools/png2h.py then turns the PNGs into the
headers the kernel is built with. Themes and colour roles are in tools/themes.py.

Where the kernel draws on top of each picture (so the art keeps out of the way):
  SD / NOR / SET / HELP  tabs x0-79 y0-19 (the page's own tab lit); status text x90-180 y2-15;
                         game count x185-239 y3-15; list rows from y20, 14px apart, full width
  RECENTLY               title centred at y4; rows from y20 (also the theme picker's screen)
  MENU (at 56,25)        items from x4 y5, 14px apart; two buttons at y92-106, x4-59 and x69-124
  COVERPANEL             covers on: SD rows stop at x125, the cover panel is on the right
                         (see coverpanel())
  NOCOVER, COVERDIR      80x50, centred in the cover area: no cover / a folder is selected
  splash                 shown at power-on; firmware-update messages can be written over it

Usage: tools/make_art.py [--theme NAME] [--art DIR] [--header FILE]
       (defaults: the default theme, art/, source/theme_palette.h)
"""
import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from themes import DEFAULT, THEMES, rgb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H = 240, 160
BLACK = (0, 0, 0)
KEY = (0xFF, 0x00, 0xFF)  # see-through colour for list icons (ICON_KEY in theme.h)

# Set by use_theme()
THEME = {}
STYLE = "panels"
FONT = None
PRIMARY = FRAME1 = FRAME2 = BLOCK = ALERT = TEXT = TEXT2 = SUCCESS = DEEP = DIM = BLACK


def use_theme(key):
    global THEME, STYLE, FONT, PRIMARY, FRAME1, FRAME2, BLOCK, ALERT, TEXT, TEXT2, SUCCESS, DEEP, DIM
    THEME = THEMES[key]
    STYLE = THEME["style"]
    FONT = ROOT / "art" / "fonts" / THEME["font"]
    PRIMARY, FRAME1, FRAME2, BLOCK, ALERT = (rgb(THEME[k]) for k in ("primary", "frame1", "frame2", "block", "alert"))
    TEXT, TEXT2, SUCCESS, DEEP, DIM = (rgb(THEME[k]) for k in ("text", "text2", "success", "deep", "dim"))


def square():
    return STYLE == "bridge"


def radius(r):
    return 0 if square() else r


def font(size, weight=700):
    f = ImageFont.truetype(str(FONT), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass  # not a variable font
    return f


def pill(d, box, fill, left=True, right=True):
    """A bar with fully round ends (radius = half its height) on the chosen sides.

    Square in the bridge style."""
    x0, y0, x1, y1 = box
    if square():
        d.rectangle(box, fill=fill)
        return
    r = (y1 - y0 + 1) // 2
    d.rectangle((x0 + (r if left else 0), y0, x1 - (r if right else 0), y1), fill=fill)
    if left:
        d.ellipse((x0, y0, x0 + 2 * r - 1, y1), fill=fill)
    if right:
        d.ellipse((x1 - 2 * r + 1, y0, x1, y1), fill=fill)


def elbow(d, x0, y0, x1, y1, bar_w, bar_h, fill, corner="tl", outer=16, inner=6):
    """The panel 'elbow': a side bar bar_w wide bending into a bar bar_h tall.

    (x0,y0)-(x1,y1) is the whole L's bounding box; corner says where the bend is
    (tl, tr, bl, br). outer and inner are the radii of the bend's outside and inside
    (square corners in the bridge style).
    """
    outer, inner = radius(outer), radius(inner)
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


def label(d, xy, text, size, fill=BLACK, anchor="rs", weight=700, max_w=None):
    """Text in the theme's font, shrunk until it fits max_w if given.

    A wide font (Michroma) that would have to go below 8px to fit is unreadable on the GBA:
    such labels use the condensed Antonio instead."""
    global FONT
    theme_font, s = FONT, size
    f = font(s, weight)
    while max_w and s > 6 and d.textlength(text, font=f) > max_w:
        s -= 1
        f = font(s, weight)
    if s < 8 and theme_font.name != "Antonio.ttf":
        FONT = theme_font.parent / "Antonio.ttf"
        try:
            label(d, xy, text, size, fill, anchor, weight, max_w)
        finally:
            FONT = theme_font
        return
    d.text(xy, text, font=f, fill=fill, anchor=anchor)


def header_rule(d, y0, y1, colour):
    """The rule under a header: plain, or striped like a console in the bridge style."""
    if not square():
        d.rectangle((0, y0, W - 1, y1), fill=colour)
        return
    stripes = (FRAME1, PRIMARY, FRAME2, BLOCK)
    for i, x in enumerate(range(0, W, 12)):
        d.rectangle((x, y0, min(x + 9, W - 1), y1), fill=stripes[i % len(stripes)])


# --- the four tabbed pages -----------------------------------------------------------

TABS = ["SD", "NOR", "SET", "HELP"]


def page(active):
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    for i, name in enumerate(TABS):
        x0, x1 = i * 20, i * 20 + 18
        col = PRIMARY if i == active else (FRAME2 if i % 2 == 0 else FRAME1)
        if i == 0:
            pill(d, (x0, 0, x1, 15), col, left=True, right=False)
        else:
            d.rectangle((x0, 0, x1, 15), fill=col)
        label(d, (x1 - 1, 14), name, 9, weight=600, max_w=16)
    # the rule under the header, joined to the lit tab
    header_rule(d, 17, 18, FRAME1)
    d.rectangle((active * 20, 16, active * 20 + 18, 18), fill=PRIMARY)
    # a small block beside the status text, and a cap at the right end
    d.rectangle((81, 0, 86, 15), fill=BLOCK)
    if not square():
        d.rectangle((W - 5, 17, W - 1, 18), fill=PRIMARY)
    return im


def recently():
    """Recently played, and the theme picker: the kernel writes the title in the middle."""
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    pill(d, (0, 0, 49, 15), FRAME1, left=True, right=False)
    pill(d, (190, 0, W - 1, 15), FRAME2, left=False, right=True)
    d.rectangle((52, 0, 57, 15), fill=BLOCK)
    d.rectangle((182, 0, 187, 15), fill=BLOCK)
    header_rule(d, 17, 18, PRIMARY)
    return im


def menu():
    w, h = 128, 110
    im = Image.new("RGB", (w, h), BLACK)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius(6), fill=FRAME1)
    d.rounded_rectangle((0, 0, w - 1, 6), radius=radius(6), fill=PRIMARY)
    d.rounded_rectangle((0, h - 7, w - 1, h - 1), radius=radius(6), fill=FRAME2)
    d.rounded_rectangle((3, 3, w - 4, h - 4), radius=radius(3), fill=BLACK)
    return im


def coverpanel():
    """The cover panel's elbow, drawn at (128,20) when covers are on (112x41).

    The kernel writes the system and size in black on its top bar (y21-32 on screen,
    x140-236), and draws the bar below it itself: frame2 y63-110, alert y113-124,
    block y127-159 (Show_cover_frame in ezkernel.c). The 100x100 cover goes at (137,35),
    the title on two lines at y136 and y148.
    """
    im = Image.new("RGB", (112, 41), BLACK)
    d = ImageDraw.Draw(im)
    elbow(d, 0, 0, 111, 40, 6, 13, FRAME1, "tl", outer=10, inner=4)
    return im


def nocover():
    """No cover for this game: 80x50, centred in the cleared 100x100 cover area."""
    w, h = 80, 50
    im = Image.new("RGB", (w, h), BLACK)
    d = ImageDraw.Draw(im)
    pill(d, (8, 2, 71, 9), FRAME2)
    label(d, (w // 2, 32), "NO COVER", 20, fill=TEXT, anchor="ms", max_w=76)
    label(d, (w // 2, 46), "FOR THIS GAME", 11, fill=TEXT2, anchor="ms", weight=400, max_w=76)
    return im


def coverdir():
    """A folder is selected: 80x50, centred in the cover area."""
    w, h = 80, 50
    im = Image.new("RGB", (w, h), BLACK)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 2, 38, 14), radius=radius(5), fill=PRIMARY)   # the tab
    d.rounded_rectangle((10, 8, 69, 47), radius=radius(7), fill=PRIMARY)   # the folder
    d.rectangle((18, 18, 61, 20), fill=BLACK)
    return im


def splash():
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    elbow(d, 0, 0, W - 1, 44, 34, 12, PRIMARY, "tl", outer=22, inner=8)
    elbow(d, 0, 120, W - 1, H - 1, 34, 12, FRAME1, "bl", outer=22, inner=8)
    d.rectangle((0, 47, 33, 80), fill=FRAME2)
    d.rectangle((0, 83, 33, 92), fill=ALERT)
    d.rectangle((0, 95, 33, 117), fill=BLOCK)
    label(d, (31, 78), "K1.10", 10, max_w=28)
    label(d, (31, 115), "OMEGA", 10, max_w=28)
    label(d, (W - 4, 10), THEME["name"].upper(), 10, max_w=190)
    label(d, (W - 4, H - 2), "EZ-FLASH OMEGA KERNEL", 10, max_w=190)
    label(d, (44, 80), "RETROMANAGER", 30, fill=PRIMARY, anchor="ls", max_w=W - 50)
    label(d, (47, 104), "GAME LIBRARY", 17, fill=FRAME1, anchor="ls", weight=400, max_w=W - 54)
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
    # hard-edged (no smoothing: the edge colour must stay exactly the key colour)
    if square():
        d.rectangle((0, 3, 15, 11), fill=col)
    else:
        d.rectangle((2, 3, 13, 11), fill=col)
        d.rectangle((1, 4, 14, 10), fill=col)
        d.rectangle((0, 5, 15, 9), fill=col)
    tw = len(text) * 4 - 1
    tiny(d, (16 - tw) // 2, 5, text)
    return im


def folder():
    im = Image.new("RGB", (16, 14), KEY)
    d = ImageDraw.Draw(im)
    d.rectangle((1, 2, 6, 3), fill=PRIMARY)
    d.rectangle((1, 4, 14, 11), fill=PRIMARY)
    d.rectangle((3, 6, 12, 6), fill=BLACK)
    return im


def icons():
    im = Image.new("RGB", (16, 42), KEY)
    im.paste(folder(), (0, 0))
    im.paste(icon_pill(FRAME1, "GBA"), (0, 14))
    im.paste(icon_pill(DIM, "?"), (0, 28))
    return im


# --- the kernel's palette ----------------------------------------------------------------

def to5(c):
    return tuple((v * 31 + 127) // 255 for v in c)


def palette_header(key):
    roles = [("PRIMARY", PRIMARY), ("FRAME1", FRAME1), ("FRAME2", FRAME2), ("BLOCK", BLOCK),
             ("ALERT", ALERT), ("TEXT", TEXT), ("TEXT2", TEXT2), ("SUCCESS", SUCCESS),
             ("DEEP", DEEP), ("DIM", DIM), ("BLACK", BLACK)]
    lines = [f"// Generated by tools/make_art.py for the \"{key}\" theme: do not edit (see tools/themes.py).",
             "#ifndef THEME_PALETTE_H", "#define THEME_PALETTE_H", "",
             f"#define THEME_NAME   \"{THEME['name']}\"", ""]
    for name, c in roles:
        r, g, b = to5(c)
        lines.append(f"#define SP_{name:<8s} RGB({r:2d},{g:2d},{b:2d})   // #{c[0]:02x}{c[1]:02x}{c[2]:02x}")
    lines += ["", "#endif", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Draw a theme's artwork and palette.")
    ap.add_argument("--theme", default=DEFAULT, choices=sorted(THEMES))
    ap.add_argument("--art", type=Path, default=ROOT / "art")
    ap.add_argument("--header", type=Path, default=ROOT / "source" / "theme_palette.h")
    a = ap.parse_args()
    use_theme(a.theme)
    a.art.mkdir(parents=True, exist_ok=True)
    pics = {
        "SD": page(0), "NOR": page(1), "SET": page(2), "HELP": page(3),
        "RECENTLY": recently(), "MENU": menu(), "splash": splash(),
        "COVERPANEL": coverpanel(), "NOCOVER": nocover(), "COVERDIR": coverdir(),
        "icons": icons(), "icon_GB": icon_pill(BLOCK, "GB"), "icon_FC": icon_pill(ALERT, "NES"),
        "nor_icon": icon_pill(FRAME2, "NOR"),
    }
    for name, im in pics.items():
        im.save(a.art / f"{name}.png")
    header = palette_header(a.theme)
    if not a.header.exists() or a.header.read_text() != header:
        a.header.write_text(header)
    print(f"make_art: {THEME['name']}: {len(pics)} pictures -> {a.art}, palette -> {a.header.name}")


if __name__ == "__main__":
    main()
