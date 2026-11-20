#!/usr/bin/env python3
"""Extract files from a Grim Dawn .arc archive.

The container layout is described in THIRD_PARTY_NOTICES.md and in
docs/reverse-client/r1-levelart-arc-status-20261120.json. The field layout follows the grimarc
project's published structures; the parser below is written from scratch and shares no code
with it.

Why this exists
---------------
The terrain normal map cannot be recovered by decoding a single block. A 2048 by 2048 DXT5
texture is 128 header bytes plus 4194304 payload bytes, while a single decompressed block is
capped at 262144, so a texture always spans many blocks. That means the table of contents has to
be read to learn each file's first block and block count, and the blocks then have to be
concatenated. Every 512 by 512 and larger texture depends on this.

Each part is compressed independently as a plain LZ4 block. Decoding them as one continuous
stream silently truncates the result, which is what produced a 4281996 byte file for a file
whose declared size was 5592572.

Usage
-----
    python extract-arc.py <archive.arc> --list
    python extract-arc.py <archive.arc> --extract <name substring> --out <dir>
    python extract-arc.py <archive.arc> --extract-all --out <dir> --filter <substring>

The default archive on a Steam install is:

    <Steam>/steamapps/common/Grim Dawn/resources/Level Art.arc
"""

import argparse
import os
import struct
import sys

HEADER = struct.Struct('<7I')
PART = struct.Struct('<3I')
# Packed, 44 bytes. The pragma pack matters: with natural alignment the u64 file time would push
# the record to 48 bytes and every entry after the first would be misread.
TOC = struct.Struct('<5IQ4I')

TEX_HDR = 12          # 'TEX', u32 version, then one byte of padding before 'DDSR'
DDS_HEADER = 124      # DDS_HEADER without the 4 byte magic


def lz4_block(src, out_size):
    """Decode one raw LZ4 block into exactly out_size bytes.

    Standard LZ4 block format: a token byte splits into a literal length in the high nibble and a
    match length in the low nibble, each with a 255 continuation chain, then literals, then a
    two byte little endian offset, then the match copy. A match offset of 0 or a back reference
    before the start of output means the block is malformed, so it stops rather than looping.
    """
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        if len(out) >= out_size:
            break
        token = src[i]
        i += 1

        literal_len = token >> 4
        if literal_len == 15:
            while i < n:
                extra = src[i]
                i += 1
                literal_len += extra
                if extra != 255:
                    break
        if i + literal_len > n:
            literal_len = n - i
        out += src[i:i + literal_len]
        i += literal_len

        if i + 2 > n:
            break
        if len(out) >= out_size:
            break

        offset = src[i] | (src[i + 1] << 8)
        i += 2
        if offset == 0:
            break

        match_len = token & 0x0F
        if match_len == 15:
            while i < n:
                extra = src[i]
                i += 1
                match_len += extra
                if extra != 255:
                    break
        match_len += 4

        start = len(out) - offset
        if start < 0:
            break
        for k in range(match_len):
            out.append(out[start + k])
        if len(out) >= out_size:
            break
    return bytes(out[:out_size])


class Arc:
    def __init__(self, path):
        self.path = path
        with open(path, 'rb') as f:
            self.data = f.read()
        b = self.data
        if b[:4] != b'ARC\x00':
            raise ValueError('not an ARC archive: magic %r' % b[:4])
        (self.version, self.file_count, self.record_count, self.record_table_size,
         self.string_table_size, self.record_table_offset) = HEADER.unpack_from(b, 4)[:6]
        # The header above covers magic plus seven u32, and unpack_from(b, 4) reads six; read the
        # seventh directly so the field order stays obvious.
        self.record_table_offset = struct.unpack_from('<I', b, 0x18)[0]
        self.string_table_offset = self.record_table_offset + self.record_table_size
        self.toc_offset = self.string_table_offset + self.string_table_size
        self.records = [
            PART.unpack_from(b, self.record_table_offset + i * PART.size)
            for i in range(self.record_count)
        ]

    def name(self, entry_index):
        _, _, _, _, _, _, _, _, str_len, str_off = TOC.unpack_from(
            self.data, self.toc_offset + entry_index * TOC.size)
        start = self.string_table_offset + str_off
        raw = self.data[start:start + str_len]
        return raw.split(b'\x00')[0].decode('latin1')

    def toc(self, entry_index):
        return TOC.unpack_from(self.data, self.toc_offset + entry_index * TOC.size)

    def entries(self):
        for i in range(self.file_count):
            yield i, self.name(i)

    def find(self, substring):
        needle = substring.lower()
        return [(i, n) for i, n in self.entries() if needle in n.lower()]

    def read(self, entry_index):
        """Return the file's bytes, concatenating parts and stopping at the declared size."""
        (entry_type, file_offset, comp, decomp, _hash, _time,
         parts, first_part, _sl, _so) = self.toc(entry_index)

        # Entry type 1 with equal sizes means the payload is stored verbatim.
        if entry_type == 1 and comp == decomp:
            return self.data[file_offset:file_offset + decomp]

        out = bytearray()
        for k in range(parts):
            off, csize, dsize = self.records[first_part + k]
            if csize == dsize:
                out += self.data[off:off + dsize]
            else:
                out += lz4_block(self.data[off:off + csize], dsize)
            if len(out) >= decomp:
                break
        return bytes(out[:decomp])

    def declared_size(self, entry_index):
        return self.toc(entry_index)[3]


