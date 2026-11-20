// Build a navmesh tile the way the game does: drive Recast, then hand the polygon
// mesh to Detour.
//
// Why this replaces the hand assembled dtNavMeshCreateParams
// ---------------------------------------------------------
// I had been filling dtNavMeshCreateParams directly, skipping Recast entirely. That
// produced polygon soup which Detour never expects from its own pipeline, and the
// symptoms were a null dtPoly inside dtQueryFilter::passFilter and faults whose
// trigger moved with grid size.
//
// Engine.dll contains Recast's literal assertion text, which settles what the game
// does:
//   rcBuildCompactHeightfield: Heightfield has too many layers %d (max: %d)
//   rcBuildCompactHeightfield: Out of memory 'chf.cells' (%d)
//   erodeWalkableArea: Out of memory 'dist' (%d).
//   rcBuildHeightfieldLayers: Out of memory 'srcReg' (%d).
// And the build function itself reports:
//   Error creating heightfield! / Error creating compact heightfield!
//   Error eroding walkable areas! / Error building heightfield layers!
//   Error building tile layer!
// So the shipped path is heightfield, compact heightfield, erode, layers, contours,
// polygon mesh, tile. This program reproduces that order.
//
// The pipeline:
//   rcCreateHeightfield
//   rcRasterizeTriangles      one quad per walkable cell, emitted as two triangles
//   rcMarkWalkableTriangles
//   rcBuildCompactHeightfield
//   rcErodeWalkableArea
//   rcBuildLayerRegions       monotone partitioning, adequate for a flat grid
//   rcBuildContours
//   rcBuildPolyMesh
//   dtCreateNavMeshData       polygon mesh to Detour tile
//
// Units are cells, so one unit is one cell. The game's cellSize and cellHeight are
// read from this+0x18 and this+0x1c and become cs and ch; here cs = ch = 1 in cell
// space. The erosion radius is given on the command line because the game's value is
// recovered in world units and has to be converted, and a wrong radius either closes
// one cell gaps or leaves the whole plate walkable.
//
// Usage: recast_cli <cellfile> <sx> <sz> <gx> <gz> [radius]
//   cellfile holds one "x z" integer pair per line, in cell units.

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <vector>

#include "Recast.h"
#include "RecastAlloc.h"
#include "DetourNavMesh.h"
#include "DetourNavMeshBuilder.h"
#include "DetourNavMeshQuery.h"

static const int kNvp = 4;
static const int kMaxPath = 1024;      // 0x400, the game's findPath capacity
static const int kMaxStraight = 2048;  // 0x800, the game's findStraightPath capacity

// One build, many queries.
//
// The single shot form rebuilds the whole navigation mesh for every query: heightfield,
// compact heightfield, distance field, regions, contours, poly mesh, then a fresh Detour mesh.
// At the 0.5 unit collision pitch that is 410857 cells and measured 10.08 seconds per call,
// which makes click to move unusable however fast the path itself is. Everything up to and
// including the query object is therefore built once and kept, and each request is just
// findNearestPoly/findPath/findStraightPath.

struct NavContext
{
    dtNavMesh*      mesh;
    dtNavMeshQuery* query;
    rcPolyMesh*     pmesh;
    rcContourSet*   cset;
    rcCompactHeightfield* chf;
};

static NavContext g_nav = { 0, 0, 0, 0, 0 };

