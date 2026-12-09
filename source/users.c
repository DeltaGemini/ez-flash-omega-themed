// Users: each user has their own game saves, save backups and save states.
//
// The first user's are where the kernel always kept them, /SYSTEM/SAVER and /SYSTEM/RTS, so
// nothing moves when the cart gets users and an older kernel still finds them. Every other
// user is a folder, /SYSTEM/USERS/<name>/, with its own SAVER and RTS. Favourites, Recently
// played and each game's save type (.mde) are the cart's, not a user's: they stay in
// /SYSTEM/SAVER whoever is playing.
//
// /SYSTEM/users.txt names the first user and says who is playing:
//   first=<name>
//   active=<name>
//
// Only where a game's save and save state are opened (ezkernel.c, GBApatch.c) asks which user
// is playing, so switching user between games can't send a save to the wrong folder: the cart
// writes a save straight into the file the kernel opened for it when the game started.
//
// On a home theme (home.c) the SYSTEM row's Users tile lists the users: A switches, SELECT
// renames, the last line makes a new one. Names are typed on Keyboard(); the first user is
// asked for a name the first time the home screen opens.
#include <gba_base.h>
#include <gba_input.h>
#include <gba_systemcalls.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>

#include "ff.h"
#include "ezkernel.h"
#include "draw.h"

#define USERS_FILE   "/SYSTEM/users.txt"
#define USERS_DIR    "/SYSTEM/USERS"
#define MAX_USERS    32
#define LIST_ROWS    9

extern FIL gfile;
extern const unsigned char gImage_RECENTLY[];

static char first_name[USER_NAME_MAX + 1];    // the first user's name ("" until it's given one)
static char active_name[USER_NAME_MAX + 1];   // who is playing ("" or first_name: the first user)

// The list is only needed while its screen is open: it borrows the theme picker's part of
// pReadCache (ezkernel.h), clear of the favourites and the home screen's pictures.
typedef struct { char name[USER_NAME_MAX + 1]; } USER_ENTRY;
#define users ((USER_ENTRY*)(pReadCache + RC_THEMES))

static u32 Is_first(const char *name)
{
	return name[0] == 0 || !strcmp(name, first_name);
}

static void Copy_name(char *dst, const char *src)
{
	strncpy(dst, src, USER_NAME_MAX);
	dst[USER_NAME_MAX] = 0;
}

static u32 Save_users(void)
{
	f_mkdir("/SYSTEM");
	if(f_open(&gfile, USERS_FILE, FA_WRITE | FA_CREATE_ALWAYS) != FR_OK) return 0;
	f_printf(&gfile, "first=%s\nactive=%s\n", first_name, Is_first(active_name) ? first_name : active_name);
	return f_close(&gfile) == FR_OK;
}

static u32 User_folder_exists(const char *name)
{
	char path[64];
	FILINFO fi;
	sprintf(path, USERS_DIR "/%s", name);
	return f_stat(path, &fi) == FR_OK && (fi.fattrib & AM_DIR);
}