def tex_to_dds(blob):
    """Strip the TEX wrapper and return a standalone DDS (magic plus header plus mip 0).

    A .tex is 'TEX', a u32 version, a byte, 'DDSR', then a plain DDS_HEADER. Returns None if the
    payload is not a DDS, and raises if the declared mip 0 does not fit the payload, because that
    is the signal that the block concatenation was wrong.
    """
    if blob[:3] != b'TEX':
        return None
    at = blob.find(b'DDSR')
    if at < 0:
        return None
    header = blob[at + 4:at + 4 + DDS_HEADER]
    if len(header) < DDS_HEADER:
        return None
    height = struct.unpack_from('<I', header, 8)[0]
    width = struct.unpack_from('<I', header, 12)[0]
    fourcc = header[80:84]

    blocks = max(1, (width + 3) // 4) * max(1, (height + 3) // 4)
    if fourcc == b'DXT5':
        payload = blocks * 16
    elif fourcc == b'DXT1':
        payload = blocks * 8
    else:
        payload = width * height * 4

    need = DDS_HEADER + payload
    available = len(blob) - (at + 4)
    if available < need:
        raise ValueError('%dx%d %r needs %d bytes, only %d available'
                         % (width, height, fourcc, need, available))
    return b'DDS ' + header + blob[at + 4 + DDS_HEADER:at + 4 + need], width, height, fourcc


def main(argv=None):
    ap = argparse.ArgumentParser(description='Extract files from a Grim Dawn .arc archive.')
    ap.add_argument('archive')
    ap.add_argument('--list', action='store_true', help='list entry names')
    ap.add_argument('--extract', metavar='SUBSTR', help='extract entries whose name contains SUBSTR')
    ap.add_argument('--extract-all', action='store_true', help='extract every entry')
    ap.add_argument('--filter', metavar='SUBSTR', help='with --extract-all, only names containing SUBSTR')
    ap.add_argument('--out', default='.', help='output directory')
    ap.add_argument('--keep-tex', action='store_true', help='write the .tex container instead of unwrapping to .dds')
    args = ap.parse_args(argv)

    arc = Arc(args.archive)
    print('%s: version %d, %d files, %d blocks' % (
        os.path.basename(args.archive), arc.version, arc.file_count, arc.record_count))

    if args.list:
        for i, name in arc.entries():
            print('%5d  %s' % (i, name))
        return 0

    if args.extract:
        hits = arc.find(args.extract)
        if not hits:
            print('no entry contains %r' % args.extract, file=sys.stderr)
            return 1
    elif args.extract_all:
        hits = arc.find(args.filter) if args.filter else list(arc.entries())
    else:
        ap.print_help()
        return 2

    os.makedirs(args.out, exist_ok=True)
    for i, name in hits:
        blob = arc.read(i)
        declared = arc.declared_size(i)
        status = 'ok' if len(blob) == declared else 'SHORT %d/%d' % (len(blob), declared)
        out_name = name.replace('/', os.sep)
        out_path = os.path.join(args.out, out_name)
        os.makedirs(os.path.dirname(out_path) or '.', exist_ok=True)

        if not args.keep_tex:
            try:
                converted = tex_to_dds(blob)
            except ValueError as exc:
                print('  %-58s %s  %s' % (name[-58:], status, exc), file=sys.stderr)
                continue
            if converted:
                dds, w, h, fourcc = converted
                out_path = os.path.splitext(out_path)[0] + '.dds'
                os.makedirs(os.path.dirname(out_path) or '.', exist_ok=True)
                with open(out_path, 'wb') as f:
                    f.write(dds)
                print('  %-58s %s  %dx%d %s -> %s' % (
                    name[-58:], status, w, h, fourcc.decode('latin1'), os.path.basename(out_path)))
                continue

        with open(out_path, 'wb') as f:
            f.write(blob)
        print('  %-58s %s  %d bytes' % (name[-58:], status, len(blob)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
