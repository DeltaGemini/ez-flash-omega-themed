/* Modified from the EZ-Flash Omega kernel K1.10 (https://github.com/ez-flash/omega-kernel,
   Apache License 2.0) for the Starship Panels kernel (https://github.com/DeltaGemini/ez-flash-omega-themed).
   The changes are described in CHANGES.md. */
//#ifndef	EZKERNEL_HEADER
//#define EZKERNEL_HEADER

#include "ff.h"

#define MAX_pReadCache_size 0x20000
// pReadCache while browsing (it is also the loader's buffer, so all of this is temporary).
// A theme has one layout, so the layouts' areas may overlap:
//   0x00000-0x12BFF  Vcache (off-screen drawing)
//   0x13000-0x15FFF  the game library's picture index (pictures.c; 512 x 24 bytes)
//   0x16000-0x177FF  the library's rows and games (home.c; 8 x 16 + 512 x 12 bytes)
//   list:      0x18000-0x1CE27  the selected game's 100x100 cover (Show_cover_panel)
//   carousel:  0x16000-0x1ABC7  five 44x44 covers;  0x1AC00-0x1F707  the 160x60 logo
//   home:      0x18000-0x1A007  a 64x64 cover;      0x1A100-0x1A427  a 20x20 cover
//   0x1C000-0x1D8FF  theme picker's names (only while it is open; pictures are forgotten after);
//                    the users screen's list (only while it is open)
//   0x1D900-0x1F8FF  home: the favourites' paths (32 x 256; read again whenever it opens)
#define RC_INDEX     0x13000
#define RC_GAMES     0x16000
#define RC_COVER     0x18000
#define RC_THUMBS    0x16000
#define RC_LOGO      0x1AC00
#define RC_BIG       0x18000
#define RC_SLIM      0x1A100
#define RC_THEMES    0x1C000
#define RC_FAVS      0x1D900
#define MAX_files     0x200
#define MAX_folder    0x100
#define MAX_NOR				0x40

#define MAX_path_len 0x100

#define FAT_table_size 0x400
#define FAT_table_SAV_offset 0x200
#define FAT_table_RTS_offset 0x300

#define DEBUG


#define VideoBuffer    (u16*)0x6000000
#define Vcache         (u16*)pReadCache
#define RGB(r,g,b) ((r)+(g<<5)+(b<<10))

#define PSRAMBase_S98			(u32)0x08800000
#define FlashBase_S98 		(u32)0x09000000
#define FlashBase_S98_end (u32)0x09800000

#define SAVE_sram_base (u32)0x0E000000
#define SRAMSaver		   (u32)0x0E000000


#define UNBCD(x) (((x) & 0xF) + (((x) >> 4) * 10))
#define _BCD(x) ((((x) / 10)<<4) + ((x) % 10))
#define _YEAR	0
#define _MONTH	1
#define _DAY	2
#define _WKD	3
#define _HOUR	4
#define _MIN	5
#define _SEC	6


typedef struct FM_NOR_FILE_SECT{////save to nor
	unsigned char filename[100];	
	u16 rompage ;
	u16 have_patch ;
	u16	have_RTS;
	u16 reserved;
	u32 filesize;
	u32 reserved2 ;
	char gamename[0x10];
} FM_NOR_FS;

typedef struct FM_Folder_SECT{
	unsigned char filename[100];	
} FM_Folder_FS;

typedef struct FM_FILE_SECT{
	unsigned char filename[100];
	u32 filesize;	
} FM_FILE_FS;


typedef enum {
	SD_list=0,
	NOR_list=1,
	SET_win=2,
	HELP=3,
}PAGE_NUM ;
//----------------------------
extern DWORD Get_NextCluster(	FFOBJID* obj,	DWORD clst);
extern DWORD ClustToSect(FATFS* fs,DWORD clst);
extern const unsigned char __attribute__((aligned(4)))gImage_SD[76800];
extern const unsigned char __attribute__((aligned(4)))gImage_NOR[76800];
extern const unsigned char __attribute__((aligned(4)))gImage_LOGO[76800];
extern const unsigned char __attribute__((aligned(4)))gImage_icons[1344];
extern const unsigned char __attribute__((aligned(4)))gImage_MENU[28160];

extern FM_NOR_FS pNorFS[MAX_NOR]EWRAM_BSS;
extern u8 pReadCache [MAX_pReadCache_size]EWRAM_BSS;
extern u8 __attribute__((aligned(4)))GAMECODE[4];


extern u16 gl_reset_on;
extern u16 gl_rts_on;
extern u16 gl_sleep_on;
extern u16 gl_cheat_on;


extern u16 gl_color_selected;
extern u16 gl_color_text;
extern u16 gl_color_selectBG_sd;
extern u16 gl_color_selectBG_nor;
extern u16 gl_color_MENU_btn;
extern u16 gl_color_cheat_count;
extern u16 gl_color_cheat_black;
extern u16 gl_color_NORFULL;
extern u16 gl_color_btn_clean;
extern u16 gl_color_list_sel_text;

#include "theme.h"

void Theme_picker(void);

// Shared by the cover panel (ezkernel.c) and the carousel (carousel.c)
#define PIC_COVER 0   // 100x100, the cover panel
#define PIC_THUMB 1   // 44x44, the carousel's strip
#define PIC_LOGO  2   // 160x60, the carousel's logo
#define PIC_BIG   3   // 64x64, the home screen's selected row
#define PIC_SLIM  4   // 20x20, the home screen's other rows
u32 Pictures_load(const char *filename, u32 kind, u8 *buf, u16 w, u16 h);
u32 Pictures_load_hash(u32 hash, u32 kind, u8 *buf, u16 w, u16 h);
u32 Name_hash(const char *s);
// the home screen's rows and games, from the library (pictures.c)
typedef struct { char label[8]; u16 first, count; u32 pad; } LIB_ROW;
typedef struct { u32 hash, path, title; } LIB_GAME;
u32 Library_rows(LIB_ROW **rows, LIB_GAME **games);
u32 Library_string(u32 off, char *buf, u32 max);
void Pictures_forget(void);
u32 Sum32(const void *p, u32 bytes);
void Carousel_forget(void);
const char *System_label(const char *name);
u32 Copy_text(char *dst, const char *src, u32 max);
void Clean_title(char *title, u32 max, const char *name);
u32 Split_title(const char *title, char *line, u32 width);
void Get_file_size(u32 num, char *str);
void Show_carousel(u32 show_offset, u32 file_select, u32 full);

// The home screen (home.c): what was picked
#define HOME_GAME     1   // a game on the SD card: its path is in the buffer given
#define HOME_NOR      2   // a game in NOR: its index
#define HOME_RECENT   3
#define HOME_THEMES   4
#define HOME_SETTINGS 5
#define HOME_HELP     6
#define HOME_FILES    7   // the folder browser
u32 Home_screen(char *path, u32 path_max, u32 *nor_index);

// Users (users.c): each has their own saves and save states
#define USER_NAME_MAX 12
void Users_init(void);
u32 Users_named(void);
const char *User_name(void);
FRESULT User_chdir(const char *sub);
u32 Keyboard(const char *title, char *name, const char *own, u32 can_cancel);
void Users_screen(void);
void Users_name_first(void);

// The SD list's own layout (with the cover panel) is for list themes only
#define THEME_LIST (!THEME_CAROUSEL && !THEME_HOME)

u32 Setting_window(void);


u32 LoadRTSfile(TCHAR *filename);
void ShowTime(u32 page_num ,u32 page_mode);


//#endif