// Read users.txt (once, at start-up). A user whose folder has gone falls back to the first.
void Users_init(void)
{
	char line[64];
	first_name[0] = active_name[0] = 0;
	if(f_open(&gfile, USERS_FILE, FA_READ) == FR_OK) {
		while(f_gets(line, sizeof line, &gfile)) {
			u32 n = strlen(line);
			while(n && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = 0;
			if(!strncmp(line, "first=", 6)) Copy_name(first_name, line + 6);
			else if(!strncmp(line, "active=", 7)) Copy_name(active_name, line + 7);
		}
		f_close(&gfile);
	}
	if(!Is_first(active_name) && !User_folder_exists(active_name)) active_name[0] = 0;
}

u32 Users_named(void) { return first_name[0] != 0; }

const char *User_name(void)
{
	return Is_first(active_name) ? first_name : active_name;
}

// Make the playing user's folder `sub` (SAVER or RTS) the current folder, making it if it isn't
// there.
FRESULT User_chdir(const char *sub)
{
	char path[64];
	f_mkdir("/SYSTEM");
	if(Is_first(active_name)) {
		sprintf(path, "/SYSTEM/%s", sub);
	}
	else {
		f_mkdir(USERS_DIR);
		sprintf(path, USERS_DIR "/%s", active_name);
		f_mkdir(path);
		sprintf(path, USERS_DIR "/%s/%s", active_name, sub);
	}
	f_mkdir(path);
	return f_chdir(path);
}

#if THEME_HOME

// --- the screens -------------------------------------------------------------------------

static void Page(const char *title)
{
	DrawPic((u16*)gImage_RECENTLY, 0, 0, 240, 160, 0, 0, 1);
	DrawHZText12((char*)title, 0, (240 - strlen(title) * 6) / 2, 4, gl_color_text, 1);
	Clear(0, 20, 240, 140, SP_BG, 1);
}

static void Text(const char *s, u32 x, u32 y, u16 c)
{
	DrawHZText12((char*)s, (240 - x) / 6, x, y, c, 1);
}

static void Centre(const char *s, u32 y, u16 c)
{
	Text(s, (240 - strlen(s) * 6) / 2, y, c);
}

// --- the keyboard ------------------------------------------------------------------------

#define KEY_COLS   10
#define KEY_ROWS   4             // of letters and digits; then a row of four wide keys
#define KEY_W      22
#define KEY_H      16
#define KEY_X0     10
#define KEY_Y0     54
#define WIDE_W     55

static const char *const key_rows[2][KEY_ROWS] = {
	{ "ABCDEFGHIJ", "KLMNOPQRST", "UVWXYZ-_&!", "0123456789" },
	{ "abcdefghij", "klmnopqrst", "uvwxyz-_&!", "0123456789" },
};
enum { WIDE_CASE, WIDE_SPACE, WIDE_DEL, WIDE_OK };

static void Draw_key(u32 row, u32 col, u32 lower, u32 selected)
{
	u16 back = selected ? SP_PRIMARY : SP_DEEP, fore = selected ? SP_BLACK : SP_TEXT;
	char s[8];
	u32 x, y, w;
	if(row < KEY_ROWS) {
		x = KEY_X0 + col * KEY_W; y = KEY_Y0 + row * (KEY_H + 2); w = KEY_W - 2;
		s[0] = key_rows[lower][row][col]; s[1] = 0;
	}
	else {
		static const char *const wide[] = { "", "SPACE", "DEL", "OK" };
		x = KEY_X0 + col * WIDE_W; y = KEY_Y0 + KEY_ROWS * (KEY_H + 2) + 2; w = WIDE_W - 2;
		strcpy(s, col == WIDE_CASE ? (lower ? "ABC" : "abc") : wide[col]);
	}
	Clear(x, y, w, KEY_H, back, 1);
	Text(s, x + (w - strlen(s) * 6) / 2, y + 2, fore);
}

static void Draw_keys(u32 lower, u32 row, u32 col)
{
	u32 r, c;
	for(r = 0; r <= KEY_ROWS; r++)
		for(c = 0; c < (r < KEY_ROWS ? KEY_COLS : 4); c++)
			Draw_key(r, c, lower, r == row && c == col);
}

static void Draw_name(const char *name, const char *note)
{
	char s[USER_NAME_MAX + 2];
	u32 w = (USER_NAME_MAX + 1) * 6 + 8, x = (240 - w) / 2;
	sprintf(s, "%s_", name);
	Clear(x, 23, w, 16, SP_DEEP, 1);      // the name, then a line for what's wrong with it
	Text(s, x + 4, 25, SP_TEXT);
	Clear(0, 40, 240, 13, SP_BG, 1);
	if(note) Centre(note, 41, SP_ALERT);
}

// A name: whole, not blank, no space at either end (the SD card drops them), and no one
// else's (except, renaming, the user's own old one).
static const char *Name_problem(char *name, const char *own)
{
	u32 n = strlen(name), i, total;
	while(n && name[n - 1] == ' ') name[--n] = 0;
	for(i = 0; name[i] == ' '; i++) ;
	if(i) memmove(name, name + i, n - i + 1);
	if(!name[0]) return "Type a name";
	if(own && !strcasecmp(name, own)) return 0;
	if(first_name[0] && !strcasecmp(name, first_name)) return "That name is taken";
	total = 0;
	{
		DIR dir;
		FILINFO fi;
		if(f_opendir(&dir, USERS_DIR) == FR_OK) {
			while(f_readdir(&dir, &fi) == FR_OK && fi.fname[0] && total++ < 200)
				if((fi.fattrib & AM_DIR) && !strcasecmp(fi.fname, name)) { f_closedir(&dir); return "That name is taken"; }
			f_closedir(&dir);
		}
	}
	return 0;
}

// Type a name into name (USER_NAME_MAX letters at most). D-pad moves, A types, B deletes the
// last letter, SELECT changes case, START or OK finishes. B with nothing typed cancels, unless
// a name must be given (can_cancel 0). Returns 1 with a name, 0 if cancelled.
u32 Keyboard(const char *title, char *name, const char *own, u32 can_cancel)
{
	u32 row = 0, col = 0, lower = 0;
	const char *note = 0;
	Page(title);
	Centre("A type  B delete  SELECT abc  START done", 146, SP_TEXT2);
	Draw_name(name, 0);
	Draw_keys(lower, row, col);
	setRepeat(12, 4);
	while(1) {
		VBlankIntrWait();
		scanKeys();
		u16 down = keysDown(), rep = keysDownRepeat();
		u32 old_row = row, old_col = col, typed = 0, done = 0;
		u32 cols = row < KEY_ROWS ? KEY_COLS : 4;
		if(rep & KEY_RIGHT) col = (col + 1) % cols;
		else if(rep & KEY_LEFT) col = (col + cols - 1) % cols;
		else if(rep & KEY_DOWN) {
			if(row < KEY_ROWS - 1) row++;
			else if(row == KEY_ROWS - 1) { row = KEY_ROWS; col = col * 4 / KEY_COLS; }
			else { row = 0; col = col * KEY_COLS / 4 + 1; }
		}
		else if(rep & KEY_UP) {
			if(row == 0) { row = KEY_ROWS; col = col * 4 / KEY_COLS; }
			else if(row == KEY_ROWS) { row = KEY_ROWS - 1; col = col * KEY_COLS / 4 + 1; }
			else row--;
		}
		if(row != old_row || col != old_col) {
			Draw_key(old_row, old_col, lower, 0);
			Draw_key(row, col, lower, 1);
			continue;
		}
		if(down & KEY_SELECT) { lower ^= 1; Draw_keys(lower, row, col); continue; }
		if(down & KEY_START) done = 1;
		else if(down & KEY_B) {
			u32 n = strlen(name);
			if(n) { name[n - 1] = 0; typed = 1; }
			else if(can_cancel) return 0;
		}
		else if(rep & KEY_A) {
			u32 n = strlen(name);
			if(row < KEY_ROWS) {
				if(n < USER_NAME_MAX) { name[n] = key_rows[lower][row][col]; name[n + 1] = 0; typed = 1; }
			}
			else if(col == WIDE_CASE) { lower ^= 1; Draw_keys(lower, row, col); continue; }
			else if(col == WIDE_SPACE) {
				if(n && n < USER_NAME_MAX) { name[n] = ' '; name[n + 1] = 0; typed = 1; }
			}
			else if(col == WIDE_DEL) {
				if(n) { name[n - 1] = 0; typed = 1; }
			}
			else done = 1;
		}
		if(done) {
			note = Name_problem(name, own);
			if(!note) return 1;
			Draw_name(name, note);
		}
		else if(typed) Draw_name(name, 0);
	}
}

// --- the users screen --------------------------------------------------------------------

static u32 Read_users(void)
{
	DIR dir;
	FILINFO fi;
	u32 n = 1, i, j;
	Copy_name(users[0].name, first_name);
	if(f_opendir(&dir, USERS_DIR) == FR_OK) {
		while(n < MAX_USERS && f_readdir(&dir, &fi) == FR_OK && fi.fname[0]) {
			if(!(fi.fattrib & AM_DIR) || (fi.fattrib & (AM_HID | AM_SYS))) continue;
			if(strlen(fi.fname) > USER_NAME_MAX || !strcasecmp(fi.fname, first_name)) continue;
			Copy_name(users[n++].name, fi.fname);
		}
		f_closedir(&dir);
	}
	for(i = 2; i < n; i++)            // the first user first, then the rest by name
		for(j = i; j > 1 && strcasecmp(users[j - 1].name, users[j].name) > 0; j--) {
			USER_ENTRY t = users[j]; users[j] = users[j - 1]; users[j - 1] = t;
		}
	return n;
}

static void Draw_users(u32 total, u32 top, u32 sel)
{
	char s[40];
	u32 i;
	Clear(0, 20, 240, 126, SP_BG, 1);
	for(i = 0; i < LIST_ROWS && top + i <= total; i++) {
		u32 k = top + i, y = 22 + i * 14;
		u16 c = ROW_COLOR(k, sel);
		if(k == sel) Clear(0, y, 240, 13, gl_color_selectBG_sd, 1);
		if(k == total) strcpy(s, "+ New user");
		else sprintf(s, "%s%s", users[k].name, !strcmp(users[k].name, User_name()) ? "   (playing)" : "");
		Text(s, 6, y, k == sel ? c : (k == total ? SP_TEXT2 : c));
	}
}

static void Users_footer(const char *note)
{
	Clear(0, 146, 240, 14, SP_BG, 1);
	Centre(note ? note : "A play as  SELECT rename  B back", 146, note ? SP_ALERT : SP_TEXT2);
}

// The users screen, from the home screen's Users tile. Returns when B is pressed or a user
// is picked; the caller redraws.
void Users_screen(void)
{
	u32 total = Read_users(), sel = 0, top = 0, i;
	char name[USER_NAME_MAX + 1];
	for(i = 0; i < total; i++) if(!strcmp(users[i].name, User_name())) sel = i;
	setRepeat(10, 3);
redraw:
	if(sel < top) top = sel;
	if(sel >= top + LIST_ROWS) top = sel - LIST_ROWS + 1;
	Page("USERS");
	Draw_users(total, top, sel);
	Users_footer(0);
	while(1) {
		VBlankIntrWait();
		scanKeys();
		u16 down = keysDown(), rep = keysDownRepeat();
		u32 old = sel;
		if((rep & KEY_DOWN) && sel < total) sel++;
		if((rep & KEY_UP) && sel > 0) sel--;
		if(sel != old) {
			if(sel < top || sel >= top + LIST_ROWS) goto redraw;
			Draw_users(total, top, sel);
			continue;
		}
		if(down & KEY_B) return;
		if((down & KEY_A) && sel == total) {             // a new user
			name[0] = 0;
			if(Keyboard("NEW USER", name, 0, 1)) {
				char path[64];
				f_mkdir("/SYSTEM");
				f_mkdir(USERS_DIR);
				sprintf(path, USERS_DIR "/%s", name);
				if(f_mkdir(path) == FR_OK) {
					total = Read_users();
					for(i = 0; i < total; i++) if(!strcmp(users[i].name, name)) sel = i;
				}
			}
			goto redraw;
		}
		if(down & KEY_A) {                                  // play as this user
			Copy_name(active_name, sel == 0 ? "" : users[sel].name);
			if(!Save_users()) { Users_footer("Couldn't save who's playing"); continue; }
			return;
		}
		if((down & KEY_SELECT) && sel < total) {          // rename
			u32 playing = !strcmp(users[sel].name, User_name());
			Copy_name(name, users[sel].name);
			if(Keyboard("RENAME USER", name, users[sel].name, 1) && strcmp(name, users[sel].name)) {
				const char *problem = 0;
				if(sel == 0) {
					Copy_name(first_name, name);
					if(playing) active_name[0] = 0;
				}
				else {
					char from[64], to[64];
					sprintf(from, USERS_DIR "/%s", users[sel].name);
					sprintf(to, USERS_DIR "/%s", name);
					if(f_rename(from, to) != FR_OK) problem = "Couldn't rename the folder";
					else if(playing) Copy_name(active_name, name);
				}
				if(!problem && !Save_users()) problem = "Couldn't save the new name";
				total = Read_users();
				for(i = 0; i < total; i++) if(!strcmp(users[i].name, name)) sel = i;
				if(problem) { if(sel < top) top = sel; Page("USERS"); Draw_users(total, top, sel); Users_footer(problem); continue; }
			}
			goto redraw;
		}
	}
}

// The first time the home screen opens: the first user's name.
void Users_name_first(void)
{
	char name[USER_NAME_MAX + 1] = "";
	while(!first_name[0]) {
		if(Keyboard("NAME THE FIRST USER", name, 0, 0)) {
			Copy_name(first_name, name);
			Save_users();
		}
	}
}

#endif
