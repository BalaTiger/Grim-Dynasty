// Navigation mesh builder for the reconstruction.
//
// What the shipped game does, as far as its binaries establish:
//
//   Engine.dll contains exactly these Recast strings and no others:
//     rcBuildCompactHeightfield: Out of memory 'chf.cells' / 'chf.spans' / 'chf.areas'
//     rcBuildCompactHeightfield: Heightfield has too many layers %d (max: %d)
//     rcBuildHeightfieldLayers: Out of memory 'srcReg' / 'sweeps' / 'regs' / 'layers'
//                              'heights' / 'areas' / 'cons'
//     rcBuildHeightfieldLayers: Region ID overflow.
//   and the game's own stage errors: Error creating heightfield!, Error creating compact
//   heightfield!, Error eroding walkable areas!, Error building heightfield layers!.
//
//   There is no rcBuildContours, no rcBuildPolyMesh, no rcBuildPolyMeshDetail, no
//   rcBuildRegions, no Detour string at all.
//
//   GAME::NavMesh is filled through three setters whose parameter types match three plain
//   arrays: SetVertexData(Vec3 const*, unsigned, bool), SetIndexData(unsigned const*, unsigned,
//   bool) and SetFaceData(unsigned char const*, unsigned, bool). NavMeshBuilder::Create has
//   overloads for Level, Entity and Portal, each producing one NavMesh, and
//   NavManager::CreateNavigationData takes a vector<NavMesh*>, a vector<OBBox>, a vector<NavArea>
//   and a vector<NavPortal>.
//
// So the game builds the walkable region with Recast up to the layer stage, then makes its own
// triangle mesh out of the layer grids and its own connectivity, and links separate meshes
// through portals. It never traces contours or merges polygons.
//
// That is what this program does now. The previous version put the compact heightfield through
// rcBuildContours and rcBuildPolyMesh, and on a flat plate 68 by 40 units with two parallel
// slits it returned 285 polygons of which 108 were empty and 34 had a single vertex, with the
// southern band missing entirely. Building the mesh from the layer grid instead gives 8704
// cells in three bands with no gap, which is the topology the input actually describes.
//
// Pipeline:
//   rcCreateHeightfield
//   rcRasterizeTriangles
//   rcMarkWalkableTriangles
//   rcBuildCompactHeightfield
//   rcErodeWalkableArea            only when a radius is given
//   rcBuildHeightfieldLayers
//   -> per layer: one quad per walkable cell, two triangles each, neighbour links from cons
//   -> A* over the resulting cell graph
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

// rcBuildHeightfieldLayers caps the number of stacked surfaces it will separate, and the arch
// in this test level exceeds the default 63: a continuous slope rasterises into many thin height
// bands and each band counts as a candidate layer. The cap is a compile time constant in
// RecastLayers.cpp, so it is raised here before the header is read.
#define RC_MAX_LAYERS_DEF 255

#include "Recast.h"
#include "RecastAlloc.h"

// Recast marks an unset neighbour with this value in the packed cons byte.
static const int RC_NOT_CONNECTED_C = 0x3f;

struct NavVertex { float x, y, z; };

struct NavPoly {
    int v[4];          // corner indices, -1 when unused
    int nverts;
    float cx, cy, cz;  // centre, for nearest lookup
};

struct NavLayer {
    int      width, height;
    float    cs, ch;
    float    bmin[3];
    int      hmin, hmax;
    std::vector<unsigned char> heights, areas, cons;
};

struct NavData {
    std::vector<NavVertex> verts;
    std::vector<NavPoly>   polys;
    std::vector<NavLayer>  layers;
    // Graph over cells: each cell indexes one entry; -1 marks not walkable.
    std::vector<int>       cellToPoly;
    int                    layerWidth = 0, layerHeight = 0;
};

static NavData g_nav;

// A context that actually prints. rcContext's default implementation discards the message, and
// with it went the only explanation of why a stage failed: the build reported "fail layers" and
// nothing else, several rounds in a row.
class PrintContext : public rcContext
{
public:
    PrintContext() : rcContext(true) {}
protected:
    void doLog(rcLogCategory cat, const char* msg, int len) override
    {
        const char* tag = (cat == RC_LOG_ERROR) ? "ERROR" : (cat == RC_LOG_WARNING ? "WARN" : "INFO");
        std::printf("[rc %s] %.*s\n", tag, len, msg);
    }
};

