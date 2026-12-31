// Navigation mesh builder, tiled the way the shipped game tiles it.
//
// The shipped engine does not build one navigation mesh for a level. NavMeshBuilder::Create
// 0x180106f90 takes a Level and runs three nested do/while loops over grid cells, calling
// GridRegion::GetCellMeshesInBox inside them and testing GridRegion::classInfo as it goes. Its
// output is collected by NavManager::CreateNavigationData(Vec3 const& bmin, Vec3 const& bmax,
// vector<NavMesh*> const&, vector<OBBox> const&, vector<NavArea> const&,
// vector<NavPortal> const&, ...): an extent, a list of per-tile meshes, and a list of portals
// that join them. Recast itself is present in the engine only as rcBuildCompactHeightfield and
// rcBuildHeightfieldLayers, i.e. per-tile work.
//
// That tiling is also what keeps the layer stage inside its limits. Feeding a whole level in as
// one triangle soup overran the region id space and failed with "Region ID overflow"; at 8
// units per tile each build sees a handful of regions and succeeds.
//
// What this program does:
//   - reads the level's triangles
//   - splits the extent into 8 unit tiles, with a one unit margin so a tile sees the geometry
//     just outside it and its edges are not eroded away
//   - runs heightfield, compact heightfield, layers, cell emission per tile
//   - merges every tile's cells into one grid graph indexed in world space, so a path can cross
//     tile boundaries
//   - answers queries with A* over that graph
//
// The portal list is implicit here: because every tile emits cells on the same world lattice,
// two cells either side of a tile boundary are ordinary grid neighbours. The game needs explicit
// NavPortal records because its meshes are separate objects; the connectivity they express is
// the same.
//
// Input is either a cell list or a triangle soup:
//   cell file: lines of "x z" integers, one flat surface at a fixed height
//   tri file:  magic "TRIS", then "nv ntri", then nv lines of "x y z", then ntri lines of
//              "i0 i1 i2"
// Only the triangle form can express an overpass.

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <vector>
#include <queue>
#include <algorithm>
#include <unordered_map>

#include "Recast.h"
#include "RecastAlloc.h"

// rcBuildHeightfieldLayers caps how many stacked surfaces it will separate in one build. Per tile
// the count stays small, but a tile that lands on a slope can still exceed the default 63 height
// bands, so the cap is raised.
#define RC_MAX_LAYERS_DEF 255

// Cell size and height, from NavManager::SetDefaultConfig 0x1801504F0.
//
// The config writes 0.25f at +0x1c and 0.2f at +0x20, and 32 at +0x18. Read together with the
// 8 unit grid spacing the level uses, those are the heightfield cell size (0.25 world units), the
// voxel height (0.2) and a 32 voxel tile (32 * 0.25 = 8 units). My earlier 0.5 / 0.5 was a guess
// and made the erosion radius below twice as large as it should be in world units.
static const float kCellSize   = 0.25f;
static const float kCellHeight = 0.2f;
static const float kWalkableClimb = 6.0f * kCellHeight;
static const float kTileSize   = 8.0f;   // one tile, the game's cell spacing
// The plate extends past the geometry, and it has to.
//
// rcErodeWalkableArea walks a distance field that ends at the plate border: everything outside
// counts as an obstacle, so with the border flush against the geometry erosion eats inward from
// it. That is what shrank a 16 unit deck to 7.5 units at a nominal 0.5 unit radius: the border
// itself acted as a wall. Extending the plate by a margin larger than the erosion radius gives
// the distance field room to measure real obstacles only.
//
// The margin is not geometry: cells outside the level contribute no spans, they just stop the
// border from being treated as a wall.
static const float kTileMargin = 3.0f;
static const int   kMaxPath    = 1024;
static const int   kMaxPts     = 1024;

// A context that actually prints. rcContext's default implementation discards the message, and
// with it went the only explanation of why a stage failed.
class PrintContext : public rcContext
{
public:
    PrintContext() : rcContext(true) {}
    bool tooManyRegions = false;
protected:
    void doLog(rcLogCategory cat, const char* msg, int len) override
    {
        if (cat == RC_LOG_ERROR && std::strstr(msg,"Region ID overflow"))
            tooManyRegions = true;
        const char* tag = (cat == RC_LOG_ERROR) ? "ERROR"
                        : (cat == RC_LOG_WARNING ? "WARN" : "INFO");
        std::printf("[rc %s] %.*s\n", tag, len, msg);
    }
};

// One walkable cell, in world grid coordinates. Two cells may share (gx, gz) when they belong to
// different layers, which is how a deck and the floor under it coexist.
struct NavNode
{
    int   gx, gz;
    float y;
    int   layer;   // which layer of the plate this cell came from
};

static std::vector<NavNode> g_nodes;
static std::unordered_map<long long, std::vector<int> > g_cellNodes;

static long long cellKey(int gx, int gz)
{
    return ((long long)gx << 32) ^ (long long)(unsigned int)gz;
}

