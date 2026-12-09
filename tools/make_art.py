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
  HOMEBG                 themes with a backdrop: behind the home screen's rows, from y16, 144
                         rows high and as wide as the picture (256 colours, see png2h.py)

Usage: tools/make_art.py [--theme NAME] [--art DIR] [--header FILE]
       (defaults: the default theme, art/, source/theme_palette.h)
"""
import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from themes import DEFAULT, THEMES, backdrop_path, rgb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H = 240, 160
BLACK = (0, 0, 0)
KEY = (0xFF, 0x00, 0xFF)  # see-through colour for list icons (ICON_KEY in theme.h)

# Set by use_theme()
THEME = {}
STYLE = "panels"
FONT = None
PRIMARY = FRAME1 = FRAME2 = BLOCK = ALERT = TEXT = TEXT2 = SUCCESS = DEEP = DIM = BG = HIGHLIGHT = BLACK
LAYOUT = "list"
BACKDROP = None          # the theme's "backdrop" settings, with the picture loaded as "im"
HOME_BAND = 144          # the home screen below its header (y16-159)
BG_WIDTH = W             # HOMEBG's width (set by main)


def use_theme(key):
    global THEME, STYLE, FONT, PRIMARY, FRAME1, FRAME2, BLOCK, ALERT, TEXT, TEXT2, SUCCESS, DEEP, DIM, BG, LAYOUT, HIGHLIGHT
    global BACKDROP
    THEME = THEMES[key]
    BACKDROP = None
    if THEME.get("backdrop"):
        path = backdrop_path(THEME)
        if not path.exists():
            raise SystemExit(f"make_art: {THEME['name']} needs its backdrop picture: {path}")
        BACKDROP = dict(THEME["backdrop"], im=Image.open(path).convert("RGB"))
    STYLE = THEME["style"]
    LAYOUT = THEME.get("layout", "list")
    BG = rgb(THEME.get("bg", "#000000"))
    FONT = None if THEME["font"] == "kernel" else ROOT / "art" / "fonts" / THEME["font"]
    PRIMARY, FRAME1, FRAME2, BLOCK, ALERT = (rgb(THEME[k]) for k in ("primary", "frame1", "frame2", "block", "alert"))
    HIGHLIGHT = rgb(THEME.get("highlight", THEME["primary"]))
    TEXT, TEXT2, SUCCESS, DEEP, DIM = (rgb(THEME[k]) for k in ("text", "text2", "success", "deep", "dim"))


def square():
    return STYLE in ("bridge", "legend")


def legend():
    return STYLE == "legend"


def pocket():
    return STYLE == "pocket"


def radius(r):
    return 0 if square() else min(r, 4) if pocket() else r


def round_px():
    """The kernel's corner radius for the home screen's row labels (THEME_ROUND)."""
    return radius(9)


# The kernel's 6x12 font (source/asc126.h): for themes whose font is "kernel"
_ASC = None


def kernel_text(im, xy, text, fill, anchor="ls", scale=1):
    global _ASC
    if _ASC is None:
        import re as _re
        src = (ROOT / "source" / "asc126.h").read_text(encoding="latin-1")
        _ASC = bytes(int(x, 16) for x in _re.findall(r"0x([0-9A-Fa-f]{2})", src[src.index("{"):]))
    x, y = xy
    w = len(text) * 6 * scale
    x -= {"l": 0, "m": w // 2, "r": w}[anchor[0]]
    y -= {"s": 10 * scale, "m": 6 * scale, "t": 0}.get(anchor[1], 10 * scale)
    px = im.load()
    for ch in text:
        g = _ASC[ord(ch) * 12: ord(ch) * 12 + 12]
        for row in range(12):
            for bit in range(8):
                if g[row] & (0x80 >> bit):
                    for dy in range(scale):
                        for dx in range(scale):
                            xx, yy = x + bit * scale + dx, y + row * scale + dy
                            if 0 <= xx < im.width and 0 <= yy < im.height:
                                px[xx, yy] = fill
        x += 6 * scale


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
    if pocket():
        d.rounded_rectangle(box, radius=4, fill=fill, outline=TEXT)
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
    if FONT is None:          # the kernel's pixel font: 6x12, or doubled for big text
        scale = 2 if size >= 18 and (not max_w or len(text) * 12 <= max_w) else 1
        kernel_text(d._image, xy, text, fill, anchor, scale)
        return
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
    """The rule under a header: plain, striped like a console (bridge), gold over bronze (legend)."""
    if legend():
        d.rectangle((0, y0, W - 1, y0), fill=PRIMARY)
        d.rectangle((0, y0 + 1, W - 1, y1), fill=BLOCK)
        return
    if pocket():
        d.rectangle((0, y0, W - 1, y0), fill=TEXT)
        d.rectangle((0, y0 + 1, W - 1, y1), fill=FRAME1)
        return
    if not square():
        d.rectangle((0, y0, W - 1, y1), fill=colour)
        return
    stripes = (FRAME1, PRIMARY, FRAME2, BLOCK)
    for i, x in enumerate(range(0, W, 12)):
        d.rectangle((x, y0, min(x + 9, W - 1), y1), fill=stripes[i % len(stripes)])


# --- backdrops -------------------------------------------------------------------------

def fade(im, f):
    return Image.blend(im, Image.new("RGB", im.size, BG), f) if f else im


def cover(im, w, h):
    """im scaled to fill w x h, the middle kept"""
    s = max(w / im.width, h / im.height)
    sw, sh = max(w, round(im.width * s)), max(h, round(im.height * s))
    im = im.resize((sw, sh), Image.LANCZOS)
    x0, y0 = (sw - w) // 2, (sh - h) // 2
    return im.crop((x0, y0, x0 + w, y0 + h))


def backdrop_screen(f=None):
    """The backdrop as a 240x160 screen, faded towards bg by f (default: page_fade)."""
    b = BACKDROP
    if b["fit"] == "pixel":
        x, y = b.get("page", (0, b.get("y", 0)))
        im = b["im"].crop((x, y, x + W, y + H))
    else:
        im = cover(b["im"], W, H)
    return fade(im, b.get("page_fade", 0) if f is None else f)


def backdrop_home():
    """HOMEBG: the band behind the home screen's rows, 144 rows high, reduced to 256 colours
    (pixel art keeps hard edges; anything else is dithered)."""
    b = BACKDROP
    if b["fit"] == "pixel":
        y = b.get("y", 0)
        im = b["im"].crop((0, y, b["im"].width, y + HOME_BAND))
        if im.width < W:
            raise SystemExit(f"make_art: the backdrop is {im.width} px wide, less than the screen")
    else:
        im = cover(b["im"], W, H).crop((0, H - HOME_BAND, W, H))
    im = fade(im, b.get("home_fade", 0))
    im = im.point(lambda v: (v >> 3) * 255 // 31)      # the GBA's 5 bits a channel
    dither = Image.Dither.NONE if b["fit"] == "pixel" else Image.Dither.FLOYDSTEINBERG
    return im.quantize(256, method=Image.Quantize.MEDIANCUT, dither=dither)


def bg_scroll():
    return BACKDROP.get("scroll", 0) if BACKDROP else 0


def plate(im, box, f=0.72, colour=None):
    """Darken (or lighten) a box of the picture towards colour (default bg), for text on it."""
    region = im.crop(box)
    im.paste(Image.blend(region, Image.new("RGB", region.size, colour or BG), f), box[:2])


# --- the four tabbed pages -----------------------------------------------------------

TABS = ["SD", "NOR", "SET", "HELP"]


def page(active, body=None):
    im = body or (backdrop_screen() if BACKDROP else Image.new("RGB", (W, H), BG))
    d = ImageDraw.Draw(im)
    for i, name in enumerate(TABS):
        x0, x1 = i * 20, i * 20 + 18
        col = PRIMARY if i == active else (FRAME2 if i % 2 == 0 else FRAME1)
        if pocket():
            d.rounded_rectangle((x0, 0, x1, 15), radius=3, fill=PRIMARY if i == active else DEEP, outline=TEXT)
            kernel_text(im, ((x0 + x1) // 2 + 1, 13), ("SD", "NOR", "SET", "?")[i], TEXT, "ms")
            continue
        if legend():
            d.rectangle((x0, 0, x1, 15), fill=col, outline=PRIMARY if i != active else BLOCK)
            label(d, ((x0 + x1) // 2 + 1, 12), name, 9, fill=BLACK if i == active else TEXT,
                  anchor="ms", max_w=15)
            continue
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
    im = backdrop_screen() if BACKDROP else Image.new("RGB", (W, H), BG)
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
    d.rounded_rectangle((3, 3, w - 4, h - 4), radius=radius(3), fill=BG)
    if legend():
        d.rectangle((0, 0, w - 1, h - 1), outline=PRIMARY)
    if pocket():
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=4, outline=TEXT)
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
    if legend():
        return legend_splash()
    if pocket():
        return pocket_splash()
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    elbow(d, 0, 0, W - 1, 44, 34, 12, PRIMARY, "tl", outer=22, inner=8)
    elbow(d, 0, 120, W - 1, H - 1, 34, 12, FRAME1, "bl", outer=22, inner=8)
    d.rectangle((0, 47, 33, 80), fill=FRAME2)
    d.rectangle((0, 83, 33, 92), fill=ALERT)
    d.rectangle((0, 95, 33, 117), fill=BLOCK)
    label(d, (31, 78), "K1.10", 10, max_w=28)
    label(d, (31, 115), "OMEGA", 10, max_w=28)
    label(d, (W - 4, 10), "EZ-FLASH OMEGA", 10, max_w=190)
    label(d, (W - 4, H - 2), "K1.10 KERNEL", 10, max_w=190)
    label(d, (44, 80), THEME["name"].upper(), 30, fill=PRIMARY, anchor="ls", max_w=W - 50)
    label(d, (47, 104), "GAME LIBRARY", 17, fill=FRAME1, anchor="ls", weight=400, max_w=W - 54)
    return im


# --- the legend style and the carousel -------------------------------------------------

def glow(w, h, centre, edge, cx=None, cy=None, rx=None, ry=None):
    """A soft radial light: centre colour in the middle fading to edge."""
    cx = w / 2 if cx is None else cx
    cy = h / 2 if cy is None else cy
    rx, ry = rx or w / 2, ry or h / 2
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            f = min(1.0, (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2) ** 0.5)
            px[x, y] = tuple(round(c + (e - c) * f) for c, e in zip(centre, edge))
    return im


def mix(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def diamond(d, cx, cy, r, fill):
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=fill)


def gold_frame(d, box, corners=True):
    """A double gold rule with diamonds at the corners."""
    x0, y0, x1, y1 = box
    d.rectangle(box, outline=PRIMARY)
    d.rectangle((x0 + 2, y0 + 2, x1 - 2, y1 - 2), outline=BLOCK)
    if corners:
        for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            diamond(d, x, y, 3, PRIMARY)


def legend_splash():
    if BACKDROP:
        im = backdrop_screen(0.1)
        plate(im, (14, 40, W - 15, 116), 0.78)
    else:
        im = glow(W, H, mix(FRAME2, BG, 0.2), BG, ry=110)
    d = ImageDraw.Draw(im)
    gold_frame(d, (4, 4, W - 5, H - 5))
    if BACKDROP:
        gold_frame(d, (14, 40, W - 15, 116), corners=False)
        plate(im, (30, H - 24, W - 31, H - 9), 0.75)
    label(d, (W // 2, 70), THEME["name"].upper(), 26, fill=PRIMARY, anchor="ms", max_w=W - 30)
    d.line((40, 82, W - 41, 82), fill=BLOCK)
    diamond(d, W // 2, 82, 4, PRIMARY)
    label(d, (W // 2, 106), "GAME LIBRARY", 13, fill=TEXT, anchor="ms", max_w=W - 40)
    label(d, (W // 2, H - 14), "EZ-FLASH OMEGA", 8, fill=TEXT2,
          anchor="ms", max_w=W - 30)
    return im


def carousel_page():
    """The SD page for carousel themes (see source/carousel.c for where things go):
    header y0-19; the stage y21-105 (logo at 40,24 160x60, system and size at y90);
    the strip y107-159 (five 44x44 covers at y111, the middle one at x98, framed)."""
    body = Image.new("RGB", (W, H), BG)
    if legend():
        body.paste(glow(W, 85, mix(FRAME2, BG, 0.15), BG, ry=60), (0, 21))
    im = page(0, body)
    d = ImageDraw.Draw(im)
    if legend():
        gold_frame(d, (2, 22, W - 3, 104))
        d.rectangle((0, 107, W - 1, H - 1), fill=mix(BG, BLACK, 0.4))
        d.line((0, 107, W - 1, 107), fill=PRIMARY)
        d.line((0, 108, W - 1, 108), fill=BLOCK)
    else:
        header_rule(d, 106, 106, FRAME1)
    return im


def thumb_tile(kind):
    """44x44 strip tile: a folder, or a game with no cover."""
    im = Image.new("RGB", (44, 44), DEEP)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 43, 43), outline=BLOCK)
    if kind == "dir":
        d.rectangle((9, 11, 22, 15), fill=PRIMARY)
        d.rectangle((9, 14, 34, 33), fill=PRIMARY)
        d.line((13, 19, 30, 19), fill=DEEP)
    else:
        label(d, (22, 31), "?", 22, fill=TEXT2, anchor="ms")
    return im


# --- the pocket style ---------------------------------------------------------------------

def pocket_splash():
    """A sky, a strip of grass and a dialogue box: an original handheld-RPG look."""
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    if BACKDROP:      # the picture above the dialogue box
        im.paste(backdrop_screen(0).crop((0, 0, W, 112)))
    else:
        top, bottom = rgb("#7ec4f4"), rgb("#d8f0fc")
        for y in range(112):
            d.line((0, y, W - 1, y), fill=mix(top, bottom, y / 111))
        for cx, cy in ((46, 30), (170, 52), (120, 18)):          # pixel clouds
            for dx, dy, r in ((0, 0, 9), (10, -4, 11), (22, 0, 9)):
                d.ellipse((cx + dx - r, cy + dy - r // 2, cx + dx + r, cy + dy + r // 2), fill=(255, 255, 255))
        d.rectangle((0, 100, W - 1, 111), fill=rgb("#6cc04a"))
        d.rectangle((0, 100, W - 1, 101), fill=rgb("#4a9a34"))
    d.rectangle((0, 112, W - 1, H - 1), fill=BG)
    d.rounded_rectangle((6, 108, W - 7, H - 6), radius=5, fill=(255, 255, 255), outline=TEXT, width=2)
    d.rounded_rectangle((9, 111, W - 10, H - 9), radius=3, outline=FRAME2)
    # the name at twice the size; what doesn't fit (208 px) goes on the small line
    words, big = THEME["name"].upper().split(), ""
    while words and len((big + " " + words[0]).strip()) * 12 <= 208:
        big = (big + " " + words.pop(0)).strip()
    kernel_text(im, (16, 132), big, TEXT, "ls", scale=2)
    kernel_text(im, (16, 147), " ".join(words + ["-"] * bool(words) + ["GAME LIBRARY"]), TEXT2, "ls")
    d.polygon([(W - 22, 140), (W - 14, 140), (W - 18, 145)], fill=FRAME1)   # the "more" arrow
    return im


# --- the home screen (source/home.c) --------------------------------------------------------

HOME_LABELS = ["NOR", "GBA", "GB/GBC", "NES", "SYSTEM"]
SYSTEM_ICONS = ["users", "recent", "themes", "settings", "help", "files"]


def home_colours():
    """Row colours, as home.c's Build_rows gives them"""
    return {"NOR": FRAME2, "GBA": PRIMARY, "GB/GBC": FRAME1, "NES": ALERT, "SYSTEM": BLOCK}