// Builds the navigation mesh from a cell file. Returns true on success.
static bool build_nav(const char* cellFile, float radius)
{
    std::printf("[serve] building from %s\n", cellFile);
    // Pin Recast's allocator before anything allocates. Recast and Detour each keep
    // their own global function pointers for allocation, and left to themselves they
    // end up straddling two heaps under zig's C++ runtime. The symptom was stage
    // counts changing between runs on identical input: spanCount 89 on one build, 6 on
    // the next with only a flag loop added. Setting it explicitly removes the question.
    // Detour is deliberately not touched here: calling dtAllocSetCustom previously broke
    // Detour's queries outright.
    rcAllocSetCustom([](size_t n, rcAllocHint) -> void* { return std::malloc(n); },
                     [](void* p) { std::free(p); });

    std::vector<int> cells;
    {
        std::FILE* f = std::fopen(cellFile, "r");
        if (!f) { std::printf("fail open\n"); return 0; }
        int x = 0, z = 0;
        while (std::fscanf(f, "%d %d", &x, &z) == 2) {
            cells.push_back(x);
            cells.push_back(z);
        }
        std::fclose(f);
    }
    const int cellCount = (int)cells.size() / 2;
    if (cellCount <= 0) { std::printf("fail nocells\n"); return 0; }

    int cx0 = cells[0], cx1 = cells[0], cz0 = cells[1], cz1 = cells[1];
    for (int i = 0; i < cellCount; ++i) {
        if (cells[i * 2] < cx0) cx0 = cells[i * 2];
        if (cells[i * 2] > cx1) cx1 = cells[i * 2];
        if (cells[i * 2 + 1] < cz0) cz0 = cells[i * 2 + 1];
        if (cells[i * 2 + 1] > cz1) cz1 = cells[i * 2 + 1];
    }

    // The heightfield spans the grid plus one sample of slack on the far edge, so a
    // cell at (cx1, cz1) has room for its right and top corners.
    const float bmin[3] = {(float)cx0, 0.0f, (float)cz0};
    // Height range of 8 ch. With only two samples the walkableHeight test sat
    // exactly on the boundary and compaction kept 6 spans out of 106, which then
    // produced no contours at all.
    const float bmax[3] = {(float)(cx1 + 1), 8.0f, (float)(cz1 + 1)};
    const float cs = 0.5f;
    const float ch = 0.5f;

    rcContext ctx(false);

    const int width = (int)((bmax[0] - bmin[0]) / cs + 0.5f);
    const int height = (int)((bmax[2] - bmin[2]) / cs + 0.5f);
    if (width <= 0 || height <= 0 || width > 4096 || height > 4096) {
        std::printf("fail dims %d %d\n", width, height);
        return 0;
    }

    rcHeightfield* hf = rcAllocHeightfield();
    if (!hf) { std::printf("fail alloc hf\n"); return 0; }
    if (!rcCreateHeightfield(&ctx, *hf, width, height, bmin, bmax, cs, ch)) {
        // mirrors the game's "Error creating heightfield!"
        std::printf("fail create heightfield\n");
        return 0;
    }

    // One quad per walkable cell, two triangles each, in world coordinates.
    std::vector<float> triVerts;
    triVerts.reserve(cellCount * 12);
    for (int i = 0; i < cellCount; ++i) {
        const float x0 = (float)cells[i * 2];
        const float z0 = (float)cells[i * 2 + 1];
        const float x1 = x0 + 1.0f;
        const float z1 = z0 + 1.0f;
        const float y = 0.5f;
        const float quad[12] = {
            x0, y, z0,
            x0, y, z1,
            x1, y, z1,
            x1, y, z0,
        };
        triVerts.insert(triVerts.end(), quad, quad + 12);
    }
    const int triCount = cellCount * 2;

    // Explicit triangle indices plus a per triangle area id. The signatures here are
    // (context, verts, numVerts, tris, triAreaIDs, numTris, hf, threshold) and
    // (context, slope, verts, numVerts, tris, numTris, triAreaIDs), which is not the
    // argument order I first wrote.
    const int vertCount = cellCount * 4;
    std::vector<int> triIdx;
    triIdx.reserve(triCount * 3);
    for (int i = 0; i < cellCount; ++i) {
        const int b = i * 4;
        // quad corners 0..3 map to (x0,z0) (x0,z1) (x1,z1) (x1,z0)
        // Wound so the normal points up. rcMarkWalkableTriangles computes the face
        // normal from the winding, so the opposite order marks every triangle
        // unwalkable and the compact heightfield comes out empty.
        // Worked out by hand rather than guessed. Corners are 0=(x0,z0) 1=(x0,z1)
        // 2=(x1,z1) 3=(x1,z0). For (0,1,2): e1 = v1-v0 = (0,0,1), e2 = v2-v0 = (1,0,1),
        // and e1 cross e2 is (0*1-1*0, 1*1-0*1, 0*0-0*1) = (0,1,0), which points up.
        // The order I had, (0,2,1), gives (0,-1,0) instead, so every triangle failed
        // the slope test and rcMarkWalkableTriangles marked none of them.
        triIdx.push_back(b + 0); triIdx.push_back(b + 1); triIdx.push_back(b + 2);
        triIdx.push_back(b + 0); triIdx.push_back(b + 2); triIdx.push_back(b + 3);
    }
    // Must be zeroed. rcMarkWalkableTriangles only writes the entries whose normal
    // passes the slope test; everything else keeps whatever was in the buffer. With
    // uninitialised bytes a triangle's area was sometimes junk and sometimes zero, so
    // rcGetHeightFieldSpanCount counted 6 spans on some runs and 89 on others from
    // identical input. That was the source of the run to run instability, not any
    // Recast parameter.
    unsigned char* triFlags = new unsigned char[triCount];
    std::memset(triFlags, 0, triCount);
    // Slope angle must be greater than zero. rcMarkWalkableTriangles computes
    //   walkableThr = cos(walkableSlopeAngle / 180 * PI)
    // and marks a triangle walkable only when norm[1] > walkableThr. At an angle of
    // zero that threshold is exactly 1.0, and a unit normal's Y component can never
    // exceed 1.0, so every triangle, including a perfectly flat one, is rejected.
    // That is why spanCount came out 6 instead of 106: six spans slipped through on
    // floating point rounding. 45 degrees accepts flat ground and mild slopes.
    rcMarkWalkableTriangles(&ctx, 45.0f, triVerts.data(), vertCount,
                            triIdx.data(), triCount, triFlags);
    if (!rcRasterizeTriangles(&ctx, triVerts.data(), vertCount,
                              triIdx.data(), triFlags, triCount, *hf, 1)) {
        std::printf("fail rasterize\n");
        return 0;
    }
    delete[] triFlags;

    rcCompactHeightfield* chf = rcAllocCompactHeightfield();
    if (!chf) { std::printf("fail alloc chf\n"); return 0; }
    // count spans in the raw heightfield before compacting
    {
        int spanTotal = 0;
        for (int y = 0; y < hf->height; ++y) {
            for (int x = 0; x < hf->width; ++x) {
                for (rcSpan* s2 = hf->spans[x + y * hf->width]; s2; s2 = s2->next) ++spanTotal;
            }
        }
        std::printf("[rc] hf %dx%d spans=%d\n", hf->width, hf->height, spanTotal);
    }
    // walkableClimb 0 is a degenerate case for the neighbour test, and with it the
    // compaction kept 6 spans out of 106 in most runs and 89 in others: that is
    // uninitialised or edge case behaviour, not a parameter preference.
    if (!rcBuildCompactHeightfield(&ctx, 2, 1, *hf, *chf)) {
        std::printf("fail compact\n");
        return 0;
    }
    rcFreeHeightField(hf);
    hf = 0;

    // Diagnostic: report whether the carved cells really have no span. If a hole cell still has
    // a walkable span the obstacle never reached the heightfield, and no amount of contour
    // tuning would help.
    {
        int empty = 0, filled = 0;
        for (int y = 0; y < chf->height; ++y) {
            for (int x = 0; x < chf->width; ++x) {
                const rcCompactCell& cc = chf->cells[x + y * chf->width];
                if (cc.count == 0) ++empty; else ++filled;
            }
        }
        std::printf("[rc] compact empty=%d filled=%d\n", empty, filled);
        // Sample the centre row to show the hole directly.
        const int my = chf->height / 2;
        std::printf("[rc] row %d:", my);
        for (int x = 0; x < chf->width && x < 24; ++x) {
            const rcCompactCell& cc = chf->cells[x + my * chf->width];
            std::printf(" %d", cc.count);
        }
        std::printf("\n");
    }

    if (radius > 0.0f) {
        if (!rcErodeWalkableArea(&ctx, (int)std::ceil(radius / cs), *chf)) {
            // mirrors the game's "Error eroding walkable areas!"
            std::printf("fail erode\n");
            return 0;
        }
    }

    // monotone partitioning: adequate for a flat plate, and it avoids the watershed
    // distance field that rcBuildRegions needs
    // minRegionArea 0 keeps every region. A non zero value deletes any region
    // smaller than the threshold, and with a scattered plate that removed all of
    // them, which showed up as npolys 0 even though the polygon array had data.
    std::printf("[rc] chf %dx%d spanCount=%d maxRegions=%d\n",
                chf->width, chf->height, chf->spanCount, chf->maxRegions);
    // rcBuildRegions needs the distance field first.
    //
    // rcBuildLayerRegions allocates what it needs internally, rcBuildRegions does not: calling
    // it directly gave an access violation (0xC0000005) right after the compact heightfield was
    // built. The standard sequence is rcBuildDistanceField then rcBuildRegions.
    if (!rcBuildDistanceField(&ctx, *chf)) {
        std::printf("fail distance field\n");
        return 0;
    }

    // rcBuildRegions with watershed partitioning, not rcBuildLayerRegions.
    //
    // The layer variant produced identical output for a 3x1 hole and a 3x3 hole in a 10x10
    // test grid (12 polygons, 20 vertices in both cases) and only two contours, so an interior
    // hole never became an interior contour and Detour happily walked through it. Watershed
    // partitioning is what Recast uses for general geometry and it does produce interior
    // boundaries.
    if (!rcBuildRegions(&ctx, *chf, 0, 0, 0)) {
        std::printf("fail regions\n");
        return 0;
    }

    rcContourSet* cset = rcAllocContourSet();
    if (!cset) { std::printf("fail alloc cset\n"); return 0; }
    // Contour simplification has to be expressed in cells, and the cell size changed.
    //
    // These numbers were chosen when a cell was 8 world units: maxEdgeLen 12 allowed a 96 unit
    // edge. The collision grid is now 1 unit, so the same 12 would let the contour builder
    // bridge straight over a 3 unit obstacle and the hole would vanish. Measured with 12 and
    // maxError 1.3 over 103035 cells: 84 polygons, and paths walked through the rocks.
    // Measured on a 10 by 10 grid with one row of three cells removed: maxError 0.4 and
    // maxEdgeLen 4 produced 12 polygons and 20 vertices for both a 3x1 and a 3x3 hole, which is
    // the same answer twice and means the notch was simplified away. maxError 0.01 with
    // maxEdgeLen 1 produced 30 polygons and 48 vertices, so the notch survives.
    //
    // On the full 410857 cell grid the cost of that precision is steep: maxError 0.01 with
    // maxEdgeLen 1 takes 19.9 s to build and produces 3314 polygons, against 0.44 s and 358
    // polygons at 1.3 and 12. 0.1 and 2 sit in between at 2.5 s and 2045 polygons, which keeps
    // five times the detail of the coarse setting for a startup cost that is hidden by the one
    // time build.
    if (!rcBuildContours(&ctx, *chf, 0.1f, 2, *cset)) {
        std::printf("fail contours\n");
        return 0;
    }

    std::printf("[rc] contours nconts=%d\n", cset->nconts);

    rcPolyMesh* pmesh = rcAllocPolyMesh();
    if (!pmesh) { std::printf("fail alloc pmesh\n"); return 0; }
    if (!rcBuildPolyMesh(&ctx, *cset, kNvp, *pmesh)) {
        // mirrors the game's "Error building tile layer!"
        std::printf("fail polymesh\n");
        return 0;
    }

    // rcBuildPolyMesh leaves flags at zero and carries the contour area through,
    // neither of which Detour can use. dtQueryFilter::passFilter tests
    // (poly->flags & includeFlags), so a zero flag rejects every polygon and
    // findNearestPoly returns nothing. The game sets these through its own poly mesh
    // construction; here they are set explicitly.
    for (int i = 0; i < pmesh->npolys; ++i) {
        pmesh->flags[i] = 0x01;   // DT_POLYFLAGS_WALK
        if (pmesh->areas[i] == 0) pmesh->areas[i] = 1;
    }

    std::printf("[recast] cells=%d tris=%d verts=%d polys=%d nvp=%d\n",
                cellCount, triCount, pmesh->nverts, pmesh->npolys, pmesh->nvp);

    // hand the polygon mesh to Detour, the same handover the game performs in the
    // function that reports "Error building tile layer!"
    dtNavMeshCreateParams params;
    std::memset(&params, 0, sizeof(params));
    params.verts = pmesh->verts;
    params.vertCount = pmesh->nverts;
    params.polys = pmesh->polys;
    params.polyAreas = pmesh->areas;
    params.polyFlags = pmesh->flags;
    params.polyCount = pmesh->npolys;
    params.nvp = pmesh->nvp;
    params.walkableHeight = 1.0f;
    params.walkableRadius = radius;
    params.walkableClimb = 0.0f;
    rcVcopy(params.bmin, pmesh->bmin);
    rcVcopy(params.bmax, pmesh->bmax);
    params.cs = cs;
    params.ch = ch;
    params.buildBvTree = true;
    params.tileX = 0;
    params.tileY = 0;
    params.tileLayer = 0;

    std::printf("[dt] verts=%d polys=%d nvp=%d bmin=(%.2f,%.2f,%.2f) bmax=(%.2f,%.2f,%.2f)\n",
                params.vertCount, params.polyCount, params.nvp,
                params.bmin[0], params.bmin[1], params.bmin[2],
                params.bmax[0], params.bmax[1], params.bmax[2]);
    std::printf("[dt] pmesh nverts=%d npolys=%d maxpolys=%d cs=%.3f ch=%.3f\n",
                pmesh->nverts, pmesh->npolys, pmesh->maxpolys, pmesh->cs, pmesh->ch);
    std::printf("[dt] pmesh bmin=(%.2f,%.2f,%.2f) bmax=(%.2f,%.2f,%.2f)\n",
                pmesh->bmin[0], pmesh->bmin[1], pmesh->bmin[2],
                pmesh->bmax[0], pmesh->bmax[1], pmesh->bmax[2]);
    if (pmesh->npolys > 0) {
        std::printf("[dt] poly0 idx: %d %d %d %d area=%d flags=0x%x\n",
                    pmesh->polys[0], pmesh->polys[1], pmesh->polys[2], pmesh->polys[3],
                    pmesh->areas[0], pmesh->flags[0]);
        std::printf("[dt] vert0 raw u16: %d %d %d\n",
                    pmesh->verts[0], pmesh->verts[1], pmesh->verts[2]);
    }
    unsigned char* navData = 0;
    int navDataSize = 0;
    if (!dtCreateNavMeshData(&params, &navData, &navDataSize)) {
        std::printf("fail dtcreate\n");
        return 0;
    }

    dtNavMesh* mesh = dtAllocNavMesh();
    dtNavMeshParams mp;
    std::memset(&mp, 0, sizeof(mp));
    rcVcopy(mp.orig, pmesh->bmin);
    mp.tileWidth = pmesh->bmax[0] - pmesh->bmin[0];
    mp.tileHeight = pmesh->bmax[2] - pmesh->bmin[2];
    mp.maxTiles = 8;
    mp.maxPolys = pmesh->npolys + 64;
    if (dtStatusFailed(mesh->init(&mp))) {
        std::printf("fail initmesh\n");
        return 0;
    }

    dtTileRef tileRef = 0;
    if (dtStatusFailed(mesh->addTile(navData, navDataSize, DT_TILE_FREE_DATA, 0, &tileRef))) {
        std::printf("fail addtile\n");
        return 0;
    }

    dtNavMeshQuery* query = dtAllocNavMeshQuery();
    if (!query || dtStatusFailed(query->init(mesh, kMaxPath))) {
        std::printf("fail initquery\n");
        return 0;
    }

    dtQueryFilter filter;
    filter.setIncludeFlags(0xffff);
    filter.setExcludeFlags(0);

    g_nav.mesh = mesh;
    g_nav.query = query;
    g_nav.pmesh = pmesh;
    g_nav.cset = cset;
    g_nav.chf = chf;
    std::printf("[serve] ready\n");
    return true;
}