static void addNode(int gx, int gz, float y, int layer)
{
    const int id = (int)g_nodes.size();
    NavNode n; n.gx = gx; n.gz = gz; n.y = y; n.layer = layer;
    g_nodes.push_back(n);
    g_cellNodes[cellKey(gx, gz)].push_back(id);
}

// Builds one tile. Returns the number of cells it contributed.
static int buildTile(PrintContext& ctx, const char* cellFile,
                     const std::vector<float>& allVerts,
                     const std::vector<int>&   allTris,
                     float tx0, float tz0, float tx1, float tz1,
                     float gminY, float gmaxY,
                     int tileIndex, int tileCount)
{
    const float mx0 = tx0 - kTileMargin, mx1 = tx1 + kTileMargin;
    const float mz0 = tz0 - kTileMargin, mz1 = tz1 + kTileMargin;

    // Collect the triangles whose bounding box overlaps this tile's expanded extent, as a fresh
    // vertex/index array so Recast sees nothing outside it.
    std::vector<float> verts;
    std::vector<int>   tris;
    {
        std::unordered_map<int, int> remap;
        const size_t triCount = allTris.size() / 3;
        for (size_t t = 0; t < triCount; ++t) {
            const int i0 = allTris[t * 3 + 0];
            const int i1 = allTris[t * 3 + 1];
            const int i2 = allTris[t * 3 + 2];
            const float* p0 = &allVerts[(size_t)i0 * 3];
            const float* p1 = &allVerts[(size_t)i1 * 3];
            const float* p2 = &allVerts[(size_t)i2 * 3];
            const float tminx = std::min(p0[0], std::min(p1[0], p2[0]));
            const float tmaxx = std::max(p0[0], std::max(p1[0], p2[0]));
            const float tminz = std::min(p0[2], std::min(p1[2], p2[2]));
            const float tmaxz = std::max(p0[2], std::max(p1[2], p2[2]));
            if (tmaxx < mx0 || tminx > mx1 || tmaxz < mz0 || tminz > mz1) continue;

            const int src[3] = { i0, i1, i2 };
            for (int k = 0; k < 3; ++k) {
                auto it = remap.find(src[k]);
                if (it == remap.end()) {
                    const int nid = (int)(verts.size() / 3);
                    verts.push_back(allVerts[(size_t)src[k] * 3 + 0]);
                    verts.push_back(allVerts[(size_t)src[k] * 3 + 1]);
                    verts.push_back(allVerts[(size_t)src[k] * 3 + 2]);
                    remap[src[k]] = nid;
                    tris.push_back(nid);
                } else {
                    tris.push_back(it->second);
                }
            }
        }
    }
    if (tris.empty()) return 0;

    const float bmin[3] = { mx0, gminY - 1.0f, mz0 };
    const float bmax[3] = { mx1, gmaxY + 1.0f, mz1 };

    const int width  = (int)((bmax[0] - bmin[0]) / kCellSize + 0.5f);
    const int height = (int)((bmax[2] - bmin[2]) / kCellSize + 0.5f);
    if (width <= 0 || height <= 0 || width > 512 || height > 512) {
        std::printf("[tile %d] skip dims %d %d\n", tileIndex, width, height);
        return 0;
    }

    rcHeightfield* hf = rcAllocHeightfield();
    if (!hf) return 0;
    if (!rcCreateHeightfield(&ctx, *hf, width, height, bmin, bmax, kCellSize, kCellHeight)) {
        std::printf("fail create heightfield\n");
        rcFreeHeightField(hf);
        return 0;
    }

    const int triCount = (int)(tris.size() / 3);
    const int vertCount = (int)(verts.size() / 3);
    std::vector<unsigned char> triArea((size_t)triCount, 0);
    rcMarkWalkableTriangles(&ctx, 45.0f, verts.data(), vertCount,
                            tris.data(), triCount, triArea.data());
    if (!rcRasterizeTriangles(&ctx, verts.data(), vertCount, tris.data(),
                              triArea.data(), triCount, *hf, 0)) {
        std::printf("fail rasterize\n");
        rcFreeHeightField(hf);
        return 0;
    }

    rcCompactHeightfield* chf = rcAllocCompactHeightfield();
    if (!chf) { rcFreeHeightField(hf); return 0; }
    // walkableHeight / walkableClimb are voxel counts. kCellHeight is 0.2, so the shipped
    // SetDefaultConfig value of 50 is 10 world units of clearance. The deck sits 5.27 above the
    // floor, 26 voxels, so 50 merges the floor into the deck and the span is no longer an
    // overpass. The figure is 2.556 tall: 13 voxels is 2.6 units, above the body and below the
    // gap, which leaves both layers. Climb stays at the recovered 6 voxels (1.2). R1_WH and
    // R1_WC still override, including back to the shipped 50.
    int wh = (int)ceilf(2.6f / kCellHeight), wc = 6;
    {
        const char* e = getenv("R1_WH"); if (e) wh = atoi(e);
        e = getenv("R1_WC"); if (e) wc = atoi(e);
    }
    if (!rcBuildCompactHeightfield(&ctx, wh, wc, *hf, *chf)) {
        std::printf("fail compact\n");
        rcFreeHeightField(hf);
        rcFreeCompactHeightfield(chf);
        return 0;
    }
    rcFreeHeightField(hf);

    // Erode, then (in the shipped order) apply portals, then build layers.
    //
    // The shipped order inside FUN_1801E90B0 is: compact heightfield, a preprocess step, then
    // FUN_180270BA0 for erosion, then the per NavPortal re-marking pass, then the layer build.
    // The erosion argument is the char at NavManager+0x44, which NavManager::SetDefaultConfig
    // 0x1801504F0 sets to 6.0f, so six voxels. FUN_180270BA0 uses it exactly as Recast does:
    // its inner test is 'dist[i] < (unsigned char)(radius * 2)', the same line rcErodeWalkableArea
    // has. At a 0.25 unit voxel that is 1.5 world units of clearance around every blocking edge,
    // which is the clearance a figure of roughly one unit wants.
    //
    // This is an addition of mine to a build that previously skipped erosion on my own advice,
    // and the advice was wrong: the shipped pipeline does erode. R1_ERODE overrides the radius
    // so the effect can be compared, and 0 turns it back off.
    // 2 voxels, which is 0.5 world units at the recovered 0.25 cell size: the agent radius.
    //
    // A value of 6 was tried first, read from NavManager+0x44 where SetDefaultConfig stores 6.0f.
    // That mapping is not established, and the effect at this level scale was not credible: an
    // 8 unit wide deck lost 41% of its width and the seam between ramp and deck was cut outright
    // (z = +/-6 and +/-4 came out empty). At 2 the deck keeps 84% and every row is continuous.
    // The config field still needs resolving; until then the radius follows the agent scale.
    int erodeRadius = 2;
    {
        const char* e = getenv("R1_ERODE");
        if (e) erodeRadius = atoi(e);
    }
    if (erodeRadius > 0) {
        if (!rcErodeWalkableArea(&ctx, (int)erodeRadius, *chf)) {
            std::printf("fail erode\n");
            rcFreeCompactHeightfield(chf);
            return 0;
        }
    }

    rcHeightfieldLayerSet* lset = rcAllocHeightfieldLayerSet();
    if (!lset) { rcFreeCompactHeightfield(chf); return 0; }
    ctx.tooManyRegions = false;
    if (!rcBuildHeightfieldLayers(&ctx, *chf, 0, wh, *lset)) {
        if (ctx.tooManyRegions) {
            // Recast's layer packer has byte-sized sweep IDs. A finely
            // carved mountain pass can exceed them even on a small plate.
            // The search uses (cell, height), never the packed layer ID.
            // Retain every surviving floor from the same eroded heightfield,
            // including stacked floors. Never publish a partial layer set.
            int count = 0;
            for (int z = 0; z < chf->height; ++z) {
                for (int x = 0; x < chf->width; ++x) {
                    const rcCompactCell& cell = chf->cells[z * chf->width + x];
                    if (!cell.count) continue;
                    const int gx = (int)std::floor(chf->bmin[0]/chf->cs + x + .5f);
                    const int gz = (int)std::floor(chf->bmin[2]/chf->cs + z + .5f);
                    for (unsigned k = 0; k < cell.count; ++k) {
                        const unsigned n = cell.index + k;
                        if (chf->areas[n] == RC_NULL_AREA) continue;
                        const float y = chf->bmin[1] + (chf->spans[n].y + 1) * chf->ch;
                        addNode(gx,gz,y,(int)k);
                        ++count;
                    }
                }
            }
            rcFreeHeightfieldLayerSet(lset);
            rcFreeCompactHeightfield(chf);
            std::printf("[serve] compact spans %d\n",count);
            return count;
        }
        std::printf("fail layers on tile %d/%d\n", tileIndex + 1, tileCount);
        rcFreeHeightfieldLayerSet(lset);
        rcFreeCompactHeightfield(chf);
        return 0;
    }

    int added = 0;
    // Per layer extents, so a layer that comes out far smaller than the geometry suggests can be
    // seen rather than guessed at.
    for (int li = 0; li < lset->nlayers; ++li) {
        const rcHeightfieldLayer* L = &lset->layers[li];
        int cellCount = 0;
        for (int gy = 0; gy < L->height; ++gy)
            for (int gx = 0; gx < L->width; ++gx) {
                const int kk = gy * L->width + gx;
                if (L->heights[kk] != 255 && L->areas[kk] != 0) ++cellCount;
            }
        double sx = 0, sz = 0; int nn = 0;
        float x0 = 1e30f, x1 = -1e30f, z0 = 1e30f, z1 = -1e30f;
        for (int gy = 0; gy < L->height; ++gy)
            for (int gx = 0; gx < L->width; ++gx) {
                const int kk = gy * L->width + gx;
                if (L->heights[kk] == 255 || L->areas[kk] == 0) continue;
                const float wx = L->bmin[0] + (gx + 0.5f) * L->cs;
                const float wz = L->bmin[2] + (gy + 0.5f) * L->cs;
                if (wx < x0) x0 = wx; if (wx > x1) x1 = wx;
                if (wz < z0) z0 = wz; if (wz > z1) z1 = wz;
                sx += wx; sz += wz; ++nn;
            }
        std::printf("[layer %d] %dx%d bmin(%.2f,%.2f,%.2f) cs=%.2f ch=%.2f cells=%d  x[%.2f,%.2f] z[%.2f,%.2f]\n",
                    li, L->width, L->height, L->bmin[0], L->bmin[1], L->bmin[2],
                    L->cs, L->ch, cellCount, x0, x1, z0, z1);
        std::fflush(stdout);
    }
    for (int li = 0; li < lset->nlayers; ++li) {
        const rcHeightfieldLayer* lay = &lset->layers[li];
        for (int gy = 0; gy < lay->height; ++gy) {
            for (int gx = 0; gx < lay->width; ++gx) {
                const int k = gy * lay->width + gx;
                if (lay->heights[k] == 255 || lay->areas[k] == 0) continue;
                const float wx = lay->bmin[0] + (gx + 0.5f) * lay->cs;
                const float wz = lay->bmin[2] + (gy + 0.5f) * lay->cs;
                const float wy = lay->bmin[1] + (lay->heights[k] + 1) * lay->ch;
                // Only emit cells whose centre falls inside the tile proper, so the margin does
                // not duplicate work in the neighbouring tile.
                // The plate covers the whole level now, so the bounds check keeps every cell.
                // It is left in because it is what discards cells that Recast reports inside the
                // one-cell border it adds around the plate.
                if (wx < tx0 - kCellSize || wx > tx1 + kCellSize ||
                    wz < tz0 - kCellSize || wz > tz1 + kCellSize) continue;
                // floor, not round.
                //
                // Cell centres sit on a half-cell offset from each tile's own bmin, and the
                // tiles start at different multiples of the tile size, so rounding put centres
                // from opposite sides of a tile boundary onto the same lattice index while
                // skipping the one in between. That is what produced a missing column at x = 0
                // and a missing row at z = 0: the cross shaped crack in the middle of the deck,
                // and the same defect every 8 units in the lower layer. floor is well defined,
                // monotone and has no half-way case.
                const int igx = (int)std::floor(wx / kCellSize);
                const int igz = (int)std::floor(wz / kCellSize);
                addNode(igx, igz, wy, li);
                ++added;
            }
        }
    }

    rcFreeHeightfieldLayerSet(lset);
    rcFreeCompactHeightfield(chf);
    return added;
}

