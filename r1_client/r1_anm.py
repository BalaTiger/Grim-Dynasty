"""Read .anm frames with the layout decoded from the runtime sampler.

The layout is not inferred from bytes. GraphicsAnim::GetFramePose 0x97600 calls a
per bone sampler at 0x180095800, which indexes the frame array at bone+0x38 with
a stride of 0x38 and interpolates these fields:

    +0x00  position X        +0x0c  quaternion, 16 bytes, slerped
    +0x04  position Y        +0x1c  scale X, Y, Z
    +0x08  position Z        +0x28  second quaternion, 16 bytes

That is the same AffineParts shape recovered in stage two, so the file record and
the runtime record agree. GetBoneCoords 0x976e0 indexes with lVar*0xe, which is
14 floats, confirming 56 bytes per frame.

Block geometry, measured rather than assumed:
    hero01_run   Target_CTRL at 20, Bip01 at 1435, gap 1415 = 11 name + 4 + 25*56
    hero01_idle  gap 5671 = 11 name + 4 + 101*56

Two earlier mistakes this replaces:
  a 28 byte stride, which lands mid float and produced values near 1e17
  a hardcoded scan start of 5708, tuned against idle, which found zero tracks in
  the run clip and silently left every bone in its bind rotation, hence a T pose
"""
from __future__ import annotations

import math
import struct

FRAME_BYTES = 0x38          # 56, from the 0x38 stride in the sampler
POS_OFF = 0x00
QUAT_OFF = 0x0C
SCALE_OFF = 0x1C
QUAT2_OFF = 0x28


def _read_header(buf):
    if buf[:3] != b'ANM':
        raise ValueError('not an ANM file')
    version = buf[3]
    bones, frames, fps = struct.unpack_from('<III', buf, 4)
    namelen = struct.unpack_from('<I', buf, 16)[0]
    first_name = buf[20:20 + namelen].decode('latin1', 'replace')
    header_end = 20 + namelen
    return version, bones, frames, fps, first_name, header_end


def scan_blocks(buf, frames):
    """Map bone name to its first frame offset.

    A block starts right after its name. The first frame of a real block has a
    unit quaternion at +0x0c and a scale of (1,1,1) at +0x1c, and so does the
    second frame 56 bytes on. Requiring both keeps noise out.
    """
    out = {}
    span = frames * FRAME_BYTES
    limit = len(buf)
    if frames <= 0:
        return out

    def looks_like_frame(off):
        if off + FRAME_BYTES > limit:
            return False
        x, y, z, w = struct.unpack_from('<4f', buf, off + QUAT_OFF)
        n = math.sqrt(x * x + y * y + z * z + w * w)
        if not (0.95 < n < 1.05):
            return False
        sx, sy, sz = struct.unpack_from('<3f', buf, off + SCALE_OFF)
        return (abs(sx - 1) < 0.05 and abs(sy - 1) < 0.05 and abs(sz - 1) < 0.05)

    def name_before(off):
        """Name layout, measured byte by byte at block 1440.

        The bytes immediately before a block are: a u32 length, then that many name
        bytes, then the frames start. For Bip01 the length 5 sits at 1431..1434 and
        the text at 1435..1439, with the block at 1440. So a candidate length L is
        correct when the u32 at off-L-4 equals L and the L bytes before off are
        printable. Two earlier attempts failed by guessing the order instead of
        reading it: one scanned backwards for printable runs and returned tails like
        TRL and p01, the other read the u32 on the wrong side of the text.
        """
        for length in range(3, 38):
            field = off - length - 4
            if field < 0:
                continue
            if struct.unpack_from('<I', buf, field)[0] != length:
                continue
            chunk = buf[off - length:off]
            if len(chunk) == length and all(32 <= c < 127 for c in chunk):
                return chunk.decode('latin1')
        return None

    off = 24
    while off + span <= limit:
        if looks_like_frame(off) and (frames == 1 or looks_like_frame(off + FRAME_BYTES)):
            name = name_before(off)
            if name and name not in out:
                out[name] = off
                off += span
                continue
        off += 1
    return out


