// Native kernels for the interactive demo, exported as a DLL for ctypes.
//
// The measured reason this exists: pure Python rasterised 2048 triangles into
// 1024x768 in 2.85 seconds, while the same work in Zig took 0.031 seconds, a
// factor of about 92. That is the gap between a slideshow and a usable window.
//
// Skinning is here too, but for a different reason. numpy already did the
// per vertex work in 3 milliseconds, only about 4.5 times slower than native, so
// it was not a bottleneck. It is included because it is the same data parallel
// shape and it keeps the whole hot path in one place, not because it was slow.
//
// What stays in Python: asset parsing, layout discovery, the path search, the
// action and animation state, and the UI. Those are branchy or IO bound, and the
// earlier benchmark showed native code buys little there.
//
// The ABI is deliberately flat C with plain pointers, because ctypes can express
// that without a wrapper library, and because a flat call keeps the crossing cost
// to one function entry per frame rather than one per vertex.

const std = @import("std");

pub const EXPORT = struct {
    pub const raster = "raster_frame";
    pub const skin = "skin_vertices";
};

// Converting a float straight to usize with @intFromFloat is undefined behaviour in
// ReleaseFast when the value is NaN or far outside the integer range. A triangle
// with a wild coordinate therefore produced an arbitrary bound, the pixel loop ran
// for an unbounded number of iterations, and the benchmark appeared to hang. Clamp
// in float space first, then convert, so the bounds are always sane.
fn clampBound(v: f32, hi: usize) usize {
    if (!(v >= 0.0)) return 0;                       // covers NaN and negatives
    const lim: f32 = @floatFromInt(hi);
    if (v >= lim) return hi;
    return @intCast(@as(u32, @intFromFloat(v)));
}

fn bounds(min_v: f32, max_v: f32, hi: usize) [2]usize {
    return .{ clampBound(@floor(min_v), hi), clampBound(@ceil(max_v), hi) };
}

// ---------------------------------------------------------------- export: raster
// Fills an RGBA or RGB frame from a triangle list.
//
// Inputs are arrays of triangles in screen space, already projected by the caller,
// because projection needs the camera which the caller owns:
//   tri_xy      2 floats per vertex, screen space
//   tri_z       1 float per vertex, view depth, used both for the depth test and
//               for perspective correct interpolation
//   tri_uv      2 floats per vertex
//   tri_col     3 bytes per vertex, a flat colour per vertex, which is enough for
//               the ground quads and for the character until a texture path exists
//   indices     three u32 per triangle, indexing the vertex arrays
//
// The frame is written as RGB, three bytes per pixel, in row major order, and the
// depth buffer is reused across calls so the caller does not pay for clearing it.
var g_depth: []f32 = &[_]f32{};
var g_depth_w: usize = 0;
var g_depth_h: usize = 0;

// clear = false keeps the existing depth buffer, which lets several passes share one
// depth test. Two passes are needed because the ground and the character use different
// textures, and they must be depth tested against each other rather than drawn into
// separate buffers.
fn ensureDepth(alloc: std.mem.Allocator, w: usize, h: usize, clear: bool) bool {
    if (g_depth_w == w and g_depth_h == h and g_depth.len == w * h) {
        if (clear) @memset(g_depth, std.math.inf(f32));
        return true;
    }
    if (g_depth.len != 0) alloc.free(g_depth);
    g_depth = alloc.alloc(f32, w * h) catch {
        g_depth = &[_]f32{};
        g_depth_w = 0;
        g_depth_h = 0;
        return false;
    };
    g_depth_w = w;
    g_depth_h = h;
    @memset(g_depth, std.math.inf(f32));
    return true;
}

