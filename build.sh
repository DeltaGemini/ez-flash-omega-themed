#!/usr/bin/env bash
# Builds the kernel on Linux.
#
# devkitARM's Makefile breaks when the folder's path has a space in it (this
# project lives under "EZ Flash"), so the source is copied to a cache folder
# with no spaces, built there, and the result copied back.
#
# Needs devkitPro's gba-dev group (devkitARM + libgba), and Pillow for the artwork.
# Usage: ./build.sh          build the default theme from art/: ezkernel.bin
#        ./build.sh themes   build every theme in tools/themes.py: themes/<Theme name>.bin
#                            (copy them to the card's THEMES folder; L+SELECT picks one).
#                            Themes with a backdrop need its picture in ../official-art.
#        ./build.sh clean    remove the cached builds
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work="${XDG_CACHE_HOME:-$HOME/.cache}/starship-kernel-build"

export DEVKITPRO="${DEVKITPRO:-/opt/devkitpro}"
export DEVKITARM="${DEVKITARM:-$DEVKITPRO/devkitARM}"
export LIBGBA="${LIBGBA:-$DEVKITPRO/libgba}"
export PATH="$DEVKITARM/bin:$DEVKITPRO/tools/bin:$PATH"

case "$work" in
  *" "*) echo "The cache folder has a space in its path: $work" >&2; exit 1 ;;
esac

if [[ "${1:-}" == clean ]]; then
  rm -rf "$work"
  rm -f "$here/ezkernel.bin"
  echo "Cleaned."
  exit 0
fi

[[ -f "$LIBGBA/lib/libgba.a" ]] || { echo "libgba not found in $LIBGBA (install devkitPro's gba-dev)" >&2; exit 1; }

# Copy the source to $1/src (keeping its build/ folder, so make only rebuilds what changed).
copy_source() {
  mkdir -p "$1"
  rsync -a --delete --exclude .git --exclude build --exclude '/themes/' --exclude '/preview/' \
    --exclude '*.gba' --exclude '*.elf' --exclude '/*.bin' "$here/" "$1/src/"
}

# Fail if the program doesn't fit the GBA's memory. The linker doesn't catch work RAM
# (EWRAM, 256 KB) overflowing, and memory past its end wraps round onto the start.
check_memory() {
  python3 -I - "$1" <<'PY'
import re, sys
m = open(sys.argv[1]).read()
sym = lambda s: int(re.search(r"0x([0-9a-f]+)\s+" + s + r"\b", m).group(1), 16)
ew = sym("__eheap_start") - 0x02000000
stack = sym("__sp_usr") - sym("__iheap_start")
print(f"memory: work RAM {ew} of 262144 bytes, {stack} bytes left for the stack in IWRAM")
if ew > 0x40000:
    sys.exit(f"work RAM overflows by {ew - 0x40000} bytes")
if stack < 0x1000:
    sys.exit(f"only {stack} bytes left for the stack")
PY
}

if [[ "${1:-}" == themes ]]; then
  mkdir -p "$here/themes"
  # a theme whose backdrop picture isn't in ../official-art is left out
  python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); from themes import THEMES, backdrop_path
for k, t in THEMES.items():
    b = backdrop_path(t)
    if b and not b.exists(): print("Skipped", t["name"] + ": no", b, file=sys.stderr)
    else: print(k + "\t" + t["name"])' "$here/tools" |
  while IFS=$'\t' read -r key name; do
    w="$work/theme-$key"
    copy_source "$w"
    python3 -I "$here/tools/make_art.py" --theme "$key" --art "$w/src/art" --header "$w/src/source/theme_palette.h"
    python3 -I "$here/tools/png2h.py" "$w/src/art" "$w/src/source/images"
    make -C "$w/src" -j"$(nproc)" >"$w/make.log" 2>&1 || { tail -20 "$w/make.log"; exit 1; }
    check_memory "$w/src/build/ezkernel.map"
    cp "$w/src/ezkernel.gba" "$here/themes/$name.bin"
    echo "Built $(stat -c %s "$here/themes/$name.bin") bytes: themes/$name.bin"
  done
  exit 0
fi

# Default theme: art/*.png -> source/images/*.h (the headers are committed too, so make alone still builds)
python3 -I "$here/tools/png2h.py"
copy_source "$work"
make -C "$work/src" -j"$(nproc)"
check_memory "$work/src/build/ezkernel.map"

cp "$work/src/ezkernel.gba" "$here/ezkernel.bin"
echo "Built $(stat -c %s "$here/ezkernel.bin") bytes: $here/ezkernel.bin"
