#!/bin/sh
# Builds recast_cli.exe, the Recast-then-Detour path builder the driver calls.
#
# Recast and Detour are not vendored here. They are the upstream open source library the
# shipped game also uses, and copying several hundred source files into this repository to
# serve one small CLI would obscure what is ours. Point RECAST_DIR at a checkout instead.
#
#   RECAST_DIR   directory containing Recast/ and Detour/ subdirectories
#                default: ../../.tooling/recast/recastnavigation-main
#
# Output: recast_cli.exe next to this script's parent, which is where r1_detour_paths.py
# looks for it.
set -e

here=$(cd "$(dirname "$0")" && pwd)
out="$here/../recast_cli.exe"
RECAST_DIR="${RECAST_DIR:-$here/../../.tooling/recast/recastnavigation-main}"

if [ ! -d "$RECAST_DIR/Recast" ] || [ ! -d "$RECAST_DIR/Detour" ]; then
    echo "Recast sources not found under: $RECAST_DIR" >&2
    echo "Set RECAST_DIR to a recastnavigation checkout." >&2
    exit 1
fi

ZIG="${ZIG:-zig}"
if ! command -v "$ZIG" >/dev/null 2>&1; then
    echo "zig not found. Set ZIG to the zig executable." >&2
    exit 1
fi

# Recast and Detour are C++, so this must be zig c++ rather than zig cc.
"$ZIG" c++ -O2 \
    -I "$RECAST_DIR/Recast/Include" \
    -I "$RECAST_DIR/Detour/Include" \
    -o "$out" \
    "$here/recast_cli.cpp" \
    "$RECAST_DIR/Recast/Source/"*.cpp \
    "$RECAST_DIR/Detour/Source/"*.cpp

echo "built: $out"