def home_head():
    """The home screen's header, 240x16; home.c writes the row and position on the right."""
    im = Image.new("RGB", (W, 16), BG)
    d = ImageDraw.Draw(im)
    # a small plain shape at the left: no name
    if legend():
        d.line((2, 6, 26, 6), fill=BLOCK)
        diamond(d, 14, 6, 5, PRIMARY)
    elif pocket():
        d.rounded_rectangle((0, 0, 24, 12), radius=4, fill=FRAME1, outline=TEXT)
    else:
        pill(d, (0, 0, 30, 12), FRAME1, left=True, right=False)
        d.rectangle((33, 0, 38, 12), fill=BLOCK)
    header_rule(d, 14, 15, FRAME1)
    return im


def home_labels(big):
    """Row labels: big ones black on magenta (drawn over the row's colour block), 36x14 each;
    slim ones in the row's colour on the background (on a deep plate over a backdrop), 36x12 each."""
    h = 14 if big else 12
    im = Image.new("RGB", (36, h * len(HOME_LABELS)), KEY if big else DEEP if BACKDROP else BG)
    d = ImageDraw.Draw(im)
    colours = home_colours()
    for i, name in enumerate(HOME_LABELS):
        col = BLACK if big else (TEXT if pocket() else colours[name])
        y = i * h
        if FONT is None:      # 6 px a letter: "GB/GBC" is the full 36 px
            kernel_text(im, (36, y + h - 2), name, col, "rs")
            continue
        # draw on a scratch image and threshold, so big labels have no blended (non-key) edges
        tmp = Image.new("L", (36, h), 0)
        td = ImageDraw.Draw(tmp)
        f_size = 11 if big else 9
        sub = Image.new("RGB", (36, h))
        label(ImageDraw.Draw(sub), (35, h - 2), name, f_size, fill=(255, 255, 255), max_w=34)
        mask = sub.convert("L").point(lambda v: 255 if v > 110 else 0)
        if big:
            im.paste(col, (0, y), mask)
        else:
            im.paste(col, (0, y), sub.convert("L"))
    return im