static bool build_nav(const char* cellFile, float radius)
{
    std::printf("[serve] building from %s\n", cellFile);
    // Pin Recast's allocator before anything allocates. Recast keeps global function pointers
    // for allocation and left to itself ended up straddling two heaps under this runtime, which
    // made stage counts change between runs on identical input.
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

    const int cellCount = (int)cells.size() / 2;
    if (!fromTriangles && cellCount <= 0) { std::printf("fail nocells\n"); return false; }
    if (fromTriangles) {
        std::printf("[serve] triangle input: %d verts, %d tris\n",
                    (int)(verts.size()/3), (int)(tris.size()/3));
    }

    float bmin[3], bmax[3];
    if (fromTriangles) {
        bmin[0] = bmin[1] = bmin[2] =  1e30f;
        bmax[0] = bmax[1] = bmax[2] = -1e30f;
        for (size_t i = 0; i < verts.size(); i += 3) {
            for (int a = 0; a < 3; ++a) {
                if (verts[i+a] < bmin[a]) bmin[a] = verts[i+a];
                if (verts[i+a] > bmax[a]) bmax[a] = verts[i+a];
            }
        }
        bmin[1] -= 1.0f;
        bmax[1] += 1.0f;
        bmin[0] -= 1.0f; bmin[2] -= 1.0f;
        bmax[0] += 1.0f; bmax[2] += 1.0f;
    } else {
        int cx0 = cells[0], cx1 = cells[0], cz0 = cells[1], cz1 = cells[1];
        for (int i = 0; i < cellCount; ++i) {
            if (cells[i * 2] < cx0) cx0 = cells[i * 2];
            if (cells[i * 2] > cx1) cx1 = cells[i * 2];
            if (cells[i * 2 + 1] < cz0) cz0 = cells[i * 2 + 1];
            if (cells[i * 2 + 1] > cz1) cz1 = cells[i * 2 + 1];
        }
        bmin[0] = (float)cx0; bmin[1] = 0.0f; bmin[2] = (float)cz0;
        bmax[0] = (float)(cx1 + 1); bmax[1] = 8.0f; bmax[2] = (float)(cz1 + 1);
    }
    const float cs = 0.5f;
    const float ch = 0.5f;
    std::printf("[serve] bmin=(%.1f,%.1f,%.1f) bmax=(%.1f,%.1f,%.1f)\n",
                bmin[0],bmin[1],bmin[2],bmax[0],bmax[1],bmax[2]);

    PrintContext ctx;
    const int width = (int)((bmax[0] - bmin[0]) / cs + 0.5f);
    const int height = (int)((bmax[2] - bmin[2]) / cs + 0.5f);
    if (width <= 0 || height <= 0 || width > 4096 || height > 4096) {
        std::printf("fail dims %d %d\n", width, height);
        return false;
    }

    rcHeightfield* hf = rcAllocHeightfield();
    if (!hf) { std::printf("fail alloc hf\n"); return false; }
    if (!rcCreateHeightfield(&ctx, *hf, width, height, bmin, bmax, cs, ch)) {
        std::printf("fail create heightfield\n");
        return false;
    }

    std::vector<float> triVerts;
    std::vector<int>   triIdx;
    int triCount = 0;
    if (fromTriangles) {
        triVerts = verts;
        triIdx   = tris;
        triCount = (int)(tris.size() / 3);
    } else {
        triVerts.reserve(cellCount * 12);
        for (int i = 0; i < cellCount; ++i) {
            const float x0 = (float)cells[i * 2];
            const float z0 = (float)cells[i * 2 + 1];
            const float x1 = x0 + 1.0f;
            const float z1 = z0 + 1.0f;
            const float y = 0.5f;
            const float quad[12] = {
                x0, y, z0,  x0, y, z1,  x1, y, z1,  x1, y, z0,
            };
            triVerts.insert(triVerts.end(), quad, quad + 12);
        }
        triCount = cellCount * 2;
        triIdx.reserve(triCount * 3);
        for (int i = 0; i < cellCount; ++i) {
            const int b = i * 4;
            // Wound so the normal points up, otherwise rcMarkWalkableTriangles rejects them.
            triIdx.push_back(b + 0); triIdx.push_back(b + 1); triIdx.push_back(b + 2);
            triIdx.push_back(b + 0); triIdx.push_back(b + 2); triIdx.push_back(b + 3);
        }
    }
    const int vertCount = (int)(triVerts.size() / 3);

    std::vector<unsigned char> triArea((size_t)triCount, 0);
    rcMarkWalkableTriangles(&ctx, 45.0f, triVerts.data(), vertCount,
                            triIdx.data(), triCount, triArea.data());
    if (!rcRasterizeTriangles(&ctx, triVerts.data(), vertCount, triIdx.data(),
                              triArea.data(), triCount, *hf, 0)) {
        std::printf("fail rasterize\n");
        return false;
    }

    rcCompactHeightfield* chf = rcAllocCompactHeightfield();
    if (!chf) { std::printf("fail alloc chf\n"); return false; }
    // walkableHeight is in voxels and ch is 0.5, so 3 means 1.5 world units of headroom. A
    // surface under another one survives only if the gap clears that, which is what keeps an
    // overpass passage walkable while rejecting two surfaces one cell apart.
    if (!rcBuildCompactHeightfield(&ctx, 3, 2, *hf, *chf)) {
        std::printf("fail compact\n");
        return false;
    }
    rcFreeHeightField(hf);

    if (radius > 0.0f) {
        if (!rcErodeWalkableArea(&ctx, (int)std::ceil(radius / cs), *chf)) {
            std::printf("fail erode\n");
            return false;
        }
    }

    // The layer stage. This is the last Recast step the game uses: past this point it makes its
    // own vertices, indices and face data instead of tracing contours.
    rcHeightfieldLayerSet* lset = rcAllocHeightfieldLayerSet();
    if (!lset) { std::printf("fail alloc lset\n"); return false; }
    if (!rcBuildHeightfieldLayers(&ctx, *chf, 0, 3, *lset)) {
        std::printf("fail layers\n");
        rcFreeHeightfieldLayerSet(lset);
        return false;
    }

    g_nav.layers.clear();
    g_nav.verts.clear();
    g_nav.polys.clear();
    g_nav.cellToPoly.clear();
    g_nav.layerWidth = lset->layers ? lset->layers[0].width : 0;
    g_nav.layerHeight = lset->layers ? lset->layers[0].height : 0;

    int totalCells = 0, totalPolys = 0;
    for (int li = 0; li < lset->nlayers; ++li) {
        const rcHeightfieldLayer* lay = &lset->layers[li];

        NavLayer nl;
        nl.width = lay->width;  nl.height = lay->height;
        nl.cs = lay->cs;        nl.ch = lay->ch;
        nl.bmin[0] = lay->bmin[0]; nl.bmin[1] = lay->bmin[1]; nl.bmin[2] = lay->bmin[2];
        nl.hmin = lay->hmin;    nl.hmax = lay->hmax;
        const int n = lay->width * lay->height;
        nl.heights.assign(lay->heights, lay->heights + n);
        nl.areas.assign(lay->areas, lay->areas + n);
        nl.cons.assign(lay->cons, lay->cons + n);

        const int basePoly = (int)g_nav.polys.size();
        std::vector<int> localToPoly((size_t)n, -1);
        int cellInLayer = 0;

        // One quad per walkable cell, two triangles expressed as one 4 corner polygon. The
        // height is the span top, matching how the game fills SetVertexData from the grid.
        for (int gy = 0; gy < lay->height; ++gy) {
            for (int gx = 0; gx < lay->width; ++gx) {
                const int k = gy * lay->width + gx;
                if (lay->heights[k] == 255 || lay->areas[k] == 0) continue;
                const float wx0 = lay->bmin[0] + gx * lay->cs;
                const float wz0 = lay->bmin[2] + gy * lay->cs;
                const float wx1 = wx0 + lay->cs;
                const float wz1 = wz0 + lay->cs;
                const float wy  = lay->bmin[1] + (lay->heights[k] + 1) * lay->ch;
                // Sloped quad. Each corner takes the height of the surface at that corner rather
                // than the height of the cell centre, so a ramp becomes a tilted quad instead of
                // a staircase of level tiles. The step was visible as the figure's height jumping
                // a whole ch (0.5) at every cell boundary while walking up.
                //
                // The corner height comes from the neighbouring spans where they exist, which is
                // what a continuous surface needs; a missing neighbour falls back to this cell's
                // own height so holes stay flat.
                auto cornerY = [&](int cgx, int cgy) -> float {
                    int sx = cgx, sy = cgy;
                    if (sx < 0) sx = 0; else if (sx >= lay->width) sx = lay->width - 1;
                    if (sy < 0) sy = 0; else if (sy >= lay->height) sy = lay->height - 1;
                    // Average the samples around the corner, so a single cell cannot tilt the
                    // whole quad towards itself.
                    float sum = 0.0f;
                    int cnt = 0;
                    const int ox[4] = { cgx - 1, cgx, cgx - 1, cgx };
                    const int oy[4] = { cgy - 1, cgy - 1, cgy, cgy };
                    for (int t = 0; t < 4; ++t) {
                        int tx = ox[t], ty = oy[t];
                        if (tx < 0 || ty < 0 || tx >= lay->width || ty >= lay->height) continue;
                        const int tk = ty * lay->width + tx;
                        if (lay->heights[tk] == 255 || lay->areas[tk] == 0) continue;
                        sum += lay->bmin[1] + (lay->heights[tk] + 1) * lay->ch;
                        ++cnt;
                    }
                    if (cnt == 0) return wy;
                    return sum / (float)cnt;
                };
                const float y00 = cornerY(gx,     gy);
                const float y10 = cornerY(gx + 1, gy);
                const float y11 = cornerY(gx + 1, gy + 1);
                const float y01 = cornerY(gx,     gy + 1);
                const int vb = (int)g_nav.verts.size();
                g_nav.verts.push_back({wx0, y00, wz0});
                g_nav.verts.push_back({wx1, y10, wz0});
                g_nav.verts.push_back({wx1, y11, wz1});
                g_nav.verts.push_back({wx0, y01, wz1});
                NavPoly np;
                np.v[0] = vb + 0; np.v[1] = vb + 1; np.v[2] = vb + 2; np.v[3] = vb + 3;
                np.nverts = 4;
                np.cx = (wx0 + wx1) * 0.5f;
                np.cy = wy;
                np.cz = (wz0 + wz1) * 0.5f;
                localToPoly[(size_t)k] = (int)g_nav.polys.size();
                g_nav.polys.push_back(np);
                ++cellInLayer;
            }
        }
        totalCells += cellInLayer;
        totalPolys += cellInLayer;
        g_nav.layers.push_back(nl);
        (void)basePoly;
        {
            // Distribution of area values and connectivity, straight from the layer grid, so a
            // mismatch between what the grid says and what the walk finds can be localised.
            int areaZero = 0, areaOther = 0, hEmpty = 0;
            int conEastOpen = 0, conWestOpen = 0;
            std::vector<int> areaVals(256, 0);
            for (int gy = 0; gy < lay->height; ++gy) {
                for (int gx = 0; gx < lay->width; ++gx) {
                    const int k = gy * lay->width + gx;
                    if (lay->heights[k] == 255) { ++hEmpty; continue; }
                    ++areaVals[lay->areas[k] & 0xff];
                    if (lay->areas[k] == 0) ++areaZero; else ++areaOther;
                    if (((lay->cons[k] >> (3*6)) & 0x3f) != RC_NOT_CONNECTED_C) ++conEastOpen;
                    if (((lay->cons[k] >> (0*6)) & 0x3f) != RC_NOT_CONNECTED_C) ++conWestOpen;
                }
            }
            std::printf("[rc] layer %d: %dx%d cs=%.2f ch=%.2f y=[%d,%d] cells=%d emptyH=%d area0=%d areaOther=%d eastOpen=%d westOpen=%d\n",
                        li, lay->width, lay->height, lay->cs, lay->ch,
                        lay->hmin, lay->hmax, cellInLayer, hEmpty, areaZero, areaOther,
                        conEastOpen, conWestOpen);
            std::printf("[rc]   area values:");
            for (int v = 0; v < 256; ++v) if (areaVals[v]) std::printf(" %d:%d", v, areaVals[v]);
            std::printf("\n");
        }
    }
    std::printf("[rc] layers=%d cells=%d polys=%d verts=%d\n",
                lset->nlayers, totalCells, totalPolys, (int)g_nav.verts.size());

    // How many cross layer links exist, and between which pairs of heights. Without these the
    // deck and the ground are separate graphs.
    {
        int links = 0, same = 0, rejected = 0;
        for (size_t li2 = 0; li2 < g_nav.layers.size(); ++li2) {
            const NavLayer& A = g_nav.layers[li2];
            for (int gy2 = 0; gy2 < A.height; ++gy2) {
                for (int gx2 = 0; gx2 < A.width; ++gx2) {
                    const int k2 = gy2 * A.width + gx2;
                    if (A.heights[k2] == 255 || A.areas[k2] == 0) continue;
                    const float wx = A.bmin[0] + (gx2 + 0.5f) * A.cs;
                    const float wz = A.bmin[2] + (gy2 + 0.5f) * A.cs;
                    const float yh = A.bmin[1] + (A.heights[k2] + 1) * A.ch;
                    for (size_t lj = 0; lj < g_nav.layers.size(); ++lj) {
                        if (lj == li2) continue;
                        const NavLayer& B = g_nav.layers[lj];
                        const int oxb = (int)std::floor((wx - B.bmin[0]) / B.cs);
                        const int ozb = (int)std::floor((wz - B.bmin[2]) / B.cs);
                        static const int qx[5] = {0,1,-1,0,0};
                        static const int qz[5] = {0,0,0,1,-1};
                        for (int t3 = 0; t3 < 5; ++t3) {
                            const int ox = oxb + qx[t3];
                            const int oz = ozb + qz[t3];
                            if (ox < 0 || oz < 0 || ox >= B.width || oz >= B.height) continue;
                            const int kb = oz * B.width + ox;
                            if (B.heights[kb] == 255 || B.areas[kb] == 0) continue;
                            const float yt = B.bmin[1] + (B.heights[kb] + 1) * B.ch;
                            if (std::fabs(yt - yh) <= 1.0f) { ++links; if (std::fabs(yt-yh) < 0.01f) ++same; }
                            else ++rejected;
                        }
                    }
                }
            }
        }
        std::printf("[rc] portals: total=%d coplanar=%d rejectedByHeight=%d\n", links, same, rejected);
    }

    rcFreeHeightfieldLayerSet(lset);
    rcFreeCompactHeightfield(chf);

    if (g_nav.polys.empty()) { std::printf("fail nopolys\n"); return false; }

    // Optional dump so the topology can be drawn and inspected.
    {
        std::FILE* df = std::fopen("navpoly_dump.txt", "w");
        if (df) {
            std::fprintf(df, "MESH %d %d %d\n", (int)g_nav.verts.size(),
                         (int)g_nav.polys.size(), (int)g_nav.layers.size());
            for (size_t i = 0; i < g_nav.verts.size(); ++i) {
                std::fprintf(df, "V %.4f %.4f %.4f\n",
                             g_nav.verts[i].x, g_nav.verts[i].y, g_nav.verts[i].z);
            }
            for (size_t i = 0; i < g_nav.polys.size(); ++i) {
                std::fprintf(df, "P %d", g_nav.polys[i].nverts);
                for (int k = 0; k < g_nav.polys[i].nverts; ++k) {
                    std::fprintf(df, " %d", g_nav.polys[i].v[k]);
                }
                std::fprintf(df, "\n");
            }
            std::fclose(df);
            std::printf("[serve] mesh dumped to navpoly_dump.txt\n");
        }

        // A binary copy for the renderer, which draws the navigation mesh over the scene.
        // Format: magic NAVG, then u32 vertCount, u32 polyCount, then verts as 3 floats each,
        // then per polygon a u32 vertex count followed by that many u32 indices. Written in
        // world units so the client needs no transform.
        // Build the shared vertex list first, then write the file in one pass. The earlier
        // version wrote a header, rewound with fseek to patch the counts, and produced a zero
        // byte file: the rewind left the stream in a state the flush did not recover from.
        {
            struct Key { float x, y, z; };
            std::vector<Key> uverts;
            std::vector<unsigned int> utris;
            std::vector<std::pair<long long, unsigned int> > lookup;
            lookup.reserve(g_nav.verts.size());
            auto keyOf = [](const NavVertex& v) -> long long {
                const long long qx = (long long)std::llround(v.x * 1000.0f);
                const long long qy = (long long)std::llround(v.y * 1000.0f);
                const long long qz = (long long)std::llround(v.z * 1000.0f);
                return (qx * 73856093LL) ^ (qy * 19349663LL) ^ (qz * 83492791LL);
            };
            auto findOrAdd = [&](const NavVertex& v) -> unsigned int {
                const long long k = keyOf(v);
                for (size_t t = 0; t < lookup.size(); ++t) {
                    if (lookup[t].first != k) continue;
                    const Key& e = uverts[lookup[t].second];
                    if (std::fabs(e.x - v.x) < 1e-3f && std::fabs(e.y - v.y) < 1e-3f &&
                        std::fabs(e.z - v.z) < 1e-3f) return lookup[t].second;
                }
                const unsigned int id = (unsigned int)uverts.size();
                Key nk = { v.x, v.y, v.z };
                uverts.push_back(nk);
                lookup.push_back(std::make_pair(k, id));
                return id;
            };
            for (size_t i = 0; i < g_nav.polys.size(); ++i) {
                const NavPoly& np = g_nav.polys[i];
                if (np.nverts < 3) continue;
                unsigned int ids[4];
                for (int k = 0; k < np.nverts; ++k)
                    ids[k] = findOrAdd(g_nav.verts[np.v[k]]);
                for (int k = 1; k + 1 < np.nverts; ++k) {
                    utris.push_back(ids[0]);
                    utris.push_back(ids[k]);
                    utris.push_back(ids[k + 1]);
                }
            }
            std::FILE* rf = std::fopen("navmesh_render.bin", "wb");
            if (rf) {
                const unsigned int magic = 0x4756414Eu;   // 'NAVG'
                const unsigned int vc = (unsigned int)uverts.size();
                const unsigned int tc = (unsigned int)(utris.size() / 3);
                std::fwrite(&magic, 4, 1, rf);
                std::fwrite(&vc, 4, 1, rf);
                std::fwrite(&tc, 4, 1, rf);
                for (size_t i = 0; i < uverts.size(); ++i) {
                    const float v3[3] = { uverts[i].x, uverts[i].y, uverts[i].z };
                    std::fwrite(v3, 4, 3, rf);
                }
                for (size_t i = 0; i < utris.size(); ++i) {
                    std::fwrite(&utris[i], 4, 1, rf);
                }
                std::fclose(rf);
                std::printf("[serve] nav mesh written for the renderer: %u verts, %u tris\n", vc, tc);
            }
        }
    }
    if (false) {
        std::FILE* rf = 0;
        if (rf) {
            const unsigned int magic = 0;
            const unsigned int vc = 0;
            const unsigned int pc = 0;
            // Emit triangles with shared vertices.
            //
            // Writing four fresh corners per cell produced 111 MB for 10196 cells, which is a
            // lot of video memory for a debug overlay. Corners are merged by position instead,
            // and each quad becomes two triangles, so the file carries the minimum a triangle
            // list needs.
            struct Key { float x, y, z; };
            std::vector<Key> uverts;
            std::vector<unsigned int> utris;
            {
                // Quantise to a thousandth of a unit so neighbouring cells share their corners.
                std::vector<std::pair<long long, unsigned int> > lookup;
                lookup.reserve(g_nav.verts.size());
                auto keyOf = [](const NavVertex& v) -> long long {
                    const long long qx = (long long)std::llround(v.x * 1000.0f);
                    const long long qy = (long long)std::llround(v.y * 1000.0f);
                    const long long qz = (long long)std::llround(v.z * 1000.0f);
                    return (qx * 73856093LL) ^ (qy * 19349663LL) ^ (qz * 83492791LL);
                };
                auto findOrAdd = [&](const NavVertex& v) -> unsigned int {
                    const long long k = keyOf(v);
                    for (size_t t = 0; t < lookup.size(); ++t) {
                        if (lookup[t].first != k) continue;
                        const Key& e = uverts[lookup[t].second];
                        if (std::fabs(e.x - v.x) < 1e-3f && std::fabs(e.y - v.y) < 1e-3f &&
                            std::fabs(e.z - v.z) < 1e-3f) return lookup[t].second;
                    }
                    const unsigned int id = (unsigned int)uverts.size();
                    Key nk = { v.x, v.y, v.z };
                    uverts.push_back(nk);
                    lookup.push_back(std::make_pair(k, id));
                    return id;
                };
                for (size_t i = 0; i < g_nav.polys.size(); ++i) {
                    const NavPoly& np = g_nav.polys[i];
                    if (np.nverts < 3) continue;
                    unsigned int ids[4];
                    for (int k = 0; k < np.nverts; ++k)
                        ids[k] = findOrAdd(g_nav.verts[np.v[k]]);
                    for (int k = 1; k + 1 < np.nverts; ++k) {
                        utris.push_back(ids[0]);
                        utris.push_back(ids[k]);
                        utris.push_back(ids[k + 1]);
                    }
                }
            }
            const unsigned int uvc = (unsigned int)uverts.size();
            const unsigned int utc = (unsigned int)(utris.size() / 3);
            std::fseek(rf, 4, SEEK_SET);
            std::fwrite(&uvc, 4, 1, rf);
            std::fwrite(&utc, 4, 1, rf);
            for (size_t i = 0; i < uverts.size(); ++i) {
                const float v3[3] = { uverts[i].x, uverts[i].y, uverts[i].z };
                std::fwrite(v3, 4, 3, rf);
            }
        }
    }

    std::printf("[serve] ready\n");
    return true;
}

