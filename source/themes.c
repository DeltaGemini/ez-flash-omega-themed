// Theme picker (L+SELECT in the SD list).
//
// A theme is a whole kernel: any Omega kernel file (.bin) in /THEMES. Picking one checks it
// really is an Omega kernel, keeps the current /ezkernel.bin as /ezkernel_prev.bin, and
// copies the theme to /ezkernel.bin. The cart's boot loader installs it the next time the
// GBA is switched on with R held; the kernel can't install itself.
#include <gba_base.h>
#include <gba_input.h>
#include <gba_systemcalls.h>
#include <stdio.h>
#include <string.h>

#include "ff.h"
#include "ezkernel.h"
#include "draw.h"

extern const unsigned char gImage_RECENTLY[];
extern FIL gfile;

#define THEME_DIR     "/THEMES"
#define MAX_THEMES    64
#define NAME_LEN      100
#define ROWS          10
#define KERNEL_MIN    0x10000
#define KERNEL_MAX    0x400000     // 4 MB; Omega kernels are about 1.4 MB
#define CHUNK         0x10000      // copy buffer: the first half of pReadCache

// Work RAM is full, so the names live in pReadCache's last 16 KB (layout in ezkernel.h),
// clear of the copy buffer. Covers and the carousel use that area too: whoever opens the
// picker redraws everything afterwards.
typedef struct { char name[NAME_LEN]; } THEME_ENTRY;
#define themes ((THEME_ENTRY*)(pReadCache + RC_THEMES))

static int ends_with_bin(const char *s)
{
	u32 n = strlen(s);
	return n > 4 && !strcasecmp(s + n - 4, ".bin");
}

static u32 Read_themes(void)
{
	DIR dir;
	FILINFO fi;
	u32 n = 0, i, j;
	if(f_opendir(&dir, THEME_DIR) != FR_OK) return 0;
	while(n < MAX_THEMES) {
		if(f_readdir(&dir, &fi) != FR_OK || fi.fname[0] == 0) break;
		if(fi.fattrib & (AM_DIR | AM_HID | AM_SYS)) continue;
		if(!ends_with_bin(fi.fname) || strlen(fi.fname) >= NAME_LEN) continue;
		strcpy(themes[n++].name, fi.fname);
	}
	f_closedir(&dir);
	for(i = 1; i < n; i++)            // sort by name
		for(j = i; j > 0 && strcasecmp(themes[j - 1].name, themes[j].name) > 0; j--) {
			THEME_ENTRY t = themes[j]; themes[j] = themes[j - 1]; themes[j - 1] = t;
		}
	return n;
}

// The screen: the Recently-played background with our own title, and a message area.
static void Theme_screen(const char *title)
{
	DrawPic((u16*)gImage_RECENTLY, 0, 0, 240, 160, 0, 0, 1);
	DrawHZText12((char*)title, 0, (240 - strlen(title) * 6) / 2, 4, gl_color_text, 1);
}

static void Message(u32 line, const char *s, u16 colour)
{
	Clear(0, 20 + line * 14, 240, 13, SP_BLACK, 1);
	DrawHZText12((char*)s, 39, 3, 20 + line * 14, colour, 1);
}

static u16 Wait_key(u16 mask)
{
	while(1) {
		VBlankIntrWait();
		scanKeys();
		u16 k = keysDown() & mask;
		if(k) return k;
	}
}

static void Show_name(char *out, const char *file, u32 max)   // without ".bin"
{
	u32 n = strlen(file) - 4;
	if(n > max) n = max;
	memcpy(out, file, n);
	out[n] = 0;
}

static void Draw_list(u32 total, u32 top, u32 sel)
{
	char name[40];
	u32 i;
	Clear(0, 20, 240, 140, SP_BLACK, 1);
	for(i = 0; i < ROWS && top + i < total; i++) {
		u32 y = 20 + i * 14;
		if(top + i == sel) Clear(0, y, 240, 13, gl_color_selectBG_sd, 1);
		Show_name(name, themes[top + i].name, 39);
		DrawHZText12(name, 0, 3, y, ROW_COLOR(top + i, sel), 1);
	}
}

// 0 if the file is an Omega kernel: right size, "ezkernel" title, GBA header check byte.
static const char *Check_kernel(const char *path, u32 *size)
{
	u8 h[0xC0];
	UINT got;
	u32 i;
	u8 sum = 0;
	if(f_open(&gfile, path, FA_READ) != FR_OK) return "Can't open the file.";
	*size = f_size(&gfile);
	FRESULT r = f_read(&gfile, h, sizeof h, &got);
	f_close(&gfile);
	if(r != FR_OK || got != sizeof h) return "Can't read the file.";
	if(*size < KERNEL_MIN || *size > KERNEL_MAX) return "Wrong size for a kernel.";
	if(memcmp(h + 0xA0, "ezkernel", 8) != 0) return "Not an Omega kernel.";
	if(h[0xB2] != 0x96) return "Not a GBA program.";
	for(i = 0xA0; i <= 0xBC; i++) sum -= h[i];
	if((u8)(sum - 0x19) != h[0xBD]) return "Header check failed.";
	return 0;
}