def system_icon(kind, s):
    """A SYSTEM row icon, s x s, on magenta"""
    im = Image.new("RGB", (s, s), KEY)
    d = ImageDraw.Draw(im)
    col = FRAME1 if pocket() else PRIMARY
    c, w = s // 2, max(1, s // 12)
    if kind == "users":           # two people: one in front, one behind
        back = FRAME2 if pocket() else FRAME1
        d.ellipse((s * .5, s * .14, s * .78, s * .42), fill=back)
        d.pieslice((s * .36, s * .46, s * .92, s * 1.02), 180, 360, fill=back)
        d.ellipse((s * .2, s * .24, s * .52, s * .56), fill=col)
        d.pieslice((s * .06, s * .58, s * .66, s * 1.18), 180, 360, fill=col)
    elif kind == "recent":
        d.ellipse((s * .12, s * .12, s * .88, s * .88), outline=col, width=w + 1)
        d.line((c, c, c, s * .28), fill=col, width=w + 1)
        d.line((c, c, s * .7, c), fill=col, width=w + 1)
    elif kind == "themes":
        for i, cc in enumerate((PRIMARY, FRAME1, FRAME2)):
            d.rectangle((s * .1 + i * s * .28, s * .18, s * .1 + i * s * .28 + s * .22, s * .82), fill=cc)
    elif kind == "settings":
        d.ellipse((s * .2, s * .2, s * .8, s * .8), fill=col)
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (-.7, -.7), (.7, .7), (-.7, .7), (.7, -.7)):
            x, y = c + dx * s * .36, c + dy * s * .36
            d.rectangle((x - s * .08, y - s * .08, x + s * .08, y + s * .08), fill=col)
        d.ellipse((c - s * .12, c - s * .12, c + s * .12, c + s * .12), fill=KEY)
    elif kind == "help":
        if FONT is None:
            kernel_text(im, (c, s - s // 6), "?", col, "ms", scale=max(1, s // 12))
        else:
            label(d, (c, s * .82), "?", int(s * .8), fill=col, anchor="ms")
    else:
        d.rectangle((s * .1, s * .2, s * .45, s * .3), fill=col)
        d.rectangle((s * .1, s * .28, s * .9, s * .82), fill=col)
    # hard edges only: anything not clearly the icon becomes see-through
    px = im.load()
    for y in range(s):
        for x in range(s):
            if px[x, y] != KEY and sum(abs(a - b) for a, b in zip(px[x, y], KEY)) < 120:
                px[x, y] = KEY
    return im


def home_icons(s):
    im = Image.new("RGB", (s, s * len(SYSTEM_ICONS)), KEY)
    for i, k in enumerate(SYSTEM_ICONS):
        im.paste(system_icon(k, s), (0, i * s))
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
    roles = [("PRIMARY", PRIMARY), ("HIGHLIGHT", HIGHLIGHT), ("FRAME1", FRAME1), ("FRAME2", FRAME2), ("BLOCK", BLOCK),
             ("ALERT", ALERT), ("TEXT", TEXT), ("TEXT2", TEXT2), ("SUCCESS", SUCCESS),
             ("DEEP", DEEP), ("DIM", DIM), ("BG", BG), ("BLACK", BLACK)]
    lines = [f"// Generated by tools/make_art.py for the \"{key}\" theme: do not edit (see tools/themes.py).",
             "#ifndef THEME_PALETTE_H", "#define THEME_PALETTE_H", "",
             f"#define THEME_NAME     \"{THEME['name']}\"",
             f"#define THEME_CAROUSEL {1 if LAYOUT == 'carousel' else 0}   // 1: the SD list is a carousel",
             f"#define THEME_HOME     {1 if LAYOUT == 'home' else 0}   // 1: the home screen of rows",
             f"#define THEME_ROUND    {round_px()}   // corner radius of the home screen's row labels",
             f"#define THEME_BG       {1 if BACKDROP and LAYOUT == 'home' else 0}   // 1: a backdrop behind the home screen (HOMEBG)",
             f"#define THEME_BG_W     {BG_WIDTH}   // its width",
             f"#define THEME_BG_SCROLL {bg_scroll() if BACKDROP and LAYOUT == 'home' else 0}  // 0: still; n: it pans a pixel every n frames", ""]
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
    global BG_WIDTH
    BG_WIDTH = W
    if LAYOUT == "home":
        if BACKDROP:
            pics["HOMEBG"] = backdrop_home()
            BG_WIDTH = pics["HOMEBG"].width
        pics["HOMEHEAD"] = home_head()
        pics["HOMELABELS"] = home_labels(True)
        pics["HOMELABELS2"] = home_labels(False)
        pics["HOMEICONS"] = home_icons(32)
        pics["HOMEICONS2"] = home_icons(16)
    if LAYOUT == "carousel":
        pics["SD"] = carousel_page()
        pics["THUMBDIR"] = thumb_tile("dir")
        pics["THUMBNONE"] = thumb_tile("none")
    for name, im in pics.items():
        im.save(a.art / f"{name}.png")
    header = palette_header(a.theme)
    if not a.header.exists() or a.header.read_text() != header:
        a.header.write_text(header)
    print(f"make_art: {THEME['name']}: {len(pics)} pictures -> {a.art}, palette -> {a.header.name}")


if __name__ == "__main__":
    main()
