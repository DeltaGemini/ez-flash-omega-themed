// The carousel: how carousel themes (THEME_CAROUSEL, tools/themes.py) show the SD list.
//
// The selected game's wheel logo (or its name, large) fills the middle of the screen, with
// its system and size underneath; a strip of small covers runs along the bottom, the
// selected one in the middle, framed. Left/right move along it (the main loop swaps them
// with up/down for carousel themes). The pictures come from the folder's picture pack
// (pictures.c, made by tools/make_covers.py): a 160x60 logo, magenta see-through, and a
// 44x44 cover for each ROM.
#include <gba_base.h>
#include <string.h>
#include <stdio.h>

#include "ff.h"
#include "ezkernel.h"
#include "draw.h"

#if THEME_CAROUSEL

extern FM_FILE_FS pFilename_buffer[];
extern FM_Folder_FS pFolder[];
extern u32 folder_total;
extern u32 game_total_SD;
extern const unsigned char gImage_SD[];
#include "images/THUMBDIR.h"     // only carousel themes have these two pictures
#include "images/THUMBNONE.h"
extern const unsigned char ASC_DATA[];

// Layout (the artwork in make_art.py's carousel_page() is drawn to match)
#define STAGE_Y     21          // the middle area: y21-105, redrawn from the background
#define STAGE_H     85
#define WHEEL_X     40
#define WHEEL_Y     24
#define WHEEL_W     160
#define WHEEL_H     60
#define INFO_Y      90          // system and size
#define STRIP_Y     107         // the strip: y107-159
#define THUMB       44
#define THUMB_Y     111
#define SLOTS       5           // covers on screen; the selected one is in the middle
#define SLOT_STEP   46
#define MID_X       98          // x of the middle cover
#define THUMB_FILE  (8 + THUMB * THUMB * 2)

#define WHEEL_BUF   ((u8*)pReadCache + RC_LOGO)
#define THUMB_BUF(i) ((u8*)pReadCache + RC_THUMBS + (i) * THUMB_FILE)

// A small cache of covers, so moving one step reads one cover, not five. Emptied when the
// folder changes (Carousel_forget); pReadCache is shared with other screens, so each cover
// is checked against its checksum before it is used again.
static s32 cache_item[SLOTS] = { -1, -1, -1, -1, -1 };
static u8 cache_found[SLOTS];
static u32 cache_sum[SLOTS];

void Carousel_forget(void)
{
	u32 i;
	for(i = 0; i < SLOTS; i++) cache_item[i] = -1;
}

static u32 Total(void) { return folder_total + game_total_SD; }

static const char *Name_of(u32 idx, u32 *is_dir)
{
	*is_dir = idx < folder_total;
	return (const char*)(*is_dir ? pFolder[idx].filename : pFilename_buffer[idx - folder_total].filename);
}

// The cover for item idx: a pointer to its pixels, or 0 if it has none.
static u16 *Thumb(u32 idx, u32 sel)
{
	u32 i, is_dir, victim = 0, far = 0;
	const char *name = Name_of(idx, &is_dir);
	if(is_dir) return 0;
	for(i = 0; i < SLOTS; i++)
		if(cache_item[i] == (s32)idx) {
			if(!cache_found[i]) return 0;
			if(Sum32(THUMB_BUF(i), THUMB_FILE) == cache_sum[i]) return (u16*)(THUMB_BUF(i) + 8);
			victim = i;                       // overwritten since: read it again
			goto load;
		}
	for(i = 0; i < SLOTS; i++) {          // reuse an empty slot, or the one farthest away
		u32 d;
		if(cache_item[i] < 0) { victim = i; break; }
		d = cache_item[i] > (s32)sel ? cache_item[i] - sel : sel - cache_item[i];
		if(d > far) { far = d; victim = i; }
	}
load:
	cache_item[victim] = idx;
	cache_found[victim] = Pictures_load(name, PIC_THUMB, THUMB_BUF(victim), THUMB, THUMB);
	if(!cache_found[victim]) return 0;
	cache_sum[victim] = Sum32(THUMB_BUF(victim), THUMB_FILE);
	return (u16*)(THUMB_BUF(victim) + 8);
}

