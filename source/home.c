// The home screen: how home themes (THEME_HOME, tools/themes.py) open.
//
// Rows of covers, one under another: NOR (the games in the cart's flash), then the library's
// rows (GBA, GB/GBC, NES: tools/make_covers.py puts every game on the card in one, so there
// are no folders), then SYSTEM (Users, Recently played, Themes, Settings, Help, Files).
// The playing user's name is at the left of the header (users.c). The selected
// row is large, with the chosen game's title under it; the others are strips of small covers.
// Rows run off the screen: the row above the selected one stays in view at the top.
// Up/down change row, left/right move along it, L/R jump four, A picks, START opens
// Recently played, SELECT adds or removes a favourite.
//
// Favourites: SELECT on a GBA, GB or GBC game in a library row adds it to the NOR row, after
// the games in NOR; SELECT on a favourite there (or on the game again) takes it off. They are
// still started from the SD card, by path (GB and GBC games can't be written to NOR), and are
// kept in /SYSTEM/SAVER/Favourites.txt, a path a line, like Recently play.txt. Favourites
// have a corner tag on their covers.
//
// Home_screen() returns what was picked; ezkernel.c does it with the kernel's own code
// (a game is launched the way Recently played launches one, by its path).
//
// Themes with a backdrop (THEME_BG) draw the rows into Vcache, off the screen, with BG_KEY
// wherever the background shows, and Compose() puts that on the screen with the backdrop
// (HOMEBG, 256 colours) in the BG_KEY pixels. Every redraw then reaches the screen at once,
// and a backdrop wider than the screen (THEME_BG_SCROLL) pans along to its end and back:
// only its pixels are written again, a pixel every THEME_BG_SCROLL frames. The header is
// drawn straight onto the screen, as Clear() uses Vcache's first row for itself.
#include <gba_base.h>
#include <gba_input.h>
#include <gba_systemcalls.h>
#include <string.h>
#include <strings.h>
#include <stdio.h>

#include "ff.h"
#include "ezkernel.h"
#include "draw.h"

#if THEME_HOME

#include "images/HOMEHEAD.h"     // 240x16 header
#include "images/HOMELABELS.h"   // 36x14 each: NOR, GBA, GB/GBC, NES, SYSTEM, black on magenta
#include "images/HOMELABELS2.h"  // 36x12 each: the same in the row's colour, for slim rows
#include "images/HOMEICONS.h"    // 32x32 each: Users, Recently played, Themes, Settings, Help, Files
#include "images/HOMEICONS2.h"   // 16x16 each: the same, small

#if THEME_BG
#include "images/HOMEBG.h"       // the backdrop, THEME_BG_W x 144 from y16: a byte a pixel, and its colours
#define DRAW       0            // the rows are drawn into Vcache, then composed
#define BG_KEY     0x8000       // a pixel of the backdrop (no picture or colour sets this bit)
#define BG_PANS    (THEME_BG_SCROLL && THEME_BG_W > 240)
static s32 bg_off, bg_dir = 1;  // the backdrop's column at the screen's left, and its way
static u32 bg_tick;
static u16 bg_pal[256] IWRAM_DATA;   // its colours, copied here from the ROM (faster to read)

// Vcache's rows 16-159 onto the screen, the backdrop where they hold BG_KEY. all: 0 writes
// only the backdrop's pixels (the rest is on the screen already).
static void IWRAM_CODE Compose(u32 all)
{
	const u16 *pal = bg_pal;
	u32 x, y;
	for(y = 16; y < 160; y++) {
		const u16 *f = Vcache + y * 240;
		u16 *v = VideoBuffer + y * 240;
		const u8 *b = gImage_HOMEBG + (y - 16) * THEME_BG_W + bg_off;
		for(x = 0; x < 240; x++) {
			u16 c = f[x];
			if(c & BG_KEY) v[x] = pal[b[x]];
			else if(all) v[x] = c;
		}
	}
}
#else
#define DRAW       1            // straight onto the screen
#define BG_KEY     SP_BG
#define Compose(all)
#endif