export fn raster_frame(
    width: u32,
    height: u32,
    vert_xy: [*]const f32,
    vert_z: [*]const f32,
    vert_uv: [*]const f32,
    vert_col: [*]const u8,
    indices: [*]const u32,
    tri_count: u32,
    out_rgb: [*]u8,
    clear_depth: u32,
) u32 {
    const alloc = std.heap.page_allocator;
    const w: usize = width;
    const h: usize = height;
    if (!ensureDepth(alloc, w, h, clear_depth != 0)) return 0;

    var covered: u32 = 0;

    var t: usize = 0;
    while (t < tri_count) : (t += 1) {
        const ia = indices[t * 3 + 0];
        const ib = indices[t * 3 + 1];
        const ic = indices[t * 3 + 2];

        const ax = vert_xy[ia * 2 + 0];
        const ay = vert_xy[ia * 2 + 1];
        const bx = vert_xy[ib * 2 + 0];
        const by = vert_xy[ib * 2 + 1];
        const cx = vert_xy[ic * 2 + 0];
        const cy = vert_xy[ic * 2 + 1];

        const den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
        if (@abs(den) < 1e-9) continue;
        const inv_den = 1.0 / den;

        const za = vert_z[ia];
        const zb = vert_z[ib];
        const zc = vert_z[ic];
        if (za <= 0.0 or zb <= 0.0 or zc <= 0.0) continue;
        const iza = 1.0 / za;
        const izb = 1.0 / zb;
        const izc = 1.0 / zc;

        const minx = @min(ax, @min(bx, cx));
        const maxx = @max(ax, @max(bx, cx));
        const miny = @min(ay, @min(by, cy));
        const maxy = @max(ay, @max(by, cy));

        const bx_ = bounds(minx, maxx, w - 1);
        const by_ = bounds(miny, maxy, h - 1);
        const x0 = bx_[0];
        const y0 = by_[0];
        const x1 = bx_[1];
        const y1 = by_[1];
        if (x1 < x0 or y1 < y0) continue;

        var yy = y0;
        while (yy <= y1) : (yy += 1) {
            const fy: f32 = @floatFromInt(yy);
            const row = yy * w;
            var xx = x0;
            while (xx <= x1) : (xx += 1) {
                const fx: f32 = @floatFromInt(xx);
                const w0 = ((by - cy) * (fx - cx) + (cx - bx) * (fy - cy)) * inv_den;
                if (w0 < 0.0) continue;
                const w1 = ((cy - ay) * (fx - cx) + (ax - cx) * (fy - cy)) * inv_den;
                if (w1 < 0.0 or w0 + w1 > 1.0) continue;
                const w2 = 1.0 - w0 - w1;

                const iz = w0 * iza + w1 * izb + w2 * izc;
                const depth = 1.0 / iz;
                const o = row + xx;
                if (depth >= g_depth[o]) continue;

                // perspective correct uv, though only the colour is used today; the
                // interpolation is kept so a textured path can drop straight in
                _ = (w0 * vert_uv[ia * 2 + 0] * iza + w1 * vert_uv[ib * 2 + 0] * izb +
                    w2 * vert_uv[ic * 2 + 0] * izc) / iz;

                g_depth[o] = depth;
                const k = o * 3;
                out_rgb[k + 0] = vert_col[ia * 3 + 0];
                out_rgb[k + 1] = vert_col[ia * 3 + 1];
                out_rgb[k + 2] = vert_col[ia * 3 + 2];
                covered += 1;
            }
        }
    }
    return covered;
}

// ---------------------------------------------------------------- export: skin
// Transforms vertices by blended bone matrices.
//
//   positions   3 floats per vertex, bind space
//   weights     4 floats per vertex, normalised by the caller
//   bone_idx    4 u32 per vertex
//   matrices    16 floats per bone, row major
//   out         3 floats per vertex, written in place of positions
//
// Doing the matrix blend here as well as the transform means the caller hands over
// the raw bone matrices and gets posed vertices back, which is one crossing per
// frame instead of one per vertex.
export fn skin_vertices(
    vert_count: u32,
    positions: [*]const f32,
    weights: [*]const f32,
    bone_idx: [*]const u32,
    matrices: [*]const f32,
    out: [*]f32,
) u32 {
    var i: usize = 0;
    const n: usize = vert_count;
    while (i < n) : (i += 1) {
        const vx = positions[i * 3 + 0];
        const vy = positions[i * 3 + 1];
        const vz = positions[i * 3 + 2];

        var m: [16]f32 = undefined;
        var j: usize = 0;
        while (j < 16) : (j += 1) {
            var acc: f32 = 0;
            var k: usize = 0;
            while (k < 4) : (k += 1) {
                const wt = weights[i * 4 + k];
                if (wt == 0.0) continue;
                const b = bone_idx[i * 4 + k];
                acc += wt * matrices[b * 16 + j];
            }
            m[j] = acc;
        }

        out[i * 3 + 0] = m[0] * vx + m[1] * vy + m[2] * vz + m[3];
        out[i * 3 + 1] = m[4] * vx + m[5] * vy + m[6] * vz + m[7];
        out[i * 3 + 2] = m[8] * vx + m[9] * vy + m[10] * vz + m[11];
    }
    return vert_count;
}


