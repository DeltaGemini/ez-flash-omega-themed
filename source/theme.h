// Theme colours and layout. The GBA has 5 bits per channel: RGB(r,g,b) takes 0-31.
#ifndef THEME_H
#define THEME_H

// The palette (SP_PRIMARY, SP_FRAME1, ... SP_BLACK) and THEME_NAME come from the theme being
// built: tools/make_art.py writes theme_palette.h (roles described in tools/themes.py).
#include "theme_palette.h"

// List icons are drawn with this colour as see-through (it was white, the old text colour).
#define ICON_KEY     RGB(31, 0,31)

// With covers on, the SD list keeps to the left of the cover panel (which starts at x128)
#define COVER_LIST_CHARS 18
#define COVER_LIST_W     (COVER_LIST_CHARS * 6 + 1)

// A list row's text colour: black on the selection bar, the text colour elsewhere.
#define ROW_COLOR(row, selected) ((row) == (selected) ? gl_color_list_sel_text : gl_color_text)

#endif
