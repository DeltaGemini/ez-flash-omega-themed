"""The kernel's themes, after RetroManager's starship palettes (frontend/common/header.css).

Each colour has a role, used the same way in the artwork (tools/make_art.py) and by the
kernel (source/theme_palette.h, written by make_art.py):

  primary   selection bar, the lit tab, highlighted menu items, big titles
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
a striped rule under the header) or "legend" (gold-trimmed boxes on forest green, a serif).

layout is "list" (the SD list, with the cover panel when covers are on; the default) or
"carousel" (the selected game's logo or name in the middle, a strip of covers along the
bottom, left/right to move: source/carousel.c).
"""

THEMES = {
    "panels": {
        "name": "Starship Panels", "style": "panels", "font": "Antonio.ttf",
        "primary": "#ff9900", "frame1": "#cc99cc", "frame2": "#9999ff", "block": "#ffcc99",
        "alert": "#cc6666", "text": "#ffcc99", "text2": "#9999cc", "success": "#99cc66",
        "deep": "#333366", "dim": "#666699",
    },
    "panels-blue": {
        "name": "Starship Panels Blue", "style": "panels", "font": "Antonio.ttf",
        "primary": "#e8a33d", "frame1": "#5b7fc0", "frame2": "#9fb3d9", "block": "#8892a8",
        "alert": "#c95a2e", "text": "#d5e0f5", "text2": "#8892a8", "success": "#7fc29b",
        "deep": "#1e2a44", "dim": "#4a5670",
    },
    "bridge-1960s": {
        "name": "Starship Bridge 1960s", "style": "bridge", "font": "Michroma-Regular.ttf",
        "primary": "#f0b323", "frame1": "#d6372a", "frame2": "#2f6fdc", "block": "#2fa35a",
        "alert": "#d6372a", "text": "#f2e8cc", "text2": "#a59f8e", "success": "#2fa35a",
        "deep": "#2e2e38", "dim": "#4a4a55",
    },
    "legend": {
        "name": "Legend", "style": "legend", "font": "NotoSerif-Bold.ttf", "layout": "carousel",
        "primary": "#e8c15a", "frame1": "#3f7d3a", "frame2": "#2c5a2e", "block": "#a8743a",
        "alert": "#b8432f", "text": "#f1e3b5", "text2": "#c2ae7e", "success": "#8fcc52",
        "deep": "#1d3320", "dim": "#55604a", "bg": "#0c1a0f",
    },
}

DEFAULT = "panels"


def rgb(hex_colour):
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