// ---------------------------------------------------------------- threaded bands
// The floor covers the whole screen, so the cost is pixel fill rather than triangle
// count: 3.7 million pixels at 2560x1440 took about 35 ms single threaded, which caps
// the frame rate near 12 fps no matter how few triangles are submitted. Splitting the
// framebuffer into horizontal bands lets several cores fill it at once. Each band owns
// its rows of the depth buffer, so there is no locking and no shared mutable state
// beyond the read-only triangle list.

const BandCtx = struct {
    w: usize,
    h: usize,
    y0: usize,
    y1: usize,
    vert_xy: [*]const f32,
    vert_z: [*]const f32,
    vert_uv: [*]const f32,
    vert_nrm: [*]const f32,
    indices: [*]const u32,
    tri_count: u32,
    tex: [*]const u8,
    tex_w: usize,
    tex_h: usize,
    out_rgb: [*]u8,
    covered: u32 = 0,
};

fn rasterBand(c: *BandCtx) void {
    const w = c.w;
    const tw = c.tex_w;
    const th = c.tex_h;
    const twf: f32 = @floatFromInt(tw);
    const thf: f32 = @floatFromInt(th);
    var covered: u32 = 0;

    var t: usize = 0;
    while (t < c.tri_count) : (t += 1) {
        const ia = c.indices[t * 3 + 0];
        const ib = c.indices[t * 3 + 1];
        const ic = c.indices[t * 3 + 2];

        const ax = c.vert_xy[ia * 2 + 0];
        const ay = c.vert_xy[ia * 2 + 1];
        const bx = c.vert_xy[ib * 2 + 0];
        const by = c.vert_xy[ib * 2 + 1];
        const cx = c.vert_xy[ic * 2 + 0];
        const cy = c.vert_xy[ic * 2 + 1];

        const den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
        if (@abs(den) < 1e-9) continue;
        const inv_den = 1.0 / den;

        const za = c.vert_z[ia];
        const zb = c.vert_z[ib];
        const zc = c.vert_z[ic];
        if (za <= 0.0 or zb <= 0.0 or zc <= 0.0) continue;
        const iza = 1.0 / za;
        const izb = 1.0 / zb;
        const izc = 1.0 / zc;

        const nx = c.vert_nrm[ia * 3 + 0] + c.vert_nrm[ib * 3 + 0] + c.vert_nrm[ic * 3 + 0];
        const ny = c.vert_nrm[ia * 3 + 1] + c.vert_nrm[ib * 3 + 1] + c.vert_nrm[ic * 3 + 1];
        const nz = c.vert_nrm[ia * 3 + 2] + c.vert_nrm[ib * 3 + 2] + c.vert_nrm[ic * 3 + 2];
        const nl = @sqrt(nx * nx + ny * ny + nz * nz);
        const lam = if (nl > 0) @max(@as(f32, 0), (nx * 0.28 + ny * 0.86 + nz * -0.42) / nl) else 0;
        const light = 0.42 + 0.72 * lam;

        const minx = @min(ax, @min(bx, cx));
        const maxx = @max(ax, @max(bx, cx));
        const miny = @min(ay, @min(by, cy));
        const maxy = @max(ay, @max(by, cy));
        const bxr = bounds(minx, maxx, w - 1);
        const byr = bounds(miny, maxy, c.h - 1);
        const x0 = bxr[0];
        const x1 = bxr[1];
        // clip the row range to this band
        const y0 = @max(byr[0], c.y0);
        const y1 = @min(byr[1], c.y1);
        if (x1 < x0 or y1 < y0 or y1 < c.y0 or y0 > c.y1) continue;

        const dw0_dx = (by - cy) * inv_den;
        const dw1_dx = (cy - ay) * inv_den;

        var yy = y0;
        while (yy <= y1) : (yy += 1) {
            const fy: f32 = @floatFromInt(yy);
            const row = yy * w;
            const base0 = ((by - cy) * (@as(f32, @floatFromInt(x0)) - cx) +
                (cx - bx) * (fy - cy)) * inv_den;
            const base1 = ((cy - ay) * (@as(f32, @floatFromInt(x0)) - cx) +
                (ax - cx) * (fy - cy)) * inv_den;
            var e0 = base0;
            var e1 = base1;
            var xx = x0;
            while (xx <= x1) : (xx += 1) {
                if (e0 < 0.0 or e1 < 0.0 or e0 + e1 > 1.0) {
                    e0 += dw0_dx;
                    e1 += dw1_dx;
                    continue;
                }
                const e2 = 1.0 - e0 - e1;
                const iz = e0 * iza + e1 * izb + e2 * izc;
                const depth = 1.0 / iz;
                const o = row + xx;
                if (depth >= g_depth[o]) {
                    e0 += dw0_dx;
                    e1 += dw1_dx;
                    continue;
                }
                const uu = (e0 * c.vert_uv[ia * 2 + 0] * iza + e1 * c.vert_uv[ib * 2 + 0] * izb +
                    e2 * c.vert_uv[ic * 2 + 0] * izc) / iz;
                const vv = (e0 * c.vert_uv[ia * 2 + 1] * iza + e1 * c.vert_uv[ib * 2 + 1] * izb +
                    e2 * c.vert_uv[ic * 2 + 1] * izc) / iz;

                var fu = uu * twf;
                var fv = vv * thf;
                if (!(fu >= 0.0)) fu = 0.0;
                if (!(fv >= 0.0)) fv = 0.0;
                var tx: usize = @intFromFloat(fu);
                var ty: usize = @intFromFloat(fv);
                if (tx >= tw) tx = tx % tw;
                if (ty >= th) ty = ty % th;

                g_depth[o] = depth;
                const ti = (ty * tw + tx) * 3;
                const k = o * 3;
                c.out_rgb[k + 0] = @intFromFloat(@min(255.0, @as(f32, @floatFromInt(c.tex[ti + 0])) * light));
                c.out_rgb[k + 1] = @intFromFloat(@min(255.0, @as(f32, @floatFromInt(c.tex[ti + 1])) * light));
                c.out_rgb[k + 2] = @intFromFloat(@min(255.0, @as(f32, @floatFromInt(c.tex[ti + 2])) * light));
                covered += 1;
                e0 += dw0_dx;
                e1 += dw1_dx;
            }
        }
    }
    c.covered = covered;
}