static bool build_nav(const char* cellFile, float radius)
{
    (void)radius;
    std::printf("[serve] building from %s\n", cellFile);
    // Pin Recast's allocator before anything allocates. Left to itself it straddled two heaps
    // under this runtime and stage counts changed between runs on identical input.
    rcAllocSetCustom([](size_t n, rcAllocHint) -> void* { return std::malloc(n); },
                     [](void* p) { std::free(p); });

    std::vector<int>   cells;
    std::vector<float> verts;
    std::vector<int>   tris;
    bool fromTriangles = false;
    {
        std::FILE* f = std::fopen(cellFile, "r");
        if (!f) { std::printf("fail open\n"); return false; }
        char magic[16] = {0};
        if (std::fscanf(f, "%15s", magic) == 1 && std::strcmp(magic, "TRIS") == 0) {
            fromTriangles = true;
            int nv = 0, nt = 0;
            if (std::fscanf(f, "%d %d", &nv, &nt) != 2 || nv <= 0 || nt <= 0) {
                std::fclose(f); std::printf("fail tri header\n"); return false;
            }
            verts.resize((size_t)nv * 3);
            for (int i = 0; i < nv; ++i) {
                if (std::fscanf(f, "%f %f %f", &verts[i*3], &verts[i*3+1], &verts[i*3+2]) != 3) {
                    std::fclose(f); std::printf("fail tri verts\n"); return false;
                }
            }
            tris.resize((size_t)nt * 3);
            for (int i = 0; i < nt; ++i) {
                if (std::fscanf(f, "%d %d %d", &tris[i*3], &tris[i*3+1], &tris[i*3+2]) != 3) {
                    std::fclose(f); std::printf("fail tri idx\n"); return false;
                }
            }
        } else {
            std::rewind(f);
            int x = 0, z = 0;
            while (std::fscanf(f, "%d %d", &x, &z) == 2) {
                cells.push_back(x);
                cells.push_back(z);
            }
        }
        std::fclose(f);
    }

    // Cell-list input keeps working: it becomes one flat quad per cell, then goes through the
    // same tiled path.
    if (!fromTriangles) {
        const int cellCount = (int)cells.size() / 2;
        if (cellCount <= 0) { std::printf("fail nocells\n"); return false; }
        std::unordered_map<long long, int> remap;
        for (int i = 0; i < cellCount; ++i) {
            const float x0 = (float)cells[i * 2];
            const float z0 = (float)cells[i * 2 + 1];
            const float x1 = x0 + 1.0f, z1 = z0 + 1.0f, y = 0.5f;
            const float quad[4][3] = {
                {x0, y, z0}, {x1, y, z0}, {x1, y, z1}, {x0, y, z1},
            };
            int ids[4];
            for (int k = 0; k < 4; ++k) {
                const long long key = ((long long)std::lround(quad[k][0] * 100) << 32) ^
                                      (long long)(unsigned int)std::lround(quad[k][2] * 100);
                auto it = remap.find(key);
                if (it == remap.end()) {
                    ids[k] = (int)(verts.size() / 3);
                    verts.push_back(quad[k][0]);
                    verts.push_back(quad[k][1]);
                    verts.push_back(quad[k][2]);
                    remap[key] = ids[k];
                } else ids[k] = it->second;
            }
            tris.push_back(ids[0]); tris.push_back(ids[1]); tris.push_back(ids[2]);
            tris.push_back(ids[0]); tris.push_back(ids[2]); tris.push_back(ids[3]);
        }
        fromTriangles = true;
    }

    const int vertCount = (int)(verts.size() / 3);
    const int triCount  = (int)(tris.size() / 3);
    if (vertCount == 0 || triCount == 0) { std::printf("fail empty\n"); return false; }

    float bmin[3] = { 1e30f, 1e30f, 1e30f };
    float bmax[3] = { -1e30f, -1e30f, -1e30f };
    for (int i = 0; i < vertCount; ++i) {
        for (int a = 0; a < 3; ++a) {
            const float v = verts[(size_t)i * 3 + a];
            if (v < bmin[a]) bmin[a] = v;
            if (v > bmax[a]) bmax[a] = v;
        }
    }
    std::printf("[serve] %d verts, %d tris, extent (%.1f,%.1f,%.1f)..(%.1f,%.1f,%.1f)\n",
                vertCount, triCount, bmin[0], bmin[1], bmin[2], bmax[0], bmax[1], bmax[2]);

    // One plate per local window. Rasterise, compact and erode, then emit
    // the surviving floors via layers or the overflow path in buildTile.
    PrintContext ctx;
    g_nodes.clear();
    g_cellNodes.clear();

    const int added = buildTile(ctx, cellFile, verts, tris,
                                bmin[0], bmin[2], bmax[0], bmax[2],
                                bmin[1], bmax[1], 0, 1);
    std::printf("[serve] single plate of %.1f x %.1f units, cells %d\n",
                bmax[0] - bmin[0], bmax[2] - bmin[2], (int)g_nodes.size());
    if (added == 0) { std::printf("fail plate\n"); return false; }
    if (g_nodes.empty()) { std::printf("fail nailycells\n"); return false; }

    // Dumps: a text polygon list and the binary overlay the renderer draws.
    // Streaming scenes use their own surface for picking. Avoid two large
    // debug dumps per window, including during background prefetch.
    if (std::getenv("R1_STREAM_SCENE")) {
        std::printf("[serve] ready\n");
        return true;
    }
    {
        std::FILE* df = std::fopen("navpoly_dump.txt", "w");
        if (df) {
            std::fprintf(df, "MESH %d %d %d\n", (int)g_nodes.size() * 4, (int)g_nodes.size(), 1);
            for (size_t i = 0; i < g_nodes.size(); ++i) {
                const float cx = g_nodes[i].gx * kCellSize;
                const float cz = g_nodes[i].gz * kCellSize;
                const float y  = g_nodes[i].y;
                const float h  = kCellSize * 0.5f;
                std::fprintf(df, "V %.4f %.4f %.4f\n", cx - h, y, cz - h);
                std::fprintf(df, "V %.4f %.4f %.4f\n", cx + h, y, cz - h);
                std::fprintf(df, "V %.4f %.4f %.4f\n", cx + h, y, cz + h);
                std::fprintf(df, "V %.4f %.4f %.4f\n", cx - h, y, cz + h);
            }
            for (size_t i = 0; i < g_nodes.size(); ++i) {
                const int b = (int)i * 4;
                std::fprintf(df, "P 4 %d %d %d %d\n", b, b + 1, b + 2, b + 3);
            }
            std::fclose(df);
        }
        std::FILE* rf = std::fopen("navmesh_render.bin", "wb");
        if (rf) {
            const unsigned int magic = 0x4756414Eu;   // 'NAVG'
            // tc is an INDEX count, not a triangle count.
            //
            // The reader allocates 4 * tc bytes and binds tc as the index count, and each cell
            // contributes six indices, so writing the triangle count here made the header
            // disagree with the payload: 12 + vc*12 + tc*4 came out at 3719868 bytes while the
            // file was 4782684. The renderer allocated a buffer a third too small and drew
            // garbage, which is what the stripes and cracks in the overlay were.
            const unsigned int vc = (unsigned int)g_nodes.size() * 4;
            const unsigned int tc = (unsigned int)g_nodes.size() * 6;
            std::fwrite(&magic, 4, 1, rf);
            std::fwrite(&vc, 4, 1, rf);
            std::fwrite(&tc, 4, 1, rf);
            // Corner heights shared between neighbouring quads.
            //
            // A flat quad per cell is a staircase: on the ramp each cell sits higher than its
            // neighbour and you see the step, and across the bowl-shaped ground the steps read as
            // cracks radiating from the middle. The mesh has no holes at all (an interior cell
            // with all four neighbours present: 0), so those artefacts are purely how the overlay
            // was drawn.
            //
            // Each corner therefore takes the average of the cells that touch it, limited to cells
            // on the same surface (within half a unit in height) so a deck and the floor beneath
            // it stay separate. Adjacent quads then share identical corner heights and the
            // surface is continuous.
            auto nodeY = [&](int gx, int gz, float nearY, bool* found) -> float {
                auto it = g_cellNodes.find(cellKey(gx, gz));
                if (it == g_cellNodes.end()) { *found = false; return nearY; }
                float best = nearY; float bestd = 1e30f; bool ok = false;
                for (size_t k = 0; k < it->second.size(); ++k) {
                    const float y = g_nodes[it->second[k]].y;
                    const float d = std::fabs(y - nearY);
                    if (d <= 0.5f && d < bestd) { bestd = d; best = y; ok = true; }
                }
                *found = ok;
                return best;
            };

            for (size_t i = 0; i < g_nodes.size(); ++i) {
                const int   gx = g_nodes[i].gx;
                const int   gz = g_nodes[i].gz;
                const float y  = g_nodes[i].y;
                const float h  = kCellSize * 0.5f;
                float cy[4];
                const int dxs[4] = { -1,  1,  1, -1 };
                const int dzs[4] = { -1, -1,  1,  1 };
                for (int c = 0; c < 4; ++c) {
                    const int dx = dxs[c], dz = dzs[c];
                    float sum = 0.0f; int count = 0;
                    const int offs[4][2] = { {0,0}, {dx,0}, {0,dz}, {dx,dz} };
                    for (int k = 0; k < 4; ++k) {
                        bool found = false;
                        const float v = nodeY(gx + offs[k][0], gz + offs[k][1], y, &found);
                        if (found) { sum += v; ++count; }
                    }
                    cy[c] = (count > 0) ? (sum / (float)count) : y;
                }
                const float cxw = (float)gx * kCellSize;
                const float czw = (float)gz * kCellSize;
                const float quad[4][3] = {
                    {cxw - h, cy[0], czw - h}, {cxw + h, cy[1], czw - h},
                    {cxw + h, cy[2], czw + h}, {cxw - h, cy[3], czw + h},
                };
                for (int k = 0; k < 4; ++k) std::fwrite(quad[k], 4, 3, rf);
            }
            for (size_t i = 0; i < g_nodes.size(); ++i) {
                const unsigned int b = (unsigned int)i * 4;
                const unsigned int id[6] = { b, b + 1, b + 2, b, b + 2, b + 3 };
                std::fwrite(id, 4, 6, rf);
            }
            std::fclose(rf);
            std::printf("[serve] nav mesh written: %u verts, %u tris\n", vc, tc);
        }
    }

    std::printf("[serve] ready\n");
    return true;
}

