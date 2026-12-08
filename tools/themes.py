"""The kernel's themes, after RetroManager's starship palettes (frontend/common/header.css).

Each colour has a role, used the same way in the artwork (tools/make_art.py) and by the
kernel (source/theme_palette.h, written by make_art.py):

  primary   selection bar, the lit tab, big titles
  highlight highlighted text: the chosen item in menus and settings, Help's key names
            (the primary colour unless given: give one when primary is too light to read as
            text on the background)
  frame1    the main frame colour: header rule, elbows, menu border
  frame2    the second frame colour: other tabs and bars
  block     small accent blocks and bars
  alert     warnings, NES icons, a bar segment
  text      ordinary text
  text2     quieter text: hints, sub-titles
  success   "done", cheats that are on
  deep      dark fills: menu buttons, the cheat window
  dim       the "other file" icon
  bg        the background behind lists and messages (black unless given)

style is "panels" (round ends and elbows, Antonio), "bridge" (square, chunky, Michroma,
a striped rule under the header), "legend" (gold-trimmed boxes on forest green, a serif) or
"pocket" (rounded, outlined boxes on a light background, the kernel's own pixel font).
font "kernel" means the kernel's 6x12 font.

layout is
  "list"      the SD list, with the cover panel when covers are on (the default)
  "carousel"  the selected game's logo or name in the middle, a strip of covers along the
              bottom (source/carousel.c)
  "home"      a home screen of rows of covers, NOR, GBA, GB/GBC and SYSTEM, no folders
              (source/home.c)

backdrop (home layout only) puts a picture behind the home screen's rows and the pages:
  image       a file in ../official-art (next to this project, not in it: art you don't own
              stays out of the repository). A theme whose image is missing isn't built.
  fit         "cover": scaled to fill the screen; "pixel": kept at 1:1, for pixel art
  y           pixel fit: the picture's top row for the home screen's band (144 rows high)
  page        pixel fit: (x, y) of the 240x160 window shown behind the pages and the splash
  scroll      0: still. n: the home screen's backdrop pans one pixel every n frames, along to
              the picture's end and back (pixel fit, a picture wider than the screen)
  home_fade   how far the home screen's backdrop is faded towards bg (0-1)
  page_fade   the same behind the list pages, where text is written straight onto it
The home screen's backdrop is stored with 256 colours (one byte a pixel).
"""
from pathlib import Path


THEMES = {
    "panels": {
        "name": "Starship Panels", "style": "panels", "font": "Antonio.ttf", "layout": "home",
        "primary": "#ff9900", "frame1": "#cc99cc", "frame2": "#9999ff", "block": "#ffcc99",
        "alert": "#cc6666", "text": "#ffcc99", "text2": "#9999cc", "success": "#99cc66",
        "deep": "#333366", "dim": "#666699",
    },
    "panels-blue": {
        "name": "Starship Panels Blue", "style": "panels", "font": "Antonio.ttf", "layout": "home",
        "primary": "#e8a33d", "frame1": "#5b7fc0", "frame2": "#9fb3d9", "block": "#8892a8",
        "alert": "#c95a2e", "text": "#d5e0f5", "text2": "#8892a8", "success": "#7fc29b",
        "deep": "#1e2a44", "dim": "#4a5670",
    },
    "bridge-1960s": {
        "name": "Starship Bridge 1960s", "style": "bridge", "font": "Michroma-Regular.ttf", "layout": "home",
        "primary": "#f0b323", "frame1": "#d6372a", "frame2": "#2f6fdc", "block": "#2fa35a",
        "alert": "#d6372a", "text": "#f2e8cc", "text2": "#a59f8e", "success": "#2fa35a",
        "deep": "#2e2e38", "dim": "#4a4a55",
    },
    "legend": {
        "name": "Legend", "style": "legend", "font": "NotoSerif-Bold.ttf", "layout": "home",
        "primary": "#e8c15a", "frame1": "#3f7d3a", "frame2": "#2c5a2e", "block": "#a8743a",
        "alert": "#b8432f", "text": "#f1e3b5", "text2": "#c2ae7e", "success": "#8fcc52",
        "deep": "#1d3320", "dim": "#55604a", "bg": "#0c1a0f",
    },
    "pocket": {
        "name": "Pocket", "style": "pocket", "font": "kernel", "layout": "home",
        "highlight": "#d8301e",       # the yellow primary can't be read as text on cream
        "primary": "#f8c030", "frame1": "#e3402c", "frame2": "#3a6bc4", "block": "#59b7e8",
        "alert": "#e3402c", "text": "#263248", "text2": "#66758c", "success": "#3ea84a",
        "deep": "#dfe5ef", "dim": "#a8b0c0", "bg": "#f4f0e6",
    },
    "zelda40": {
        "name": "Zelda 40th Anniversary", "style": "legend", "font": "NotoSerif-Bold.ttf", "layout": "home",
        "primary": "#f2c94c", "frame1": "#3c8c34", "frame2": "#2a6a2a", "block": "#b38a2e",
        "alert": "#c0452f", "text": "#f7edc6", "text2": "#d2c08a", "success": "#a4e060",
        "deep": "#12361a", "dim": "#55704a", "bg": "#0b2412",
        "backdrop": {"image": "zelda40/background.png", "fit": "cover", "scroll": 0,
                     "home_fade": 0.15, "page_fade": 0.62},
    },
    "pokemon": {
        "name": "Pokemon Generations", "style": "pocket", "font": "kernel", "layout": "home",
        "highlight": "#d8301e",       # the yellow primary can't be read as text on cream
        "primary": "#f8c030", "frame1": "#e3402c", "frame2": "#3a6bc4", "block": "#59b7e8",
        "alert": "#e3402c", "text": "#263248", "text2": "#56657c", "success": "#3ea84a",
        "deep": "#f8f8f8", "dim": "#a8b0c0", "bg": "#f4f0e6",
        "backdrop": {"image": "pokemon/panorama.png", "fit": "pixel", "y": 48, "page": (336, 40),
                     "scroll": 3, "home_fade": 0.0, "page_fade": 0.68},
    },
}

ART_DIR = Path(__file__).resolve().parent.parent.parent / "official-art"


def backdrop_path(theme):
    """The theme's backdrop picture, or None if it has none. (It may not exist.)"""
    b = theme.get("backdrop")
    return ART_DIR / b["image"] if b else None

DEFAULT = "panels"


def rgb(hex_colour):
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
