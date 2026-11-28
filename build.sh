#!/usr/bin/env bash
# Builds the kernel on Linux and leaves ezkernel.bin in this folder.
#
# devkitARM's Makefile breaks when the folder's path has a space in it (this
# project lives under "EZ Flash"), so the source is copied to a cache folder
# with no spaces, built there, and the result copied back.
#
# Needs devkitPro's gba-dev group (devkitARM + libgba).
# Usage: ./build.sh          build
#        ./build.sh clean    remove the cached build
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

# Artwork: art/*.png -> source/images/*.h (the headers are committed too, so make alone still builds)
python3 -I "$here/tools/png2h.py"

mkdir -p "$work"
# Keep the cached build/ folder so make only rebuilds what changed.
rsync -a --delete --exclude .git --exclude build --exclude '*.bin' --exclude '*.gba' --exclude '*.elf' \
  "$here/" "$work/src/"
# The two .bin inputs live in source/ and are needed.
rsync -a "$here/source/" "$work/src/source/"

make -C "$work/src" -j"$(nproc)"

cp "$work/src/ezkernel.gba" "$here/ezkernel.bin"
echo "Built $(stat -c %s "$here/ezkernel.bin") bytes: $here/ezkernel.bin"