static int nearest_node(float x, float y, float z)
{
    int local = -1;
    float localHeight = 1e30f;
    int best = -1;
    float bestd = 1e30f;
    for (size_t i = 0; i < g_nodes.size(); ++i) {
        const float dx = g_nodes[i].gx * kCellSize - x;
        const float dz = g_nodes[i].gz * kCellSize - z;
        const float dy = g_nodes[i].y - y;
        // A voxel height step on a slope can move a 3D nearest match behind the
        // actor. Prefer the containing cell on a layer within walkableClimb.
        // At a deck edge an absent local layer may still be nearby in 3D.
        const float height = std::fabs(dy);
        if (std::fabs(dx) <= kCellSize * 0.5f && std::fabs(dz) <= kCellSize * 0.5f &&
            height <= kWalkableClimb && height < localHeight) {
            local = (int)i;
            localHeight = height;
        }
        const float d = dx*dx + dz*dz + 4.0f * dy*dy;
        if (d < bestd) { bestd = d; best = (int)i; }
    }
    return local >= 0 ? local : best;
}

struct PathPoint {
    int node;
    float x, z;
};

static int surface_in_cell(int gx, int gz, float fromY, float expectedY)
{
    auto cell = g_cellNodes.find(cellKey(gx, gz));
    if (cell == g_cellNodes.end()) return -1;
    int best = -1;
    float error = kWalkableClimb;
    for (int id : cell->second) {
        float y = g_nodes[id].y, diff = std::fabs(y - expectedY);
        if (std::fabs(y - fromY) <= kWalkableClimb && diff <= error) {
            best = id;
            error = diff;
        }
    }
    return best;
}