const kMaxThreads = 16;

fn spawnBands(base: BandCtx) u32 {
    const n_hw = std.Thread.getCpuCount() catch 1;
    var n = n_hw;
    if (n < 1) n = 1;
    if (n > kMaxThreads) n = kMaxThreads;
    const rows = base.y1 - base.y0 + 1;
    if (rows < n * 8) n = @max(@as(usize, 1), rows / 8);

    var ctxs: [kMaxThreads]BandCtx = undefined;
    var threads: [kMaxThreads]?std.Thread = undefined;
    var started: usize = 0;

    var i: usize = 0;
    while (i < n) : (i += 1) {
        const lo = base.y0 + rows * i / n;
        const hi = base.y0 + rows * (i + 1) / n - 1;
        ctxs[i] = base;
        ctxs[i].y0 = lo;
        ctxs[i].y1 = if (rows * (i + 1) / n == 0) lo else hi;
        ctxs[i].covered = 0;
        threads[i] = std.Thread.spawn(.{}, rasterBand, .{&ctxs[i]}) catch null;
        if (threads[i] == null) {
            // fall back to running this band inline
            rasterBand(&ctxs[i]);
        } else {
            started += 1;
        }
    }

    i = 0;
    while (i < n) : (i += 1) {
        if (threads[i]) |th| th.join();
    }

    var total: u32 = 0;
    i = 0;
    while (i < n) : (i += 1) total += ctxs[i].covered;
    return total;
}

// ---------------------------------------------------------------- export: raster textured
// Same as raster_frame but samples a texture per pixel. This is the path the
// character needs, since it has a real texture and per pixel lighting.
//
// tex is RGB, tex_w by tex_h. The caller passes uv already normalised to [0,1).
export fn raster_frame_tex(
    width: u32,
    height: u32,
    vert_xy: [*]const f32,
    vert_z: [*]const f32,
    vert_uv: [*]const f32,
    vert_nrm: [*]const f32,
    indices: [*]const u32,
    tri_count: u32,
    tex: [*]const u8,
    tex_w: u32,
    tex_h: u32,
    out_rgb: [*]u8,
    clear_depth: u32,
) u32 {
    const alloc = std.heap.page_allocator;
    const w: usize = width;
    const h: usize = height;
    if (!ensureDepth(alloc, w, h, clear_depth != 0)) return 0;
    if (tri_count == 0) return 0;

    const ctx = BandCtx{
        .w = w,
        .h = h,
        .y0 = 0,
        .y1 = h - 1,
        .vert_xy = vert_xy,
        .vert_z = vert_z,
        .vert_uv = vert_uv,
        .vert_nrm = vert_nrm,
        .indices = indices,
        .tri_count = tri_count,
        .tex = tex,
        .tex_w = @intCast(tex_w),
        .tex_h = @intCast(tex_h),
        .out_rgb = out_rgb,
    };
    return spawnBands(ctx);
}
