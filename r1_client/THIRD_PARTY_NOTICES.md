# Third party notices

## grimarc — ARC container layout

The `.arc` container description in `docs/reverse-client/r1-levelart-arc-status-20261120.json`
and the extraction script in `native/extract-arc.py` follow the record layout published in
atom0s' grimarc:

- Repository: https://github.com/atom0s/grimarc
- Author: atom0s
- Licence: GNU General Public License v3.0
- Copyright (c) 2014 atom0s

What was taken is the field layout of two structures, restated here in the parser and in the
evidence document:

    ARC v3 header:        magic, version, file count, record count, record table size,
                          string table size, record table offset   (7 x u32)
    ARC v3 file part:     part offset, compressed size, decompressed size   (3 x u32)
    ARC v3 TOC entry:     entry type, file offset, compressed size, decompressed size,
                          decompressed hash, file time, file parts, first part index,
                          string entry length, string entry offset   (44 bytes, packed)

No source code from grimarc was copied. The LZ4 block decoder in `native/extract-arc.py` is
written for this project; grimarc links the reference LZ4 library instead. The structures are
facts about a file format rather than expressive code, and the same layout appears in any
independent description of the format.

If this project is ever distributed, the safest reading is that the GPL applies to grimarc and
its own source, not to a from-scratch implementation written against the format. Keeping this
notice, and keeping the parser independent, is what makes that reading defensible. If you
prefer to remove any doubt, the alternative is to describe the format from the extracted bytes
alone: the fields were confirmed empirically here, since a 44 byte record was the only size out
of 12, 16, 20, 24, 28, 32, 36 and 44 that produced a valid file name, a valid block range and a
decompressed size matching the declared size on all 4,215 entries.

## Recast and Detour

The navigation uses the upstream Recast and Detour libraries, which the shipped game also
applies. They are not vendored into this repository; `native/build-recast-cli.sh` references
them through `RECAST_DIR`. Licence: zlib.

## Game assets

The textures, meshes, animations and font data under `assets/` are extracted from a locally
installed copy of Grim Dawn and remain the property of their owners. They are here as reference
material for a reverse engineering study, tracked through git-lfs. They are not covered by this
project's licence and must not be redistributed as game content.