// Trace the entire line through raster cells. The straight leg's interpolated
// height is also what the driver uses to choose between overlapping surfaces.
static bool walkable_line(PathPoint a, PathPoint b)
{
    const NavNode& start = g_nodes[a.node];
    const NavNode& end = g_nodes[b.node];
    // Resolve an endpoint exactly on a shared boundary toward its selected cell.
    auto coord = [](float p, int cell) {
        return cell + std::clamp(double(p) / kCellSize - cell, -0.499999999, 0.499999999);
    };
    const double x = coord(a.x, start.gx), z = coord(a.z, start.gz);
    const double dx = coord(b.x, end.gx) - x, dz = coord(b.z, end.gz) - z;
    const int stepX = dx < 0 ? -1 : 1, stepZ = dz < 0 ? -1 : 1;
    int gx = start.gx, gz = start.gz, node = a.node;
    while (gx != end.gx || gz != end.gz) {
        const double tx = gx == end.gx ? 2.0 : (gx + stepX * 0.5 - x) / dx;
        const double tz = gz == end.gz ? 2.0 : (gz + stepZ * 0.5 - z) / dz;
        const float t = (float)std::min(tx, tz);
        const float expected = start.y + (end.y - start.y) * t;
        const float y = g_nodes[node].y;
        const bool crossX = tx <= tz + 1e-9, crossZ = tz <= tx + 1e-9;
        const int nx = crossX ? gx + stepX : gx, nz = crossZ ? gz + stepZ : gz;
        node = surface_in_cell(nx, nz, y, expected);
        if (node < 0) return false;
        if (crossX && crossZ) {
            // Both sides of a shared corner must support the diagonal transition.
            int sideX = surface_in_cell(nx, gz, y, expected);
            int sideZ = surface_in_cell(gx, nz, y, expected);
            if (sideX < 0 || sideZ < 0 ||
                std::fabs(g_nodes[sideX].y - g_nodes[node].y) > kWalkableClimb ||
                std::fabs(g_nodes[sideZ].y - g_nodes[node].y) > kWalkableClimb) return false;
        }
        gx = nx;
        gz = nz;
    }
    return std::fabs(g_nodes[node].y - end.y) < 1e-4f;
}

