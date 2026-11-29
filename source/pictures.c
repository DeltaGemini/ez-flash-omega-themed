// The game library: /media/omega/library.pak, made by tools/make_covers.py (its opening
// comment describes the format). It holds every ROM's pictures and the home screen's rows.
//
// Finding files by name among hundreds of long names is slow on the GBA, so the library is
// opened once and its index kept in pReadCache (RC_INDEX, RC_GAMES); a picture is then a seek
// and a read. pReadCache is shared with other screens, so the index carries a checksum and is
// read again if anything has written over it.
#include <gba_base.h>
#include <string.h>

#include "ff.h"
#include "ezkernel.h"

#define LIBRARY_PATH  "/media/omega/library.pak"
#define MAX_PICTURES  512
#define MAX_ROWS      8
#define MAX_GAMES     512
#define PICS          ((PAK_ENTRY*)(pReadCache + RC_INDEX))
#define ROWS          ((LIB_ROW*)(pReadCache + RC_GAMES))
#define GAMES         ((LIB_GAME*)(pReadCache + RC_GAMES + MAX_ROWS * sizeof(LIB_ROW)))

typedef struct { u32 hash; u32 off[5]; } PAK_ENTRY;

static FIL lib;
static u8 lib_open;
static u8 lib_tried;          // looked for it since the last Pictures_forget
static u32 n_pics, n_rows, n_games;
static u32 sum_pics, sum_games;

u32 Sum32(const void *p, u32 bytes)
{
	const u32 *w = p;
	u32 s = 0x9E3779B9, i;
	for(i = 0; i < bytes / 4; i++) s = (s << 5) + s + w[i];
	return s;
}

// 32-bit FNV-1a of a file name as FatFs gives it (make_covers.py hashes the same bytes)
u32 Name_hash(const char *s)
{
	u32 h = 0x811C9DC5;
	for(; *s; s++) h = (h ^ (u8)*s) * 0x01000193;
	return h;
}

// Forget the index: it is read again (and the file reopened) when next needed.
void Pictures_forget(void)
{
	lib_tried = 0;
}

static u32 games_bytes(void) { return MAX_ROWS * sizeof(LIB_ROW) + n_games * sizeof(LIB_GAME); }

// The library's index, read if it isn't there (or was overwritten). 0 if there's no library.
static u32 Library_ready(void)
{
	UINT got;
	u8 head[16];
	if(lib_tried) {
		if(!lib_open) return 0;
		if(Sum32(PICS, n_pics * sizeof(PAK_ENTRY)) == sum_pics && Sum32(ROWS, games_bytes()) == sum_games)
			return 1;
	}
	lib_tried = 1;
	if(lib_open) { f_close(&lib); lib_open = 0; }
	n_pics = n_rows = n_games = 0;
	if(f_open(&lib, LIBRARY_PATH, FA_READ) != FR_OK) return 0;
	if(f_read(&lib, head, 16, &got) != FR_OK || got != 16 || memcmp(head, "RMLB", 4) != 0 ||
	   *(u16*)(head + 4) != 2) {
		f_close(&lib);
		return 0;
	}
	n_pics = *(u16*)(head + 6);
	n_rows = *(u16*)(head + 8);
	n_games = *(u16*)(head + 10);
	if(n_pics > MAX_PICTURES || n_rows > MAX_ROWS || n_games > MAX_GAMES ||
	   f_read(&lib, PICS, n_pics * sizeof(PAK_ENTRY), &got) != FR_OK || got != n_pics * sizeof(PAK_ENTRY) ||
	   f_read(&lib, ROWS, n_rows * sizeof(LIB_ROW), &got) != FR_OK || got != n_rows * sizeof(LIB_ROW) ||
	   f_read(&lib, GAMES, n_games * sizeof(LIB_GAME), &got) != FR_OK || got != n_games * sizeof(LIB_GAME)) {
		n_pics = n_rows = n_games = 0;
		f_close(&lib);
		return 0;
	}
	memset(ROWS + n_rows, 0, (MAX_ROWS - n_rows) * sizeof(LIB_ROW));
	sum_pics = Sum32(PICS, n_pics * sizeof(PAK_ENTRY));
	sum_games = Sum32(ROWS, games_bytes());
	lib_open = 1;
	return 1;
}

// Picture `kind` (PIC_...) of the ROM whose name hashes to hash, into buf; 1 if it is there
// and is w x h (pixels from buf + 8).
u32 Pictures_load_hash(u32 hash, u32 kind, u8 *buf, u16 w, u16 h)
{
	UINT got;
	u32 lo = 0, hi, size = 8 + (u32)w * h * 2;
	if(!Library_ready() || n_pics == 0) return 0;
	hi = n_pics;
	while(lo < hi) {                          // the index is sorted by hash
		u32 mid = (lo + hi) / 2;
		if(PICS[mid].hash < hash) lo = mid + 1; else hi = mid;
	}
	if(lo >= n_pics || PICS[lo].hash != hash || PICS[lo].off[kind] == 0) return 0;
	if(f_lseek(&lib, PICS[lo].off[kind]) != FR_OK) return 0;
	if(f_read(&lib, buf, size, &got) != FR_OK || got != size) return 0;
	return memcmp(buf, "RMCV", 4) == 0 && *(u16*)(buf + 4) == w && *(u16*)(buf + 6) == h;
}

u32 Pictures_load(const char *filename, u32 kind, u8 *buf, u16 w, u16 h)
{
	return Pictures_load_hash(Name_hash(filename), kind, buf, w, h);
}

// The home screen's rows (GBA, GB/GBC, NES...) and their games; returns how many rows.
u32 Library_rows(LIB_ROW **rows, LIB_GAME **games)
{
	if(!Library_ready()) return 0;
	*rows = ROWS;
	*games = GAMES;
	return n_rows;
}

// A string from the library (a game's path or title), into buf (max bytes with the NUL).
u32 Library_string(u32 off, char *buf, u32 max)
{
	UINT got;
	u32 i;
	buf[0] = 0;
	if(!Library_ready() || f_lseek(&lib, off) != FR_OK) return 0;
	if(f_read(&lib, buf, max - 1, &got) != FR_OK) return 0;
	buf[got] = 0;
	for(i = 0; i < got && buf[i]; i++) ;
	buf[i] = 0;
	return i;
}
