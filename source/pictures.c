// Picture packs: each ROM folder's covers and logos in one file, media/omega/pictures.pak,
// made by tools/make_covers.py (its opening comment describes the format).
//
// Finding a file by name among hundreds of long names is slow on the GBA, so the pack is
// opened once per folder and its index kept in pReadCache (RC_INDEX); a picture is then a
// seek and a read. pReadCache is shared with other screens, so the index carries a checksum
// and is read again if anything has written over it.
#include <gba_base.h>
#include <string.h>

#include "ff.h"
#include "ezkernel.h"

extern FATFS EZcardFs;

#define PACK_PATH    "media/omega/pictures.pak"
#define MAX_ENTRIES  576                     // (0x20000 - RC_INDEX) / 16
#define INDEX        ((PAK_ENTRY*)(pReadCache + RC_INDEX))

typedef struct { u32 hash; u32 off[3]; } PAK_ENTRY;

static FIL pack;
static u8 pack_open;
static DWORD pack_dir = 0xFFFFFFFF;          // the folder the index belongs to
static u32 pack_count;                       // entries in the index (0: no pack here)
static u32 pack_sum;

u32 Sum32(const void *p, u32 bytes)
{
	const u32 *w = p;
	u32 s = 0x9E3779B9, i;
	for(i = 0; i < bytes / 4; i++) s = (s << 5) + s + w[i];
	return s;
}

// 32-bit FNV-1a of a file name as FatFs gives it (make_covers.py hashes the same bytes)
static u32 Name_hash(const char *s)
{
	u32 h = 0x811C9DC5;
	for(; *s; s++) h = (h ^ (u8)*s) * 0x01000193;
	return h;
}

void Pictures_forget(void)
{
	pack_dir = 0xFFFFFFFF;
}

// The current folder's index, read if it isn't there (or was overwritten).
static u32 Pictures_ready(void)
{
	UINT got;
	u8 head[8];
	if(pack_dir == EZcardFs.cdir && (pack_count == 0 || Sum32(INDEX, pack_count * 16) == pack_sum))
		return pack_count;
	if(pack_open) { f_close(&pack); pack_open = 0; }
	pack_dir = EZcardFs.cdir;
	pack_count = 0;
	if(f_open(&pack, PACK_PATH, FA_READ) != FR_OK) return 0;
	pack_open = 1;
	if(f_read(&pack, head, 8, &got) != FR_OK || got != 8 || memcmp(head, "RMPK", 4) != 0 ||
	   *(u16*)(head + 4) != 1 || *(u16*)(head + 6) > MAX_ENTRIES)
		return 0;
	u32 n = *(u16*)(head + 6);
	if(f_read(&pack, INDEX, n * 16, &got) != FR_OK || got != n * 16) return 0;
	pack_count = n;
	pack_sum = Sum32(INDEX, n * 16);
	return n;
}

// Load picture `kind` (PIC_COVER, PIC_THUMB, PIC_LOGO) of the ROM called filename in the
// current folder into buf; 1 if it is there and is w x h (pixels from buf + 8).
u32 Pictures_load(const char *filename, u32 kind, u8 *buf, u16 w, u16 h)
{
	UINT got;
	u32 n = Pictures_ready(), lo = 0, hi, size = 8 + (u32)w * h * 2;
	u32 hash = Name_hash(filename);
	if(n == 0) return 0;
	hi = n;
	while(lo < hi) {                          // the index is sorted by hash
		u32 mid = (lo + hi) / 2;
		if(INDEX[mid].hash < hash) lo = mid + 1; else hi = mid;
	}
	if(lo >= n || INDEX[lo].hash != hash || INDEX[lo].off[kind] == 0) return 0;
	if(f_lseek(&pack, INDEX[lo].off[kind]) != FR_OK) return 0;
	if(f_read(&pack, buf, size, &got) != FR_OK || got != size) return 0;
	return memcmp(buf, "RMCV", 4) == 0 && *(u16*)(buf + 4) == w && *(u16*)(buf + 6) == h;
}