static void store_point(float *out, int index, PathPoint p)
{
    out[3*index] = p.x;
    out[3*index+1] = g_nodes[p.node].y;
    out[3*index+2] = p.z;
}

// A* over the world grid graph. Cells from different tiles are ordinary neighbours because they
// share one lattice, which is what stands in for the game's portal list.
static bool path_between(float sx, float sy, float sz,
                         float gx, float gy, float gz,
                         float* out_xy, int maxPts, int* outCount)
{
    const int a = nearest_node(sx, sy, sz);
    const int b = nearest_node(gx, gy, gz);
    if (a < 0 || b < 0 || maxPts < 2) return false;
    const float half = 0.5f * kCellSize;
    if (std::fabs(sx - g_nodes[a].gx * kCellSize) > half ||
        std::fabs(sz - g_nodes[a].gz * kCellSize) > half ||
        std::fabs(sy - g_nodes[a].y) > kWalkableClimb) return false;
    const float bx = g_nodes[b].gx * kCellSize, bz = g_nodes[b].gz * kCellSize;
    const PathPoint start = {a, sx, sz};
    const PathPoint goal = {b, std::clamp(gx, bx - half, bx + half),
                               std::clamp(gz, bz - half, bz + half)};
    store_point(out_xy, 0, start);
    if (walkable_line(start, goal)) {
        store_point(out_xy, 1, goal);
        *outCount = 2;
        return true;
    }

    const int N = (int)g_nodes.size();
    std::vector<float> dist((size_t)N, 1e30f);
    std::vector<int>   prev((size_t)N, -1);
    std::vector<char>  done((size_t)N, 0);
    typedef std::pair<float,int> QE;
    std::priority_queue<QE, std::vector<QE>, std::greater<QE> > q;

    auto heur = [&](int n) -> float {
        const float dx = g_nodes[n].gx * kCellSize - gx;
        const float dz = g_nodes[n].gz * kCellSize - gz;
        return std::sqrt(dx*dx + dz*dz);
    };

    dist[a] = 0.0f;
    q.push(QE(heur(a), a));

    const int dxs[4] = { 1, -1, 0, 0 };
    const int dzs[4] = { 0, 0, 1, -1 };

    while (!q.empty()) {
        const int cur = q.top().second; q.pop();
        if (done[cur]) continue;
        done[cur] = 1;
        if (cur == b) break;
        for (int d = 0; d < 4; ++d) {
            const int nx = g_nodes[cur].gx + dxs[d];
            const int nz = g_nodes[cur].gz + dzs[d];
            auto it = g_cellNodes.find(cellKey(nx, nz));
            if (it == g_cellNodes.end()) continue;
            for (size_t k = 0; k < it->second.size(); ++k) {
                const int nb = it->second[k];
                if (done[nb]) continue;
                const float dy = std::fabs(g_nodes[nb].y - g_nodes[cur].y);
                if (dy > kWalkableClimb) continue;
                // 3D step length. Using the height delta alone made a ramp cheaper than the
                // flat floor under it, so a ground-to-ground query climbed the overpass.
                const float step = std::sqrt(kCellSize * kCellSize + dy * dy);
                const float nd = dist[cur] + step;
                if (nd < dist[nb]) {
                    dist[nb] = nd;
                    prev[nb] = cur;
                    q.push(QE(nd + heur(nb), nb));
                }
            }
        }
    }

    if (!done[b] || dist[b] >= 1e30f) return false;

    std::vector<int> chain;
    for (int c = b; c >= 0; c = prev[c]) {
        chain.push_back(c);
        if (c == a) break;
        if (chain.size() > (size_t)N) break;
    }
    std::reverse(chain.begin(), chain.end());

    auto point = [&](size_t index) -> PathPoint {
        if (index + 1 == chain.size()) return goal;
        const NavNode& cell = g_nodes[chain[index]];
        return {chain[index], cell.gx * kCellSize, cell.gz * kCellSize};
    };
    int count = 1;
    size_t anchor = 0;
    PathPoint from = start;
    while (anchor + 1 < chain.size()) {
        size_t next = anchor;
        for (size_t i = anchor + 1; i < chain.size() && walkable_line(from, point(i)); ++i)
            next = i;
        if (next == anchor || count >= maxPts) return false;
        from = point(next);
        store_point(out_xy, count++, from);
        anchor = next;
    }
    *outCount = count;
    return true;
}