extern FM_NOR_FS pNorFS[];
extern u32 game_total_NOR;
extern u32 gl_norOffset;

#define HEAD_H     17
#define BIG        64           // cover sizes: the selected row, the others
#define SLIM       20
#define BIG_H      81           // row heights (the big row has the title under its covers)
#define SLIM_H     25
#define LABEL_W    41
#define X0         46           // first cover
#define BIG_STEP   68
#define SLIM_STEP  24
#define NOR_SIZE   0x4000000    // the cart's NOR flash: 64 MB

#define MAX_FAVS   32
#define FAV_PATH   256
#define FAVS_FILE  "/SYSTEM/SAVER/Favourites.txt"
#define TAG        9            // the favourite tag on a big cover; 5 on a small one

#define BIG_BUF    ((u8*)pReadCache + RC_BIG)
#define SLIM_BUF   ((u8*)pReadCache + RC_SLIM)

enum { LBL_NOR, LBL_GBA, LBL_GBGBC, LBL_NES, LBL_SYSTEM, LBL_TEXT };
enum { ROW_NOR, ROW_LIB, ROW_SYSTEM };

typedef struct {
	u8 kind, label;
	u16 count, first;
	u16 colour;
	char text[8];
} HROW;

static const char *const sys_names[] = { "Users", "Recently played", "Themes", "Settings", "Help", "Files" };
static const u8 sys_actions[] = { 0, HOME_RECENT, HOME_THEMES, HOME_SETTINGS, HOME_HELP, HOME_FILES };
#define SYS_ITEMS 6
#define SYS_USERS 0             // opened here (users.c), not handed back to ezkernel.c
#define NAME_X    44            // the user's name in the header, clear of the theme's mark

static HROW rows[10];
static u32 n_rows;
static LIB_ROW *lib_rows;
static LIB_GAME *lib_games;
static u32 sel_row = 0;		// the NOR row when the kernel starts
static u16 sel_item[10];

// Work RAM is full, so the favourites' paths live in pReadCache (RC_FAVS), which other
// screens use too: they're read from the file again each time the home screen opens.
#define favs       ((char (*)[FAV_PATH])(pReadCache + RC_FAVS))
static u32 fav_hash[MAX_FAVS];   // the hash of each favourite's file name, as the library's
static u32 n_favs;
extern FIL gfile;
#define fav_file   gfile

static const char *Base_name(const char *path)
{
	const char *p = strrchr(path, '/');
	return p ? p + 1 : path;
}

static u32 fav_error;            // FatFs's answer when the file couldn't be read, to show

static void Read_favs(void)
{
	char line[FAV_PATH];
	FRESULT res;
	n_favs = 0;
	fav_error = 0;
	res = f_open(&fav_file, FAVS_FILE, FA_READ);
	if(res != FR_OK) {
		if(res != FR_NO_FILE && res != FR_NO_PATH) fav_error = res;   // none yet is fine
		return;
	}
	while(n_favs < MAX_FAVS && f_gets(line, sizeof line, &fav_file)) {
		u32 n = strlen(line);
		while(n && (line[n - 1] == '\n' || line[n - 1] == '\r' || line[n - 1] == ' ')) line[--n] = 0;
		if(line[0] != '/') continue;
		strcpy(favs[n_favs], line);
		fav_hash[n_favs] = Name_hash(Base_name(line));
		n_favs++;
	}
	f_close(&fav_file);
}