// Nearest polygon to a world point, preferring the same height when several are close. This is
// the counterpart of the game's FindClosestPointOnPathMesh.
static int nearest_poly(float x, float y, float z)
{
    int best = -1;
    float bestd = 1e30f;
    for (size_t i = 0; i < g_nav.polys.size(); ++i) {
        const NavPoly& p = g_nav.polys[i];
        const float dx = p.cx - x, dz = p.cz - z, dy = p.cy - y;
        // Horizontal distance dominates; the vertical term only breaks ties between layers.
        const float d = dx*dx + dz*dz + 4.0f * dy*dy;
        if (d < bestd) { bestd = d; best = (int)i; }
    }
    return best;
}

// Walk the polygon graph.
//
// Cells are connected when Recast's packed neighbour byte says so. That byte holds four 6 bit
// fields, one per direction, with 0x3f meaning "not connected": rcGetCon is
// (con >> (dir*6)) & 0x3f. Reading it as 2 bit fields per direction was the first mistake here
// and it made the middle and southern bands appear unreachable even though they were intact.
static bool path_between(float sx, float sy, float sz,
                         float gx, float gy, float gz,
                         float* out_xy, int maxPts, int* outCount)
{
    const int a = nearest_poly(sx, sy, sz);
    const int b = nearest_poly(gx, gy, gz);
    if (a < 0 || b < 0) return false;
    if (a == b) {
        if (maxPts < 2) return false;
        out_xy[0] = sx; out_xy[1] = sz;
        out_xy[2] = gx; out_xy[3] = gz;
        *outCount = 2;
        return true;
    }

    const int N = (int)g_nav.polys.size();

    // Polygon index for each (layer, cell) so neighbour lookup is O(1).
    std::vector<std::vector<int> > cellPoly;
    cellPoly.reserve(g_nav.layers.size());
    for (size_t li = 0; li < g_nav.layers.size(); ++li) {
        const NavLayer& L = g_nav.layers[li];
        std::vector<int> m((size_t)L.width * L.height, -1);
        cellPoly.push_back(m);
    }
    {
        int idx = 0;
        for (size_t li = 0; li < g_nav.layers.size(); ++li) {
            const NavLayer& L = g_nav.layers[li];
            for (int gy2 = 0; gy2 < L.height; ++gy2) {
                for (int gx2 = 0; gx2 < L.width; ++gx2) {
                    const int k = gy2 * L.width + gx2;
                    if (L.heights[k] == 255 || L.areas[k] == 0) continue;
                    if (idx < N) cellPoly[li][(size_t)k] = idx++;
                }
            }
        }
    }
    // Reverse map, polygon -> (layer, cell index).
    std::vector<int> polyLayer((size_t)N, -1), polyCell((size_t)N, -1);
    for (size_t li = 0; li < cellPoly.size(); ++li) {
        for (size_t k = 0; k < cellPoly[li].size(); ++k) {
            const int pi = cellPoly[li][k];
            if (pi >= 0 && pi < N) { polyLayer[pi] = (int)li; polyCell[pi] = (int)k; }
        }
    }

    std::vector<float> dist((size_t)N, 1e30f);
    std::vector<int>   prev((size_t)N, -1);
    std::vector<char>  done((size_t)N, 0);
    typedef std::pair<float,int> QE;
    std::priority_queue<QE, std::vector<QE>, std::greater<QE> > q;

    dist[a] = 0.0f;
    q.push(QE(0.0f, a));

    const int dxs[4] = {-1, 0, 0, 1};
    const int dys[4] = {0, -1, 1, 0};

    while (!q.empty()) {
        const int cur = q.top().second; q.pop();
        if (done[cur]) continue;
        done[cur] = 1;
        if (cur == b) break;
        const int li = polyLayer[cur], ck = polyCell[cur];
        if (li < 0 || ck < 0) continue;
        const NavLayer& lay = g_nav.layers[li];
        const int gx0 = ck % lay.width, gy0 = ck / lay.width;
        const unsigned int cons = lay.cons[(size_t)ck];
        // Cross layer links, the counterpart of the game's NavPortal: two surfaces that touch
        // at the same place and whose heights are within a step of one another are joined.
        // Without this the deck and the ground under it are separate graphs, because cons only
        // ever describes neighbours inside one layer.
        for (size_t ol = 0; ol < g_nav.layers.size(); ++ol) {
            if ((int)ol == li) continue;
            const NavLayer& oth = g_nav.layers[ol];
            if (oth.cs <= 0.0f) continue;
            // Locate the current cell in the other layer by world position.
            const float wx = lay.bmin[0] + (gx0 + 0.5f) * lay.cs;
            const float wz = lay.bmin[2] + (gy0 + 0.5f) * lay.cs;
            const int ox0 = (int)std::floor((wx - oth.bmin[0]) / oth.cs);
            const int oz0 = (int)std::floor((wz - oth.bmin[2]) / oth.cs);
            const float yHere = lay.bmin[1] + (lay.heights[ck] + 1) * lay.ch;
            // Look at the cell itself and its four neighbours. Layers partition the same ground
            // into different pieces, so the two sides of a seam sit side by side rather than on
            // top of each other: searching only the identical cell found 70 links and none of
            // them coplanar, which left the left and right strips unable to reach the bands.
            static const int nox[5] = {0, 1, -1, 0, 0};
            static const int noz[5] = {0, 0, 0, 1, -1};
            for (int t2 = 0; t2 < 5; ++t2) {
                const int ox = ox0 + nox[t2];
                const int oz = oz0 + noz[t2];
                if (ox < 0 || oz < 0 || ox >= oth.width || oz >= oth.height) continue;
                const int ok2 = oz * oth.width + ox;
                if (oth.heights[ok2] == 255 || oth.areas[ok2] == 0) continue;
                const float yThere = oth.bmin[1] + (oth.heights[ok2] + 1) * oth.ch;
                if (std::fabs(yThere - yHere) > 1.0f) continue;   // walkableClimb
                const int np2 = cellPoly[ol][(size_t)ok2];
                if (np2 < 0) continue;
                const float w2 = std::fabs(yThere - yHere) + 0.01f;
                const float nd2 = dist[cur] + w2;
                if (nd2 < dist[np2]) {
                    dist[np2] = nd2;
                    prev[np2] = cur;
                    q.push(QE(nd2, np2));
                }
            }
        }

        for (int d = 0; d < 4; ++d) {
            const int nb = (int)((cons >> (d * 6)) & 0x3f);
            if (nb == RC_NOT_CONNECTED_C) continue;
            const int nx = gx0 + dxs[d];
            const int ny = gy0 + dys[d];
            if (nx < 0 || ny < 0 || nx >= lay.width || ny >= lay.height) continue;
            const int nk = ny * lay.width + nx;
            if (lay.heights[nk] == 255 || lay.areas[nk] == 0) continue;
            // rcGetCon yields the neighbour's span index, not its cell index.
            if (nb >= (int)lay.areas.size()) continue;
            const int np = cellPoly[li][(size_t)nk];
            if (np < 0) continue;
            const float w = std::sqrt(
                (g_nav.polys[np].cx - g_nav.polys[cur].cx) * (g_nav.polys[np].cx - g_nav.polys[cur].cx) +
                (g_nav.polys[np].cz - g_nav.polys[cur].cz) * (g_nav.polys[np].cz - g_nav.polys[cur].cz));
            const float nd = dist[cur] + (w > 1e-6f ? w : 1.0f);
            if (nd < dist[np]) {
                dist[np] = nd;
                prev[np] = cur;
                q.push(QE(nd, np));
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

    // Keep the start, the goal, and where the direction changes, but never across a layer
    // change: a chain that steps from the ground onto the deck has a jump in height between
    // consecutive cells, and treating that as an ordinary segment produced waypoints strung
    // across the level.
    // One point per cell, not one per corner.
    //
    // Simplifying to corners let a leg run straight between two far apart waypoints, and the
    // caller walks that straight line. Where the level has a slit the line crossed it with both
    // endpoints on solid ground, so the figure jammed against the edge of the hole. Consecutive
    // cells in the chain are neighbours by construction, so emitting them all means every leg is
    // one cell long and cannot span anything.
    {
        std::vector<std::pair<float,float> > dense;
        dense.push_back(std::make_pair(sx, sz));
        for (size_t i = 0; i < chain.size(); ++i)
            dense.push_back(std::make_pair(g_nav.polys[chain[i]].cx,
                                           g_nav.polys[chain[i]].cz));
        dense.push_back(std::make_pair(gx, gz));
        int nd = 0;
        for (size_t i = 0; i < dense.size() && nd / 2 < maxPts; ++i) {
            out_xy[nd++] = dense[i].first;
            out_xy[nd++] = dense[i].second;
        }
        *outCount = nd / 2;
        return true;
    }

    std::vector<std::pair<float,float> > pts;
    pts.push_back(std::make_pair(sx, sz));
    for (size_t i = 1; i + 1 < chain.size(); ++i) {
        if (polyLayer[chain[i - 1]] != polyLayer[chain[i]] ||
            polyLayer[chain[i]] != polyLayer[chain[i + 1]]) {
            pts.push_back(std::make_pair(g_nav.polys[chain[i]].cx,
                                         g_nav.polys[chain[i]].cz));
            continue;
        }
        const NavPoly& p0 = g_nav.polys[chain[i - 1]];
        const NavPoly& p1 = g_nav.polys[chain[i]];
        const NavPoly& p2 = g_nav.polys[chain[i + 1]];
        const float ax = p1.cx - p0.cx, az = p1.cz - p0.cz;
        const float bx = p2.cx - p1.cx, bz = p2.cz - p1.cz;
        const float la = std::sqrt(ax*ax + az*az), lb = std::sqrt(bx*bx + bz*bz);
        if (la < 1e-6f || lb < 1e-6f) continue;
        const float dot = (ax*bx + az*bz) / (la*lb);
        // Keep a corner, and also keep the point before a layer change so a leg never spans two
        // surfaces. Without the second condition a simplified leg could start on the ground and
        // end on the deck, and the caller interpolating that straight line walked through the
        // hole between them.
        const bool layerAhead = (i + 1 < chain.size()) &&
                                (polyLayer[chain[i]] != polyLayer[chain[i + 1]]);
        if (dot < 0.9995f || layerAhead) pts.push_back(std::make_pair(p1.cx, p1.cz));
    }
    pts.push_back(std::make_pair(gx, gz));

    int n = 0;
    for (size_t i = 0; i < pts.size() && n / 2 < maxPts; ++i) {
        out_xy[n++] = pts[i].first;
        out_xy[n++] = pts[i].second;
    }
    *outCount = n / 2;
    return true;
}

int main(int argc, char** argv)
{
    std::setvbuf(stdout, 0, _IONBF, 0);

    const int kMaxPts = 1024;
    float pts[1024 * 2];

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
                for (int i = 0; i < n; ++i) std::printf("%.6f %.6f\n", pts[i*2], pts[i*2+1]);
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
            for (int i = 0; i < n; ++i) std::printf("%.6f %.6f\n", pts[i*2], pts[i*2+1]);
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
    for (int i = 0; i < n; ++i) std::printf("%.6f %.6f\n", pts[i*2], pts[i*2+1]);
    return 0;
}
