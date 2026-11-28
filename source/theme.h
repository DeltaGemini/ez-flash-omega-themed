// Starship Panels colours, after RetroManager's "panels" palette
// (frontend/common/header.css). The GBA has 5 bits per channel: RGB(r,g,b) takes 0-31.
// The artwork in art/ is drawn from the same palette by tools/make_art.py: keep them in step.
#ifndef THEME_H
#define THEME_H

#define SP_ORANGE    RGB(31,19, 0)   // #ff9900  --lc-a
#define SP_LILAC     RGB(25,19,25)   // #cc99cc  --lc-b
#define SP_PERI      RGB(19,19,31)   // #9999ff  --lc-c
#define SP_PEACH     RGB(31,25,19)   // #ffcc99  --lc-d, the text colour
#define SP_RED       RGB(25,12,12)   // #cc6666  --lc-e
#define SP_GREEN     RGB(19,25,12)   // #99cc66  --success
#define SP_VIOLET    RGB(19,19,25)   // #9999cc  --text-secondary
#define SP_DEEP      RGB( 6, 6,12)   // #333366  dark panel fill
#define SP_BLACK     RGB( 0, 0, 0)

// List icons are drawn with this colour as see-through (it was white, the old text colour).
#define ICON_KEY     RGB(31, 0,31)

// With covers on, the SD list keeps to the left of the cover panel (which starts at x128)
#define COVER_LIST_CHARS 18
#define COVER_LIST_W     (COVER_LIST_CHARS * 6 + 1)

// A list row's text colour: black on the selection bar, peach elsewhere.
#define ROW_COLOR(row, selected) ((row) == (selected) ? gl_color_list_sel_text : gl_color_text)

#endif