// Returns the number of waypoints written to out_xy, or -1 on failure.
static int query_path(float sx, float sz, float gx, float gz, float* out_xy, int maxPts)
{
    dtNavMeshQuery* query = g_nav.query;
    if (!query) return -1;
    const float half[3] = {2.0f, 2.0f, 2.0f};
    const float wantS[3] = {sx, 0.5f, sz};
    const float wantG[3] = {gx, 0.5f, gz};
    dtPolyRef sref = 0, gref = 0;
    float spt[3], gpt[3];
    dtQueryFilter filter;
    filter.setIncludeFlags(0xffff);
    filter.setExcludeFlags(0);
    if (dtStatusFailed(query->findNearestPoly(wantS, half, &filter, &sref, spt)) || !sref) return -1;
    if (dtStatusFailed(query->findNearestPoly(wantG, half, &filter, &gref, gpt)) || !gref) return -1;

    std::vector<dtPolyRef> path(kMaxPath);
    int pcnt = 0;
    if (dtStatusFailed(query->findPath(sref, gref, spt, gpt, &filter, path.data(), &pcnt, kMaxPath))) return -1;

    std::vector<float> straight(kMaxStraight * 3);
    std::vector<unsigned char> sf(kMaxStraight);
    std::vector<dtPolyRef> sr(kMaxStraight);
    int scnt = 0;
    if (dtStatusFailed(query->findStraightPath(spt, gpt, path.data(), pcnt, straight.data(),
                                               sf.data(), sr.data(), &scnt, kMaxStraight, 0))) return -1;
    if (scnt > maxPts) scnt = maxPts;
    for (int i = 0; i < scnt; ++i) {
        out_xy[i * 2] = straight[i * 3];
        out_xy[i * 2 + 1] = straight[i * 3 + 2];
    }
    return scnt;
}