// Text at twice the size of the 6x12 font (ASCII only): 12x24 per character.
static void Text2x(const char *s, u32 x, u32 y, u16 colour)
{
	u16 *v = VideoBuffer;
	for(; *s && x + 12 <= 240; s++, x += 12) {
		const u8 *g = &ASC_DATA[(u8)*s * 12];
		u32 row, bit;
		for(row = 0; row < 12; row++)
			for(bit = 0; bit < 8; bit++)
				if(g[row] & (0x80 >> bit)) {
					u16 *p = v + (y + row * 2) * 240 + x + bit * 2;
					p[0] = p[1] = p[240] = p[241] = colour;
				}
	}
}

static u32 Is_ascii(const char *s)
{
	for(; *s; s++) if((u8)*s >= 0x80) return 0;
	return 1;
}

// No logo: the title, large if it is plain ASCII, on up to two lines.
static void Show_name(const char *name)
{
	char title[128], line[24];
	u32 n;
	Clean_title(title, sizeof title, name);
	if(Is_ascii(title)) {
		n = Split_title(title, line, 18);
		if(title[n]) {
			Text2x(line, (240 - strlen(line) * 12) / 2, 30, SP_HIGHLIGHT);
			Copy_text(line, title + n, 18);
			Text2x(line, (240 - strlen(line) * 12) / 2, 58, SP_HIGHLIGHT);
		}
		else
			Text2x(line, (240 - strlen(line) * 12) / 2, 44, SP_HIGHLIGHT);
	}
	else {
		n = Split_title(title, line, 36);
		DrawHZText12(line, 0, (240 - strlen(line) * 6) / 2, 44, SP_HIGHLIGHT, 1);
		if(title[n]) {
			Copy_text(line, title + n, 36);
			DrawHZText12(line, 0, (240 - strlen(line) * 6) / 2, 60, SP_HIGHLIGHT, 1);
		}
	}
}

static void Show_stage(u32 sel)
{
	char info[40], size[20];
	char *p = size;
	u32 is_dir;
	const char *name;

	ClearWithBG((u16*)gImage_SD, 0, STAGE_Y, 240, STAGE_H, 1);
	if(Total() == 0) {
		Text2x("No games", (240 - 8 * 12) / 2, 44, SP_TEXT2);
		return;
	}
	name = Name_of(sel, &is_dir);
	if(!is_dir && Pictures_load(name, PIC_LOGO, WHEEL_BUF, WHEEL_W, WHEEL_H))
		DrawPic((u16*)(WHEEL_BUF + 8), WHEEL_X, WHEEL_Y, WHEEL_W, WHEEL_H, 1, ICON_KEY, 1);
	else
		Show_name(name);
	if(is_dir)
		strcpy(info, "FOLDER");
	else {
		Get_file_size(sel - folder_total, size);
		while(*p == ' ') p++;
		sprintf(info, "%s   %s", System_label(name), p);
	}
	DrawHZText12(info, 0, (240 - strlen(info) * 6) / 2, INFO_Y, SP_TEXT2, 1);
}

static void Show_strip(u32 sel)
{
	s32 k;
	u32 total = Total();
	ClearWithBG((u16*)gImage_SD, 0, STRIP_Y, 240, 160 - STRIP_Y, 1);
	for(k = -(SLOTS / 2); k <= SLOTS / 2; k++) {
		s32 idx = (s32)sel + k;
		u32 x = MID_X + k * SLOT_STEP, is_dir;
		u16 *pic;
		if(idx < 0 || idx >= (s32)total) continue;
		if(k == 0) Clear(x - 2, THUMB_Y - 2, THUMB + 4, THUMB + 4, SP_HIGHLIGHT, 1);
		pic = Thumb(idx, sel);
		if(!pic) {
			Name_of(idx, &is_dir);
			pic = (u16*)(is_dir ? gImage_THUMBDIR : gImage_THUMBNONE);
		}
		DrawPic(pic, x, THUMB_Y, THUMB, THUMB, 0, 0, 1);
	}
}

void Show_carousel(u32 show_offset, u32 file_select, u32 full)
{
	u32 sel = show_offset + file_select;
	(void)full;           // a full redraw (also each step past the first ten) keeps the cache
	Show_stage(sel);
	Show_strip(sel);
}

#else
void Show_carousel(u32 show_offset, u32 file_select, u32 full) {}
void Carousel_forget(void) {}
#endif