// Writes the file, then reads it back from the card and compares (the cart's sector writes
// report no errors, so this is the only way to know it's there). 0 if all is well, else a
// message for the header.
static const char *Save_favs(void)
{
	static char msg[40];
	char line[FAV_PATH];
	u32 i, n;
	FRESULT res;
	f_mkdir("/SYSTEM");
	f_mkdir("/SYSTEM/SAVER");
	res = f_open(&fav_file, FAVS_FILE, FA_WRITE | FA_CREATE_ALWAYS);
	if(res != FR_OK) { sprintf(msg, "NOT SAVED: OPEN ERROR %u", (unsigned)res); return msg; }
	for(i = 0; i < n_favs; i++)
		if(f_printf(&fav_file, "%s\n", favs[i]) < 0) { f_close(&fav_file); return "NOT SAVED: WRITE ERROR"; }
	res = f_close(&fav_file);
	if(res != FR_OK) { sprintf(msg, "NOT SAVED: CLOSE ERROR %u", (unsigned)res); return msg; }

	res = f_open(&fav_file, FAVS_FILE, FA_READ);
	if(res != FR_OK) { sprintf(msg, "CHECK: OPEN ERROR %u", (unsigned)res); return msg; }
	for(i = 0; f_gets(line, sizeof line, &fav_file); i++) {
		n = strlen(line);
		while(n && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = 0;
		if(i >= n_favs || strcmp(line, favs[i])) break;
	}
	f_close(&fav_file);
	if(i != n_favs) { sprintf(msg, "CHECK FAILED AT LINE %u", (unsigned)i + 1); return msg; }
	return 0;
}

static s32 Fav_find(const char *path)
{
	u32 i;
	for(i = 0; i < n_favs; i++)
		if(!strcmp(favs[i], path)) return i;
	return -1;
}

static void Fav_remove(u32 k)
{
	for(; k + 1 < n_favs; k++) {
		strcpy(favs[k], favs[k + 1]);
		fav_hash[k] = fav_hash[k + 1];
	}
	n_favs--;
}

// GBA, GB and GBC games can be favourites
static u32 Fav_allowed(const char *path)
{
	const char *dot = strrchr(path, '.');
	return dot && (!strcasecmp(dot, ".gba") || !strcasecmp(dot, ".gb") || !strcasecmp(dot, ".gbc"));
}

static void Build_rows(void)
{
	u32 i, n = Library_rows(&lib_rows, &lib_games);
	n_rows = 0;
	rows[n_rows++] = (HROW){ ROW_NOR, LBL_NOR, game_total_NOR + n_favs, 0, SP_FRAME2, "NOR" };
	for(i = 0; i < n && n_rows < 9; i++) {
		HROW r = { ROW_LIB, LBL_TEXT, lib_rows[i].count, lib_rows[i].first, SP_FRAME1, "" };
		memcpy(r.text, lib_rows[i].label, 7);
		if(!strcmp(r.text, "GBA"))         { r.label = LBL_GBA;   r.colour = SP_PRIMARY; }
		else if(!strcmp(r.text, "GB/GBC")) { r.label = LBL_GBGBC; r.colour = SP_FRAME1; }
		else if(!strcmp(r.text, "NES"))    { r.label = LBL_NES;   r.colour = SP_ALERT; }
		rows[n_rows++] = r;
	}
	rows[n_rows++] = (HROW){ ROW_SYSTEM, LBL_SYSTEM, SYS_ITEMS, 0, SP_BLOCK, "SYSTEM" };
	if(sel_row >= n_rows) sel_row = n_rows - 1;
	for(i = 0; i < n_rows; i++)
		if(rows[i].count && sel_item[i] >= rows[i].count) sel_item[i] = rows[i].count - 1;
}

static void Draw_all(void);

static u32 Row_h(u32 r) { return r == sel_row ? BIG_H : SLIM_H; }

// The game's file name hash (for its pictures) and title
static u32 Item_hash(u32 r, u32 i)
{
	if(rows[r].kind == ROW_NOR)
		return i < game_total_NOR ? Name_hash((char*)pNorFS[i].filename) : fav_hash[i - game_total_NOR];
	return lib_games[rows[r].first + i].hash;
}

// 1 if the item is a favourite (going by its file name, so no path is read)
static u32 Item_fav(u32 r, u32 i)
{
	u32 k, h;
	if(rows[r].kind == ROW_NOR) return i >= game_total_NOR;
	if(rows[r].kind != ROW_LIB) return 0;
	h = lib_games[rows[r].first + i].hash;
	for(k = 0; k < n_favs; k++)
		if(fav_hash[k] == h) return 1;
	return 0;
}

static void Item_title(u32 r, u32 i, char *buf, u32 max)
{
	if(rows[r].kind == ROW_NOR && i >= game_total_NOR) Clean_title(buf, max, Base_name(favs[i - game_total_NOR]));
	else if(rows[r].kind == ROW_NOR) Clean_title(buf, max, (char*)pNorFS[i].filename);
	else if(rows[r].kind == ROW_LIB) Library_string(lib_games[rows[r].first + i].title, buf, max);
	else if(i == SYS_USERS) snprintf(buf, max, "Users: %s playing", User_name());
	else { strncpy(buf, sys_names[i], max - 1); buf[max - 1] = 0; }
}

static void Text_to(const char *s, u32 x, u32 y, u16 c, u8 direct)
{
	if(y + 12 <= 160 && x < 240) DrawHZText12((char*)s, (240 - x) / 6, x, y, c, direct);
}
#define Text(s, x, y, c) Text_to(s, x, y, c, DRAW)

// Over a backdrop, text under the covers goes on a plate
static void Plate_text(const char *s, u32 x, u32 y, u16 c)
{
#if THEME_BG
	u32 w = strlen(s) * 6 + 6;
	if(x + w > 243) w = 243 - x;
	Clear(x - 3, y - 2, w, 15, SP_DEEP, DRAW);
	Clear(x - 3, y + 12, w, 1, SP_BLOCK, DRAW);
#endif
	Text(s, x, y, c);
}

static u32 Isqrt(u32 v)
{
	u32 s = 0;
	while((s + 1) * (s + 1) <= v) s++;
	return s;
}

// A block with a rounded left side (THEME_ROUND is the radius; 0: square)
static void Round_block(u32 x, u32 y, u32 w, u32 h, u16 c)
{
	u32 r = THEME_ROUND, dy;
	Clear(x, y + r, w, h - 2 * r, c, DRAW);
	for(dy = 0; dy < r; dy++) {
		// the circle's half-width at this pixel row's centre, in half-pixels
		u32 a = 2 * (r - dy) - 1, in = r - (Isqrt(4 * r * r - a * a) + 1) / 2;
		Clear(x + in, y + dy, w - in, 1, c, DRAW);
		Clear(x + in, y + h - 1 - dy, w - in, 1, c, DRAW);
	}
}

static void Frame(u32 x, u32 y, u32 w, u32 h, u16 c)
{
	Clear(x, y, w, 1, c, DRAW);
	Clear(x, y + h - 1, w, 1, c, DRAW);
	Clear(x, y, 1, h, c, DRAW);
	Clear(x + w - 1, y, 1, h, c, DRAW);
}

static void Nor_bar(u32 x, u32 y, u32 w, u32 h, u16 back, u16 fill)
{
	u32 used = gl_norOffset > NOR_SIZE ? NOR_SIZE : gl_norOffset;
	u32 filled = w * (used >> 16) / (NOR_SIZE >> 16);     // in 64 KB units, to stay in 32 bits
	if(used && !filled) filled = 1;
	Clear(x, y, w, h, back, DRAW);
	if(filled) Clear(x, y, filled, h, fill, DRAW);
}

static void Label(u32 r, u32 y, u32 big)
{
	HROW *row = &rows[r];
	char num[8];
	if(big) {
		Round_block(0, y, LABEL_W, BIG_H - 1, row->colour);
		if(row->label != LBL_TEXT)
			DrawPic((u16*)(gImage_HOMELABELS + row->label * 36 * 14 * 2), 3, y + 3, 36, 14, 1, ICON_KEY, DRAW);
		else
			Text(row->text, 38 - strlen(row->text) * 6, y + 4, SP_BLACK);
		if(row->kind != ROW_SYSTEM) {
			sprintf(num, "%u", (unsigned)row->count);
			Text(num, 38 - strlen(num) * 6, y + BIG_H - 15, SP_BLACK);
		}
		if(row->kind == ROW_NOR) Nor_bar(8, y + BIG_H - 22, 29, 4, SP_BLACK, SP_TEXT);
	}
	else {
		Clear(0, y + 2, 4, SLIM_H - 4, row->colour, DRAW);
		if(row->label != LBL_TEXT)
			DrawPic((u16*)(gImage_HOMELABELS2 + row->label * 36 * 12 * 2), 3, y + 4, 36, 12, 0, 0, DRAW);
		else
			Text(row->text, 40 - strlen(row->text) * 6, y + 4, row->colour);
		if(row->kind == ROW_NOR) Nor_bar(10, y + 18, 29, 3, SP_DEEP, row->colour);
	}
}

// The favourite tag: a triangle in the cover's top right corner
static void Fav_tag(u32 x, u32 y, u32 w, u32 size)
{
	u32 d;
	for(d = 0; d < size; d++) Clear(x + w - size + d, y + d, size - d, 1, SP_ALERT, DRAW);
}

// No cover: the title, word-wrapped, in a framed tile
static void Placeholder(u32 r, u32 i, u32 x, u32 y)
{
	char title[64], line[12];
	u32 n = 0, l;
	Clear(x, y, BIG, BIG, SP_DEEP, DRAW);
	Frame(x, y, BIG, BIG, SP_BLOCK);
	Item_title(r, i, title, sizeof title);
	for(l = 0; l < 4 && title[n]; l++) {
		u32 k = Split_title(title + n, line, 10);
		Text(line, x + (BIG - strlen(line) * 6) / 2, y + 6 + l * 13, SP_TEXT);
		n += k;
	}
}

static void Cover_big(u32 r, u32 i, u32 x, u32 y, u32 selected)
{
	if(selected) Clear(x - 2, y - 2, BIG + 4, BIG + 4, SP_PRIMARY, DRAW);
	if(rows[r].kind == ROW_SYSTEM) {
		Clear(x, y, BIG, BIG, SP_DEEP, DRAW);
		Frame(x, y, BIG, BIG, SP_BLOCK);
		DrawPic((u16*)(gImage_HOMEICONS + i * 32 * 32 * 2), x + 16, y + 16, 32, 32, 1, ICON_KEY, DRAW);
	}
	else if(Pictures_load_hash(Item_hash(r, i), PIC_BIG, BIG_BUF, BIG, BIG))
		DrawPic((u16*)(BIG_BUF + 8), x, y, BIG, BIG, 0, 0, DRAW);
	else
		Placeholder(r, i, x, y);
	if(Item_fav(r, i)) Fav_tag(x, y, BIG, TAG);
}

static void Cover_slim(u32 r, u32 i, u32 x, u32 y)
{
	if(rows[r].kind == ROW_SYSTEM) {
		Clear(x, y, SLIM, SLIM, SP_DEEP, DRAW);
		DrawPic((u16*)(gImage_HOMEICONS2 + i * 16 * 16 * 2), x + 2, y + 2, 16, 16, 1, ICON_KEY, DRAW);
	}
	else if(Pictures_load_hash(Item_hash(r, i), PIC_SLIM, SLIM_BUF, SLIM, SLIM))
		DrawPic((u16*)(SLIM_BUF + 8), x, y, SLIM, SLIM, 0, 0, DRAW);
	else {
		Clear(x, y, SLIM, SLIM, SP_DEEP, DRAW);
		Frame(x, y, SLIM, SLIM, SP_BLOCK);
	}
	if(Item_fav(r, i)) Fav_tag(x, y, SLIM, 5);
}

static void Draw_row(u32 r, u32 y)
{
	u32 k, count = rows[r].count;
	char title[64];
	if(r == sel_row) {
		u32 sel = sel_item[r], first = sel ? sel - 1 : 0;   // the chosen cover second from the left
		Clear(0, y, 240, BIG_H, BG_KEY, DRAW);
		Label(r, y, 1);
		for(k = 0; k < 4 && first + k < count; k++) {
			u32 x = X0 + k * BIG_STEP;
			if(x >= 240) break;
			Cover_big(r, first + k, x, y + 2, first + k == sel);
		}
		if(count) {
			Item_title(r, sel, title, 33);
			Plate_text(title, X0, y + BIG + 5, SP_TEXT);
		}
		else if(rows[r].kind == ROW_NOR)
			Plate_text("No NOR games or favourites", X0, y + 26, SP_TEXT2);
		else
			Plate_text("No games", X0, y + 26, SP_TEXT2);
	}
	else {
		Clear(0, y, 240, SLIM_H, BG_KEY, DRAW);
		Label(r, y, 0);
		for(k = 0; k < 9 && k < count; k++) Cover_slim(r, k, X0 + k * SLIM_STEP, y + 3);
	}
}

static u32 Row_y(u32 r)          // on screen: rows above the one before the selected scroll off
{
	u32 i, y = HEAD_H, top = sel_row ? sel_row - 1 : 0;
	for(i = top; i < r; i++) y += Row_h(i) + 1;
	return y;
}

static void Header(void)
{
	char msg[40], *p = msg;
	HROW *row = &rows[sel_row];
	ClearWithBG((u16*)gImage_HOMEHEAD, NAME_X - 2, 0, 242 - NAME_X, 14, 1);
	Text_to(User_name(), NAME_X, 1, SP_TEXT, 1);
	if(row->kind == ROW_NOR) {
		u32 used = gl_norOffset > NOR_SIZE ? NOR_SIZE : gl_norOffset;
		p += sprintf(p, "%luM FREE  ", (NOR_SIZE - used) >> 20);
	}
	if(row->count) sprintf(p, "%s %02u/%02u", row->text, (unsigned)sel_item[sel_row] + 1, (unsigned)row->count);
	else sprintf(p, "%s", row->text);
	Text_to(msg, 238 - strlen(msg) * 6, 1, SP_TEXT2, 1);
}

// A message in the header, in place of the row's count (until the next move)
static void Header_msg(const char *msg)
{
	u32 x = 238 - strlen(msg) * 6;
	ClearWithBG((u16*)gImage_HOMEHEAD, NAME_X - 2, 0, 242 - NAME_X, 14, 1);
	if(NAME_X + strlen(User_name()) * 6 + 6 <= x) Text_to(User_name(), NAME_X, 1, SP_TEXT, 1);
	Text_to(msg, x, 1, SP_HIGHLIGHT, 1);
}

// SELECT: the selected game becomes a favourite, or stops being one
static void Toggle_fav(void)
{
	HROW *row = &rows[sel_row];
	u32 i = sel_item[sel_row];
	const char *msg;
	char path[FAV_PATH];
	s32 k;
	if(!row->count) return;
	if(row->kind == ROW_NOR) {
		if(i < game_total_NOR) return;      // a game in NOR: delete it from the game menu
		k = i - game_total_NOR;
	}
	else if(row->kind == ROW_LIB) {
		if(!Library_string(lib_games[row->first + i].path, path, sizeof path) || path[0] != '/')
			return;
		if(!Fav_allowed(path)) { Header_msg("GBA, GB AND GBC ONLY"); return; }
		k = Fav_find(path);
		if(k < 0) {
			if(n_favs >= MAX_FAVS) { Header_msg("FAVOURITES FULL"); return; }
			strcpy(favs[n_favs], path);
			fav_hash[n_favs] = Name_hash(Base_name(path));
			n_favs++;
		}
	}
	else return;
	if(k >= 0) Fav_remove(k);
	msg = Save_favs();
	if(!msg) msg = k >= 0 ? "FAVOURITE REMOVED" : "ADDED TO FAVOURITES";
	Build_rows();
	Draw_all();
	Header_msg(msg);
}

static void Draw_all(void)
{
	u32 r, top = sel_row ? sel_row - 1 : 0;
	DrawPic((u16*)gImage_HOMEHEAD, 0, 0, 240, 16, 0, 0, 1);
	Clear(0, 16, 240, 160 - 16, BG_KEY, DRAW);
	for(r = top; r < n_rows; r++) {
		u32 y = Row_y(r);
		if(y >= 160) break;
		Draw_row(r, y);
	}
	Compose(1);
	Header();
}

u32 Home_screen(char *path, u32 path_max, u32 *nor_index)
{
#if THEME_BG
	memcpy(bg_pal, gImage_HOMEBG_pal, sizeof bg_pal);
#endif
	if(!Users_named()) Users_name_first();
	Read_favs();
	Build_rows();
	setRepeat(10, 3);
	Draw_all();
	if(fav_error) {
		char msg[40];
		sprintf(msg, "FAVOURITES: ERROR %u", (unsigned)fav_error);
		Header_msg(msg);
	}
	while(1) {
		VBlankIntrWait();
#if THEME_BG && BG_PANS
		if(++bg_tick >= THEME_BG_SCROLL) {
			bg_tick = 0;
			bg_off += bg_dir;
			if(bg_off <= 0) { bg_off = 0; bg_dir = 1; }
			else if(bg_off >= THEME_BG_W - 240) { bg_off = THEME_BG_W - 240; bg_dir = -1; }
			Compose(0);
		}
#endif
		scanKeys();
		u16 down = keysDown(), rep = keysDownRepeat();
		HROW *row = &rows[sel_row];
		u32 old = sel_item[sel_row];
		if((rep & KEY_UP) && sel_row > 0) { sel_row--; Draw_all(); continue; }
		if((rep & KEY_DOWN) && sel_row + 1 < n_rows) { sel_row++; Draw_all(); continue; }
		if(row->count) {
			s32 step = (rep & KEY_RIGHT) ? 1 : (rep & KEY_LEFT) ? -1 : (rep & KEY_R) ? 4 : (rep & KEY_L) ? -4 : 0;
			s32 i = (s32)old + step;
			if(i < 0) i = 0;
			if(i >= row->count) i = row->count - 1;
			if((u32)i != old) {
				sel_item[sel_row] = i;
				Draw_row(sel_row, Row_y(sel_row));
				Compose(1);
				Header();
				continue;
			}
		}
		if(down & KEY_START) return HOME_RECENT;
		if(down & KEY_SELECT) { Toggle_fav(); continue; }
		if(!(down & KEY_A) || !row->count) continue;
		if(row->kind == ROW_SYSTEM && sel_item[sel_row] == SYS_USERS) {
			Users_screen();
			setRepeat(10, 3);
			Draw_all();
			continue;
		}
		if(row->kind == ROW_SYSTEM) return sys_actions[sel_item[sel_row]];
		if(row->kind == ROW_NOR && sel_item[sel_row] >= game_total_NOR) {
			const char *fav = favs[sel_item[sel_row] - game_total_NOR];
			FILINFO fi;
			if(strlen(fav) >= path_max) continue;
			if(f_stat(fav, &fi) != FR_OK) { Header_msg("NOT ON THE CARD"); continue; }
			strcpy(path, fav);
			return HOME_GAME;
		}
		if(row->kind == ROW_NOR) { *nor_index = sel_item[sel_row]; return HOME_NOR; }
		if(Library_string(lib_games[row->first + sel_item[sel_row]].path, path, path_max) && path[0] == '/')
			return HOME_GAME;
	}
}

#else
u32 Home_screen(char *path, u32 path_max, u32 *nor_index) { return HOME_FILES; }
#endif