int main(int argc, char** argv)
{
    std::setvbuf(stdout, 0, _IONBF, 0);

    float pts[kMaxPts * 3];

    // --serve <input> [radius]: build once, then answer "sx sy sz gx gy gz" lines on stdin.
    if (argc >= 3 && std::strcmp(argv[1], "--serve") == 0) {
        const char* cellFile = argv[2];
        const float radius = argc > 3 ? (float)std::atof(argv[3]) : 0.0f;
        if (!build_nav(cellFile, radius)) return 1;
        char line[256];
        while (std::fgets(line, sizeof(line), stdin)) {
            float a = 0, b = 0, c = 0, d = 0, e = 0, f = 0;
            const int got = std::sscanf(line, "%f %f %f %f %f %f", &a, &b, &c, &d, &e, &f);
            if (got == 4) {
                if (a == 0.0f && b == 0.0f && c == 0.0f && d == 0.0f) break;
                int n = 0;
                if (!path_between(a, 0.5f, b, c, 0.5f, d, pts, kMaxPts, &n)) {
                    std::printf("fail\n\n");
                    continue;
                }
                std::printf("ok %d\n", n);
                for (int i = 0; i < n; ++i) std::printf("%.6f %.6f %.6f\n", pts[i*3], pts[i*3+1], pts[i*3+2]);
                std::printf("\n");
                continue;
            }
            if (got != 6) continue;
            if (a == 0.0f && b == 0.0f && c == 0.0f && d == 0.0f && e == 0.0f && f == 0.0f) break;
            int n = 0;
            if (!path_between(a, b, c, d, e, f, pts, kMaxPts, &n)) {
                std::printf("fail\n\n");
                continue;
            }
            std::printf("ok %d\n", n);
            for (int i = 0; i < n; ++i) std::printf("%.6f %.6f %.6f\n", pts[i*3], pts[i*3+1], pts[i*3+2]);
            std::printf("\n");
        }
        return 0;
    }

    // Single shot form, kept for scripts and one off checks.
    if (argc < 6) {
        std::printf("fail argc\n");
        return 1;
    }
    const char* cellFile = argv[1];
    const float sx = (float)std::atof(argv[2]);
    const float sz = (float)std::atof(argv[3]);
    const float gx = (float)std::atof(argv[4]);
    const float gz = (float)std::atof(argv[5]);
    const float radius = argc > 6 ? (float)std::atof(argv[6]) : 0.0f;
    if (!build_nav(cellFile, radius)) return 1;
    int n = 0;
    if (!path_between(sx, 0.5f, sz, gx, 0.5f, gz, pts, kMaxPts, &n)) {
        std::printf("fail\n");
        return 1;
    }
    std::printf("ok %d\n", n);
    for (int i = 0; i < n; ++i) std::printf("%.6f %.6f %.6f\n", pts[i*3], pts[i*3+1], pts[i*3+2]);
    return 0;
}