// Copy to /ezkernel.tmp, then swap it in, keeping the old kernel as /ezkernel_prev.bin.
static const char *Stage_kernel(const char *path, u32 size)
{
	FIL out;
	UINT got, put;
	u32 done = 0;
	char msg[40];
	if(f_open(&gfile, path, FA_READ) != FR_OK) return "Can't open the theme.";
	if(f_open(&out, "/ezkernel.tmp", FA_CREATE_ALWAYS | FA_WRITE) != FR_OK) {
		f_close(&gfile);
		return "Can't write to the card.";
	}
	while(done < size) {
		u32 n = size - done > CHUNK ? CHUNK : size - done;
		if(f_read(&gfile, pReadCache, n, &got) != FR_OK || got != n ||
		   f_write(&out, pReadCache, n, &put) != FR_OK || put != n) {
			f_close(&gfile); f_close(&out); f_unlink("/ezkernel.tmp");
			return "Copy failed: card full or faulty?";
		}
		done += n;
		sprintf(msg, "Copying... %lu%%", done * 100 / size);
		Message(3, msg, gl_color_text);
	}
	f_close(&gfile);
	if(f_close(&out) != FR_OK) { f_unlink("/ezkernel.tmp"); return "Copy failed."; }
	f_unlink("/ezkernel_prev.bin");
	f_rename("/ezkernel.bin", "/ezkernel_prev.bin");     // there may be none
	if(f_rename("/ezkernel.tmp", "/ezkernel.bin") != FR_OK) return "Couldn't name it ezkernel.bin.";
	return 0;
}

void Theme_picker(void)
{
	u32 total = Read_themes();
	u32 sel = 0, top = 0;
	char path[sizeof(THEME_DIR) + NAME_LEN + 1];
	char name[40];
	const char *err;
	u32 size;

	setRepeat(10, 3);
	Theme_screen("Themes");
	if(total == 0) {
		Message(0, "No themes found.", gl_color_text);
		Message(2, "Put Omega kernel files (.bin)", SP_TEXT2);
		Message(3, "in the THEMES folder.", SP_TEXT2);
		Message(9, "B: back", SP_TEXT2);
		Wait_key(KEY_B | KEY_A);
		return;
	}
	Draw_list(total, top, sel);
	while(1) {
		VBlankIntrWait();
		scanKeys();
		u16 down = keysDown(), rep = keysDownRepeat();
		u32 old = sel;
		if(down & KEY_B) return;
		if((rep & KEY_DOWN) && sel + 1 < total) sel++;
		if((rep & KEY_UP) && sel > 0) sel--;
		if(rep & KEY_RIGHT) sel = (sel + ROWS < total) ? sel + ROWS : total - 1;
		if(rep & KEY_LEFT) sel = (sel > ROWS) ? sel - ROWS : 0;
		if(sel != old) {
			if(sel < top) top = sel;
			if(sel >= top + ROWS) top = sel - ROWS + 1;
			Draw_list(total, top, sel);
		}
		if(!(down & KEY_A)) continue;

		sprintf(path, "%s/%s", THEME_DIR, themes[sel].name);
		Show_name(name, themes[sel].name, 39);
		Theme_screen("Change theme");
		Message(0, name, SP_PRIMARY);
		err = Check_kernel(path, &size);
		if(err) {
			Message(2, err, SP_ALERT);
			Message(3, "This file can't be used as a theme.", SP_TEXT2);
			Message(9, "B: back", SP_TEXT2);
			Wait_key(KEY_B | KEY_A);
			Theme_screen("Themes");
			Draw_list(total, top, sel);
			continue;
		}
		Message(2, "Get it ready to install?", gl_color_text);
		Message(9, "A: yes      B: no", SP_TEXT2);
		if(Wait_key(KEY_A | KEY_B) & KEY_B) {
			Theme_screen("Themes");
			Draw_list(total, top, sel);
			continue;
		}
		Message(9, "", gl_color_text);
		err = Stage_kernel(path, size);
		if(err) {
			Message(3, err, SP_ALERT);
			Message(4, "Your current kernel is unchanged.", SP_TEXT2);
		}
		else {
			Message(3, "Ready.", SP_SUCCESS);
			Message(5, "To install it: switch off, then", gl_color_text);
			Message(6, "hold R while switching on.", gl_color_text);
			Message(8, "Old kernel kept: ezkernel_prev.bin", SP_TEXT2);
		}
		Message(9, "B: back", SP_TEXT2);
		Wait_key(KEY_B | KEY_A);
		return;
	}
}