class Clip:
    def __init__(self, path):
        self.path = path
        self.buf = open(path, 'rb').read()
        (self.version, self.bones, self.frames, self.fps,
         self.first_name, self.header_end) = _read_header(self.buf)
        self.blocks = scan_blocks(self.buf, self.frames)

    def has(self, name):
        return name in self.blocks

    def frame_at(self, name, index):
        """(position, quaternion, scale) for one bone at one frame, or None."""
        base = self.blocks.get(name)
        if base is None:
            return None
        index = max(0, min(self.frames - 1, int(index)))
        off = base + index * FRAME_BYTES
        if off + FRAME_BYTES > len(self.buf):
            return None
        pos = struct.unpack_from('<3f', self.buf, off + POS_OFF)
        quat = struct.unpack_from('<4f', self.buf, off + QUAT_OFF)
        scale = struct.unpack_from('<3f', self.buf, off + SCALE_OFF)
        return pos, quat, scale

    def sample(self, name, frame_f):
        """Linear position and scale, slerped rotation, at a fractional frame.

        This mirrors the runtime sampler: position and scale lerp, rotation goes
        through a quaternion helper. Wrapping keeps a loop seamless.
        """
        base = self.blocks.get(name)
        if base is None:
            return None
        if self.frames <= 1:
            return self.frame_at(name, 0)
        t = frame_f % self.frames
        i0 = int(math.floor(t))
        i1 = (i0 + 1) % self.frames
        f = t - i0
        a = self.frame_at(name, i0)
        b = self.frame_at(name, i1)
        if a is None or b is None:
            return None
        pa, qa, sa = a
        pb, qb, sb = b
        pos = tuple(pa[k] + (pb[k] - pa[k]) * f for k in range(3))
        scale = tuple(sa[k] + (sb[k] - sa[k]) * f for k in range(3))
        quat = slerp(qa, qb, f)
        return pos, quat, scale


def slerp(a, b, t):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    dot = ax * bx + ay * by + az * bz + aw * bw
    if dot < 0.0:
        bx, by, bz, bw = -bx, -by, -bz, -bw
        dot = -dot
    if dot > 0.9995:
        x, y, z, w = (ax + (bx - ax) * t, ay + (by - ay) * t,
                      az + (bz - az) * t, aw + (bw - aw) * t)
    else:
        theta = math.acos(max(-1.0, min(1.0, dot)))
        s = math.sin(theta)
        w1 = math.sin((1.0 - t) * theta) / s
        w2 = math.sin(t * theta) / s
        x, y, z, w = (ax * w1 + bx * w2, ay * w1 + by * w2,
                      az * w1 + bz * w2, aw * w1 + bw * w2)
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    return (x / n, y / n, z / n, w / n)


def quat_to_matrix(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
            2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
            2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]


def transpose3(m):
    return [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]]


def root_travel(clip, name='Target_CTRL'):
    """Last frame position minus first, which is what GetBoneCoords returns."""
    a = clip.frame_at(name, 0)
    b = clip.frame_at(name, clip.frames - 1)
    if a is None or b is None:
        return None
    return tuple(b[0][k] - a[0][k] for k in range(3))


if __name__ == '__main__':
    import os
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'anims')
    for nm in ('hero01_idle', 'hero01_run', 'hero01_walk_a01', 'hero01_unarmed_run', 'hero01_walk_b01'):
        p = os.path.join(base, nm + '.anm')
        if not os.path.exists(p):
            print('%-22s missing' % nm)
            continue
        c = Clip(p)
        tr = root_travel(c)
        per = (tr[1] / (c.frames - 1)) if (tr and c.frames > 1) else 0.0
        print('%-22s frames=%3d fps=%d bones=%2d blocks=%3d  root travel Y=%+8.4f  => %7.4f units/sec'
              % (nm, c.frames, c.fps, c.bones, len(c.blocks),
                 (tr[1] if tr else 0.0), abs(per) * c.fps))