int main(int argc, char** argv)
{
    std::setvbuf(stdout, 0, _IONBF, 0);
    std::setvbuf(stdout, 0, _IONBF, 0);
    rcAllocSetCustom([](size_t n, rcAllocHint) -> void* { return std::malloc(n); },
                     [](void* p) { std::free(p); });

    // --serve <cellFile> [radius]: build once, then read "sx sz gx gz" lines from stdin and
    //   answer each with "ok <count>" followed by "<x> <z>" lines, then a blank line.
    if (argc >= 3 && std::strcmp(argv[1], "--serve") == 0) {
        const char* cellFile = argv[2];
        const float radius = argc > 3 ? (float)std::atof(argv[3]) : 0.0f;
        if (!build_nav(cellFile, radius)) return 1;
        float pts[kMaxStraight * 2];
        char line[256];
        while (std::fgets(line, sizeof(line), stdin)) {
            float sx, sz, gx, gz;
            if (std::sscanf(line, "%f %f %f %f", &sx, &sz, &gx, &gz) != 4) continue;
            if (sx == 0.0f && sz == 0.0f && gx == 0.0f && gz == 0.0f) break;   // shutdown
            const int n = query_path(sx, sz, gx, gz, pts, kMaxStraight);
            if (n < 0) { std::printf("fail\n\n"); continue; }
            std::printf("ok %d\n", n);
            for (int i = 0; i < n; ++i) std::printf("%.6f %.6f\n", pts[i * 2], pts[i * 2 + 1]);
            std::printf("\n");
        }
        return 0;
    }

    // Single shot form, kept for scripts and for one off checks.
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

    float pts[kMaxStraight * 2];
    const int n = query_path(sx, sz, gx, gz, pts, kMaxStraight);
    if (n < 0) { std::printf("fail\n"); return 1; }
    std::printf("ok %d\n", n);
    for (int i = 0; i < n; ++i) std::printf("%.6f %.6f\n", pts[i * 2], pts[i * 2 + 1]);
    return 0;
}
