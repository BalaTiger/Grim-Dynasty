// Step two of the GPU renderer: draw the terrain with the shipped texture.
//
// This adds the parts step one deliberately left out, in the order that keeps failures
// distinguishable: vertex buffer, index buffer, constant buffer, HLSL compiled at
// run time, a texture loaded from the original game asset, and one draw call.
//
// Shader compilation uses D3DCompile resolved through LoadLibrary and GetProcAddress
// rather than linking an import library. MinGW has no d3dcompiler import library, and
// linking by hand against the DLL is more fragile than resolving one function at run
// time. The fallback path prints which step failed, so a black screen says why.
//
// The geometry is a flat grid of quads whose extent is the recovered 8.0 world units per
// cell. The texture is terrain-all/rock_slate_512.png, decoded from
// rock_slateMossy01A_dif.tex, the shipped terrain diffuse. The camera uses the recovered
// distance 15, pitch 40 degrees, vertical FOV pi/3, near 1.0, far 100.0.
//
// Build:
//   zig cc -O2 -Wl,/subsystem:windows -o d3d_terrain2.exe d3d_terrain.c -ld3d11 -ldxgi -luser32 -lgdi32 -lwinmm -ladvapi32

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <mmsystem.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <d3dcompiler.h>
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "native/driver_session.h"

// ---------------------------------------------------------------- matrix helpers
typedef struct { float m[16]; } mat4;

// ---------------------------------------------------------------- constants
//
// Each line below is marked RECOVERED or DEMO. RECOVERED means the value came out of the
// shipped binaries or data and the evidence is under docs/reverse-client. DEMO means it is a
// choice made here to make the demo work, and it is not what the original does. Keeping the
// two apart matters: a value that is merely plausible must not be mistaken for a finding.

// RECOVERED: GridSystem::defaultCellSpacing 0x41d1f0 is 8,8,8.
#define CELL_UNITS        8.0f

// RECOVERED: CameraPitchDefault in ingameui/hud.tpl is 40 degrees, with CameraPitchMin 30 and
// CameraPitchMax 50. Note that the camera also reads a live distance from g_camDistance below,
// which starts at CameraDistanceDefault 40; this pitch is the only fixed camera angle.
// RECOVERED: the shipped camera does not hold one pitch. GameCamera::SetZoom 0x1802bf3d0
// recomputes the pitch from the current distance, interpolating between four endpoints in two
// linear segments, then calls SetCameraPitch(pitch * 0.017453292), that is degrees to radians.
//
// The endpoints come from the constructor 0x1802bdc60 and ResetToDefaults 0x1802be240:
//   +0x570 distance min, +0x574 distance max, +0x568 and +0x57c the two pitch endpoints,
//   +0x10c and +0x110 the breakpoint and the near pitch written by later setup.
// ingameui/hud.tpl overrides the distances to 10, 40 and 50 and the pitches to 30, 40 and 50
// through the UI layer, so those are the values a player sees.
#define PITCH_NEAR_DEG    30.0f     // CameraPitchMin, ingameui/hud.tpl
#define PITCH_MID_DEG     40.0f     // CameraPitchDefault, ingameui/hud.tpl
#define PITCH_FAR_DEG     50.0f     // CameraPitchMax, ingameui/hud.tpl

// RECOVERED: Camera::Camera 0x448e0 writes the field of view at +0x34, and this is pi/3. The
// minimap camera's mmCameraFOV in gameproxies.tpl is also 60, which agrees.
#define CAMERA_FOVY       1.0471975803375244f

// DEMO: the main camera's near plane was not recovered. 1.0 is a conventional value.
#define CAMERA_NEAR       1.0f
// DEMO: the main camera's far plane was not recovered.
//
// 100.0 had been used here on the strength of gameproxies.tpl's mmCameraFarPlane, but that is
// the minimap camera, not the world camera, and at the shipped 40 unit distance it clipped the
// top tenth of the screen because the top row of the view reaches ground 152 units away. 400 is
// chosen so the ground fills the frame; it is not a shipped value.
#define CAMERA_FAR        400.0f


// ---------------------------------------------------------------- globals
static ID3D11Device*           g_device = NULL;
static ID3D11DeviceContext*    g_context = NULL;
static IDXGISwapChain1*        g_swapchain = NULL;
static ID3D11RenderTargetView* g_rtv = NULL;
static ID3D11DepthStencilView* g_dsv = NULL;
static ID3D11Texture2D*        g_depthTex = NULL;

static ID3D11VertexShader*     g_vs = NULL;
static ID3D11PixelShader*      g_ps = NULL;
static ID3D11InputLayout*      g_layout = NULL;
static ID3D11Buffer*           g_vb = NULL;
static ID3D11Buffer*           g_ib = NULL;
static ID3D11Buffer*           g_cb = NULL;
static ID3D11Texture2D*        g_tex = NULL;
// Level geometry: the two boxes carved out of the navigation grid, drawn so the player can see
// what the navigator treats as solid. A game cannot ask a player to route around an invisible
// wall, so this is level visibility rather than a debug aid.
static ID3D11ShaderResourceView* g_texView = NULL;
static ID3D11SamplerState*     g_sampler = NULL;
// Ground normal map, recovered from resources\Level Art.arc alongside the diffuse.
static ID3D11Texture2D*        g_bumpTex = NULL;
static ID3D11ShaderResourceView* g_bumpView = NULL;
// Character normal map, hero02_nml from the same archive as the diffuse.
static ID3D11Texture2D*         g_charBumpTex = NULL;
static ID3D11ShaderResourceView* g_charBumpView = NULL;
static ID3D11SamplerState*      g_charBumpSampler = NULL;
static ID3D11SamplerState*     g_bumpSampler = NULL;
static UINT                    g_indexCount = 0;

static int g_width = 1280, g_height = 720, g_running = 1;

// The frame's camera basis, published so a mouse position can be turned into a ground point
// without inverting the projection.
static int   g_dragging = 0;
static volatile int g_dumpRequest = 0;
static int   g_haveFrame = 0;
static float g_frameW = 0.0f, g_frameH = 0.0f, g_frameFocal = 1.0f;
#ifdef MING_WORLD
// Keep the ray origin precise for ground picking. The GPU receives the
// unrounded offset separately, before adding the world-space focus.
static double g_eyePos[3];
static float g_mingOrbit[3];
#else
static float g_eyePos[3] = { 0, 0, 0 };
#endif
static float g_eyeRight[3] = { 1, 0, 0 };
static float g_eyeUp[3] = { 0, 1, 0 };
static float g_eyeFwd[3] = { 0, 0, 1 };


// Camera distance, adjusted by the wheel.
//
// The shipped game has this: GameCamera::Zoom 0x1802befb0, SetZoom 0x1802bf3d0,
// ResetZoom 0x1802bf020, GetDistanceMin 0x1802bfa80 and GetDistanceMax 0x1802bfa90, plus
// WorldCamera::SetCameraDistance and GetCameraDistanceDefault. The bounds are per player
// fields named CameraDistanceMin and CameraDistanceMax. The exact numbers live in the player
// template data rather than in code, so the range below is a placeholder pending that value;
// it is deliberately narrow so it cannot be mistaken for the shipped limits.
// Zoom is a normalised 0..1 value mapped onto a distance range, exactly as the shipped
// GameCamera does it.
//
//   Zoom     0x1802befb0   norm += amount * 0.1, clamped to 0..1
//   SetZoom  0x1802bf3d0   norm = (distance - start) / (end - start)
//   target                  = (end - start) * norm + start
//
// The range and default are no longer placeholders. They were read out of the shipped
// template database, from ingameui/hud.tpl, as CameraDistanceMin 10.0, CameraDistanceDefault
// 40.0 and CameraDistanceMax 50.0, with CameraPitchMin 30, CameraPitchDefault 40 and
// CameraPitchMax 50. The 15.0 this file used before was 2.7 times too close, which is
// exactly the difference that made the demo look nearer than the game.
static const float CAM_DIST_MIN = 10.0f;     // CameraDistanceMin, ingameui/hud.tpl
static const float CAM_DIST_MAX = 50.0f;     // CameraDistanceMax, ingameui/hud.tpl
static float g_zoomNorm = 0.75f;             // (40 - 10) / (50 - 10), the shipped default
// Navigation mesh overlay. Off is the plain scene; T toggles it.
// ---- display settings
//
// Neither setting exists in the shipped product as a menu item.
//
// Vertical sync does exist as a settings-file key: options.txt carries syncToRefresh, and
// Direct3DDevice11::CreateSwapChain turns bit 1 of RenderDeviceSettings+0x14 into the sync
// interval handed to IDXGISwapChain::Present. It is defaulted on there, so it is defaulted on
// here, and the key name is reused.
//
// A frame rate cap does not exist at all. Nothing in options.txt or in any of the 59 binaries
// holds a maxFPS, frameLimit or fpsLimit value; every "Frame Rate" string in Grim Dawn.exe is
// either the stats overlay or an animation frame rate. The cap below is therefore an addition,
// not a reconstruction, and it is marked as such.
static int   g_vsyncOn      = 1;    // syncToRefresh
static int   g_fpsLimit     = 120;  // 30, 60, 120, or 0 for uncapped; an addition
static const int kFpsChoices[4] = { 30, 60, 120, 0 };


// Reads and writes the two display settings, reusing the shipped key names.
//
// syncToRefresh is the shipped key and is read from the game's own options.txt, so a value the
// user already set there is honoured rather than duplicated. fpsLimit is ours, and it goes into
// the demo's own file so it can never collide with a shipped key.
static const char* kVsyncOptionFile = "options_r1.txt";

static int readSettingInt(const char* path, const char* key, int* out)
{
    FILE* f = fopen(path, "r");
    if (!f) return 0;
    char line[512];
    int found = 0;
    while (fgets(line, sizeof(line), f)) {
        char k[256]; int v = 0;
        if (sscanf(line, " %255[^= ] = %d", k, &v) == 2 && strcmp(k, key) == 0) {
            *out = v; found = 1;
        }
    }
    fclose(f);
    return found;
}

static int readSettingBool(const char* path, const char* key, int* out)
{
    FILE* f = fopen(path, "r");
    if (!f) return 0;
    char line[512];
    int found = 0;
    while (fgets(line, sizeof(line), f)) {
        char k[256]; char v[32];
        if (sscanf(line, " %255[^= ] = %31s", k, v) == 2 && strcmp(k, key) == 0) {
            *out = (strcmp(v, "true") == 0 || strcmp(v, "1") == 0) ? 1 : 0;
            found = 1;
        }
    }
    fclose(f);
    return found;
}

static void writeSettingInt(const char* path, const char* key, int value)
{
    char lines[128][512];
    int n = 0, wrote = 0;
    FILE* f = fopen(path, "r");
    if (f) {
        while (n < 128 && fgets(lines[n], sizeof(lines[0]), f)) ++n;
        fclose(f);
    }
    f = fopen(path, "w");
    if (!f) return;
    for (int i = 0; i < n; ++i) {
        char k[256];
        if (sscanf(lines[i], " %255[^= ] =", k) == 1 && strcmp(k, key) == 0) {
            fprintf(f, "%s = %d\n", key, value);
            wrote = 1;
        } else {
            fputs(lines[i], f);
        }
    }
    if (!wrote) fprintf(f, "%s = %d\n", key, value);
    fclose(f);
}

static void loadDisplaySettings(void)
{
    // Shipped key first, from the game's own settings, so an existing value is respected.
    char shipped[512];
    shipped[0] = 0;
    const char* prof = getenv("USERPROFILE");
    if (prof) {
        snprintf(shipped, sizeof(shipped),
                 "%s\\Documents\\My Games\\Grim Dawn\\Settings\\options.txt", prof);
    }
    if (shipped[0]) readSettingBool(shipped, "syncToRefresh", &g_vsyncOn);

    // Ours, from the demo's file, which wins because it is the more specific one.
    readSettingBool(kVsyncOptionFile, "vsync", &g_vsyncOn);
    int limit = g_fpsLimit;
    if (readSettingInt(kVsyncOptionFile, "fpsLimit", &limit)) g_fpsLimit = limit;

    printf("[settings] vsync=%s fpsLimit=%d\n", g_vsyncOn ? "on" : "off", g_fpsLimit);
}

static int g_showNavMesh = 0;   // off by default: it costs frame rate, so T turns it on

// Camera yaw, the same quantity the shipped WorldCamera keeps at +0xc:
// SetCameraYaw 0x180082890 stores its argument there and GetCameraYaw 0x1800718d0 reads it
// back, so it is one bare float with no normalisation or clamping of its own.
//
// The bindings are mine. The engine string table carries no readable action names, so which
// keys the game binds to camera rotation could not be established here; Q and E were chosen
// because they are free in this client and are the usual convention for turning a camera.
static float g_camYaw = 3.14159265358979f;
#define CAM_YAW_STEP 0.10f

static float g_camDistance = 40.0f;          // CameraDistanceDefault
static float g_camDistanceTarget = 40.0f;    // this+0x5f0 in the shipped camera

// ---- character
#define CHAR_STRIDE 52
static ID3D11VertexShader*  g_charVS = NULL;
static ID3D11PixelShader*   g_charPS = NULL;
static ID3D11InputLayout*   g_charLayout = NULL;
static ID3D11Buffer*        g_charVB = NULL;
static ID3D11Buffer*        g_charIB = NULL;
static ID3D11Buffer*        g_charCB = NULL;
static ID3D11Buffer*        g_boneBuf = NULL;
static ID3D11ShaderResourceView* g_boneSRV = NULL;
static ID3D11Texture2D*     g_charTex = NULL;
static ID3D11ShaderResourceView* g_charTexView = NULL;
static ID3D11SamplerState*  g_charSampler = NULL;
static UINT                 g_charIndexCount = 0;
static UINT                 g_boneCount = 0;
static UINT                 g_animFrames[2] = { 0, 0 };   // 0 = run, 1 = idle

// Character state, written by the driver process and read each frame. A shared state file
// is a blunt instrument, but it keeps the navigation and animation logic in Python where
// it is verified, instead of duplicating it here. The file is tiny and rewritten in place.
typedef struct {
    float x, y, z;      // world position
    float heading;      // radians about Y
    int   clip;         // 0 = run, 1 = idle
    int   frame;        // frame within the clip, or -1 to advance internally
    int   moving;       // 1 while travelling
} CharState;

// ---- input channel
//
// The renderer owns the window, so it is the only place that can turn a mouse position into
// a world point, and it already has the view projection needed to do it. The result goes back
// through a second shared mapping that the driver polls. Directions:
//   renderer -> driver   click or drag goal, in world xz
// This keeps the split that has worked so far: the renderer renders, Python decides what a
// goal means.
#define INPUT_SHM_NAME "Local\\GrimDawnR1Input"
typedef struct {
    float wx, wz;      // world position of the most recent click or drag
    int   kind;        // 0 none, 1 click, 2 drag
    int   seq;         // incremented per event so repeats are distinguishable
} InputState;
static HANDLE      g_inHandle = NULL;
static InputState* g_inView = NULL;
static int         g_inSeq = 0;

static void writeInput(float wx, float wz, int kind)
{
    // Temp file then rename, so the driver never reads a half written record.
    g_inSeq += 1;
    FILE* f = _wfopen(driver.clickTmp, L"wb");
    if (!f) return;
    fwrite(&wx, 4, 1, f);
    fwrite(&wz, 4, 1, f);
    fwrite(&kind, 4, 1, f);
    fwrite(&g_inSeq, 4, 1, f);
    fclose(f);
    MoveFileExW(driver.clickTmp, driver.click, MOVEFILE_REPLACE_EXISTING);
}

static HANDLE g_shmHandle = NULL;
typedef struct {
    CharState state;
    float bones[56][16];
} CharSnapshot;
#ifdef MING_WORLD
typedef struct {
    unsigned fog,sky,sun;
    float wet,mist,rain;
    unsigned indoor;
} MingPalette;
_Static_assert(sizeof(MingPalette)==28,"ming.weather.PACKET");
static MingPalette g_sceneWeather;
#endif
typedef struct {
    CharSnapshot pose;
#ifdef MING_WORLD
    MingPalette weather;
#endif
} LiveFrame;
static const LiveFrame* g_shmView = NULL;

// One snapshot per frame.
//
// The state struct and the bone matrices live in the same mapping, but they used to be
// read at two different points in the frame: the camera read the position at the top, and
// the draw read the bones later. The driver rewrites the whole block between those two
// reads, so the camera and the figure could be a frame apart. At 9.54 units per second and
// a 17 ms gap that is 0.16 world units, which is about 13 pixels on screen: a visible
// jitter. Copying the block once makes the camera and the figure share one instant.
static CharSnapshot g_snapshot;
static int g_snapshotValid = 0;

static void readCharState(void)
{
    // Named shared memory rather than a file. A file cannot be handed over cleanly: the
    // writer truncates it on open, so a polling reader sees an empty file, and an atomic
    // replace fails with access denied while the reader holds it open. A file mapping has
    // neither problem and needs no per frame open or close.
    if (!g_shmView) {
        g_shmHandle = OpenFileMappingW(FILE_MAP_READ, FALSE, driver.mapping);
        if (!g_shmHandle) return;
        g_shmView = (const LiveFrame*)MapViewOfFile(g_shmHandle, FILE_MAP_READ, 0, 0, sizeof(LiveFrame));
        if (!g_shmView) { CloseHandle(g_shmHandle); g_shmHandle = NULL; return; }
        printf("shared memory attached\n");
    }
    LiveFrame next;
    memcpy(&next, g_shmView, sizeof(next));
    // A newly allocated mapping is all zeroes until the driver publishes its first skin.
    if (next.pose.bones[0][15] != 1.0f || next.pose.bones[55][15] != 1.0f) return;
#ifdef MING_WORLD
    if (!(next.weather.mist>0.f))return;
#endif
    // Keep the last complete pose if the writer is publishing during this copy.
    MemoryBarrier();
    if (memcmp(&next, g_shmView, sizeof(next)) != 0) return;
    g_snapshot = next.pose;
#ifdef MING_WORLD
    g_sceneWeather=next.weather;
#endif
    g_snapshotValid = 1;
}

typedef struct { float x, y, z; } RootPosition;

// The driver bakes its latest root into every bone. Advance the displayed root over one
// simulation tick between publications, sharing it with the camera and the skin shader.
static RootPosition presentationRoot(const CharState* sample, double now)
{
    static RootPosition start, target;
    static double segmentStart, lastFrame;
    static int initialized;
    const RootPosition next = {sample->x, sample->y, sample->z};
    const float dx = next.x - target.x, dy = next.y - target.y, dz = next.z - target.z;
    const double frameGap = now - lastFrame;
    lastFrame = now;
    if (!initialized || frameGap > 0.1 || dx*dx + dy*dy + dz*dz > 4.0f) {
        // Start directly at the spawn, or resume directly after a stall or teleport.
        initialized = 1;
        start = target = next;
        segmentStart = now;
        return next;
    }
    const double ticks = (now - segmentStart) * 60.0;
    RootPosition displayed = target;
    if (ticks < 1.0) {
        const float t = (float)ticks;
        displayed.x = start.x + (target.x - start.x) * t;
        displayed.y = start.y + (target.y - start.y) * t;
        displayed.z = start.z + (target.z - start.z) * t;
    }
    if (dx != 0.0f || dy != 0.0f || dz != 0.0f) {
        start = displayed;
        target = next;
        segmentStart = now;
    }
    return displayed;
}
static UINT                 g_animFrameCount = 0;

typedef struct {
    mat4 worldViewProjection;
    mat4 normalMatrix;
    float anchorDelta[4];
    float cameraOrigin[4];
    float lightPosition[4];
    float lightColor[4];
    float groundAmbientColor[4];
    float skyAmbientColor[4];
    float diffuseColor[4];
    float fogParams[4];
    float shadowParams[4];   // x = shadowIntensity, AmbianceManager::GetShadowIntensity
} CharacterConstants;

typedef HRESULT (WINAPI *PFN_D3DCompile)(const void*, SIZE_T, const char*, const D3D_SHADER_MACRO*,
                                         ID3DInclude*, const char*, const char*, UINT, UINT,
                                         ID3DBlob**, ID3DBlob**);

// ---------------------------------------------------------------- matrix helpers
static mat4 matIdentity(void)
{
    mat4 r = { { 1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1 } };
    return r;
}

static mat4 matMul(mat4 a, mat4 b)
{
    mat4 r;
    for (int i = 0; i < 4; ++i)
        for (int j = 0; j < 4; ++j) {
            float s = 0;
            for (int k = 0; k < 4; ++k) s += a.m[i * 4 + k] * b.m[k * 4 + j];
            r.m[i * 4 + j] = s;
        }
    return r;
}

// The camera is built from the same basis the already verified CPU renderer uses, and
// the 4x4 is derived from it rather than assembled from textbook view and projection
// matrices. Two earlier attempts at the textbook route failed because the row vector
// convention in HLSL mul(vector, matrix) needs the translation in the last column and
// the horizontal and vertical scales carry opposite signs once screen y growing downward
// is accounted for. Deriving the matrix from the verified per point projection removes
// that guesswork: the Python side checks it against the CPU renderer to under half a
// pixel before it is used here.
// Distance to pitch, following GameCamera::SetZoom 0x1802bf3d0.
//
// SetZoom computes two segments: below the breakpoint it interpolates from the near pitch to
// the mid pitch, above it from the mid pitch to the far pitch. The breakpoint here is the
// shipped default distance, 40, which is the middle of the 10 to 50 range.
static float pitchForDistance(float dist)
{
    const float dMin = 10.0f;   // CameraDistanceMin, ingameui/hud.tpl
    const float dMid = 40.0f;   // CameraDistanceDefault, ingameui/hud.tpl
    const float dMax = 50.0f;   // CameraDistanceMax, ingameui/hud.tpl
    if (dist <= dMid) {
        const float t = (dist - dMin) / (dMid - dMin);
        return PITCH_NEAR_DEG + t * (PITCH_MID_DEG - PITCH_NEAR_DEG);
    }
    const float t = (dist - dMid) / (dMax - dMid);
    return PITCH_MID_DEG + t * (PITCH_FAR_DEG - PITCH_MID_DEG);
}

static mat4 buildViewProjectionAt(float targetX, float targetZ, float planeY, float dist,
                                  float pitchDeg, float yawRad, float fovyRad,
                                  float zn, float zf, float width, float height)
{
    const float pitch = pitchDeg * 3.14159265358979f / 180.0f;
    const float horiz = dist * cosf(pitch);
    const float vert = dist * sinf(pitch);
    const float eyeX = targetX + horiz * sinf(yawRad);
    const float eyeY = planeY + vert;
    const float eyeZ = targetZ + horiz * cosf(yawRad);

    // basis, matching s1.basis: z is eye minus target, so forward is its negation
#ifdef MING_WORLD
    float zx = horiz*sinf(yawRad), zy = vert, zz = horiz*cosf(yawRad);
    g_mingOrbit[0]=zx; g_mingOrbit[1]=zy; g_mingOrbit[2]=zz;
    g_eyePos[0]=(double)targetX+zx;
    g_eyePos[1]=(double)planeY+zy;
    g_eyePos[2]=(double)targetZ+zz;
#else
    float zx = eyeX - targetX, zy = eyeY - planeY, zz = eyeZ - targetZ;
#endif
    const float zl = sqrtf(zx * zx + zy * zy + zz * zz);
    zx /= zl; zy /= zl; zz /= zl;
    float xx = 1.0f * zz - 0.0f * zy;
    float xy = 0.0f * zx - 0.0f * zz;
    float xz = 0.0f * zy - 1.0f * zx;
    const float xl = sqrtf(xx * xx + xy * xy + xz * xz);
    xx /= xl; xy /= xl; xz /= xl;
    const float yx = zy * xz - zz * xy;
    const float yy = zz * xx - zx * xz;
    const float yz = zx * xy - zy * xx;
    const float fx = -zx, fy = -zy, fz = -zz;   // forward

    const float focal = (height * 0.5f) / tanf(fovyRad * 0.5f);
    const float sY = focal / (height * 0.5f);
    const float sX = focal / (width * 0.5f);
    const float k = zf / (zf - zn);

    const float er = xx * eyeX + xy * eyeY + xz * eyeZ;
    const float eu = yx * eyeX + yy * eyeY + yz * eyeZ;
    const float ef = fx * eyeX + fy * eyeY + fz * eyeZ;

    // Publish the basis for the mouse unprojection. Both come from the same numbers that build
    // the matrix, so a click cannot disagree with what was drawn.
#ifndef MING_WORLD
    g_eyePos[0] = eyeX; g_eyePos[1] = eyeY; g_eyePos[2] = eyeZ;
#endif
    g_eyeRight[0] = xx; g_eyeRight[1] = xy; g_eyeRight[2] = xz;
    g_eyeUp[0] = yx; g_eyeUp[1] = yy; g_eyeUp[2] = yz;
    g_eyeFwd[0] = fx; g_eyeFwd[1] = fy; g_eyeFwd[2] = fz;
    g_frameW = width; g_frameH = height; g_frameFocal = focal;
    g_haveFrame = 1;

    mat4 m = { {
        sX * xx,  sX * xy,  sX * xz,  -sX * er,
        sY * yx,  sY * yy,  sY * yz,  -sY * eu,
        k * fx,   k * fy,   k * fz,   -k * ef - zn * zf / (zf - zn),
        fx,       fy,       fz,       -ef
    } };
    return m;
}

// ---------------------------------------------------------------- shader compile
#ifdef MING_WORLD
#include "ming/shader_cache.h"
#endif
static int compileShader(const char* path, const char* entry, const char* target,
                         ID3DBlob** out)
{
    PFN_D3DCompile compile = NULL;
    static HMODULE lib;
    if (!lib) lib = LoadLibraryA("d3dcompiler_47.dll");
    if (!lib) lib = LoadLibraryA("d3dcompiler_46.dll");
    if (!lib) lib = LoadLibraryA("d3dcompiler.dll");
    if (!lib) { printf("no d3dcompiler dll\n"); return 0; }
    compile = (PFN_D3DCompile)(void*)GetProcAddress(lib, "D3DCompile");
    if (!compile) { printf("no D3DCompile export\n"); return 0; }

    FILE* f = fopen(path, "rb");
    if (!f) { printf("cannot open %s\n", path); return 0; }
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    if (n<=0) { fclose(f); return 0; }
    fseek(f, 0, SEEK_SET);
    char* src = (char*)malloc(n + 1);
    if (!src || fread(src,1,n,f)!=(size_t)n) { free(src); fclose(f); return 0; }
    src[n] = 0;
    fclose(f);

#ifdef MING_WORLD
    char cacheFile[160]={0};
    ShaderRecord record={0};
    if (shaderLookup(lib,src,n,path,entry,target,cacheFile,&record,out)) {
        free(src);
        return 1;
    }
#endif
    ID3DBlob* err = NULL;
    HRESULT hr = compile(src, (SIZE_T)n, path, NULL, D3D_COMPILE_STANDARD_FILE_INCLUDE, entry, target, 0, 0, out, &err);
    free(src);
    if (FAILED(hr)) {
        printf("compile %s/%s failed 0x%08lx\n", path, entry, (unsigned long)hr);
        if (err) { printf("%s\n", (const char*)err->lpVtbl->GetBufferPointer(err)); err->lpVtbl->Release(err); }
        return 0;
    }
    if (err) err->lpVtbl->Release(err);
#ifdef MING_WORLD
    shaderStore(cacheFile,record,*out);
#endif
    return 1;
}

// ---------------------------------------------------------------- texture loading
// A minimal PNG reader is not worth writing, so the texture arrives as a raw RGBA dump
// produced once by the Python side into terrain_rgba.bin, with its size in the first two
// uint32s. That keeps this program free of image decoding while still using the real
// shipped asset.
// Loads a raw RGBA dump (u32 width, u32 height, then pixels) into a texture and view.
static int loadTextureInto(const char* path, ID3D11Texture2D** outTex,
                           ID3D11ShaderResourceView** outView,
                           ID3D11SamplerState** outSampler)
{
    FILE* f = fopen(path, "rb");
    if (!f) { printf("cannot open %s\n", path); return 0; }
    unsigned int w = 0, h = 0;
    if (fread(&w, 4, 1, f) != 1 || fread(&h, 4, 1, f) != 1) { fclose(f); return 0; }
    const size_t bytes = (size_t)w * h * 4;
    unsigned char* px = (unsigned char*)malloc(bytes);
    if (fread(px, 1, bytes, f) != bytes) { free(px); fclose(f); printf("short read %s\n", path); return 0; }
    fclose(f);

    D3D11_TEXTURE2D_DESC td;
    ZeroMemory(&td, sizeof(td));
    td.Width = w; td.Height = h; td.MipLevels = 1; td.ArraySize = 1;
    td.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    td.SampleDesc.Count = 1;
    td.Usage = D3D11_USAGE_IMMUTABLE;
    td.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    D3D11_SUBRESOURCE_DATA sd = { px, w * 4, 0 };
    HRESULT hr = g_device->lpVtbl->CreateTexture2D(g_device, &td, &sd, outTex);
    free(px);
    if (FAILED(hr)) { printf("CreateTexture2D %s 0x%08lx\n", path, (unsigned long)hr); return 0; }

    D3D11_SHADER_RESOURCE_VIEW_DESC sv;
    ZeroMemory(&sv, sizeof(sv));
    sv.Format = td.Format;
    sv.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D;
    sv.Texture2D.MipLevels = 1;
    hr = g_device->lpVtbl->CreateShaderResourceView(g_device, (ID3D11Resource*)*outTex, &sv, outView);
    if (FAILED(hr)) { printf("CreateSRV %s 0x%08lx\n", path, (unsigned long)hr); return 0; }

    D3D11_SAMPLER_DESC sm;
    ZeroMemory(&sm, sizeof(sm));
    sm.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR;
    sm.AddressU = sm.AddressV = sm.AddressW = D3D11_TEXTURE_ADDRESS_WRAP;
    sm.MaxLOD = D3D11_FLOAT32_MAX;
    hr = g_device->lpVtbl->CreateSamplerState(g_device, &sm, outSampler);
    if (FAILED(hr)) { printf("CreateSampler %s 0x%08lx\n", path, (unsigned long)hr); return 0; }
    printf("texture %s %ux%u\n", path, w, h);
    return 1;
}

static int loadTexture(const char* path)
{
    FILE* f = fopen(path, "rb");
    if (!f) { printf("cannot open %s\n", path); return 0; }
    unsigned int w = 0, h = 0;
    if (fread(&w, 4, 1, f) != 1 || fread(&h, 4, 1, f) != 1) { fclose(f); return 0; }
    const size_t bytes = (size_t)w * h * 4;
    unsigned char* px = (unsigned char*)malloc(bytes);
    if (fread(px, 1, bytes, f) != bytes) { free(px); fclose(f); printf("short read\n"); return 0; }
    fclose(f);

    D3D11_TEXTURE2D_DESC td;
    ZeroMemory(&td, sizeof(td));
    td.Width = w; td.Height = h; td.MipLevels = 1; td.ArraySize = 1;
    td.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    td.SampleDesc.Count = 1;
    td.Usage = D3D11_USAGE_IMMUTABLE;
    td.BindFlags = D3D11_BIND_SHADER_RESOURCE;

    D3D11_SUBRESOURCE_DATA sd;
    sd.pSysMem = px;
    sd.SysMemPitch = w * 4;
    sd.SysMemSlicePitch = 0;

    HRESULT hr = g_device->lpVtbl->CreateTexture2D(g_device, &td, &sd, &g_tex);
    free(px);
    if (FAILED(hr)) { printf("CreateTexture2D 0x%08lx\n", (unsigned long)hr); return 0; }

    D3D11_SHADER_RESOURCE_VIEW_DESC sv;
    ZeroMemory(&sv, sizeof(sv));
    sv.Format = td.Format;
    sv.ViewDimension = D3D11_SRV_DIMENSION_TEXTURE2D;
    sv.Texture2D.MipLevels = 1;
    hr = g_device->lpVtbl->CreateShaderResourceView(g_device, (ID3D11Resource*)g_tex, &sv, &g_texView);
    if (FAILED(hr)) { printf("CreateShaderResourceView 0x%08lx\n", (unsigned long)hr); return 0; }

    D3D11_SAMPLER_DESC sm;
    ZeroMemory(&sm, sizeof(sm));
    sm.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR;
    sm.AddressU = D3D11_TEXTURE_ADDRESS_WRAP;
    sm.AddressV = D3D11_TEXTURE_ADDRESS_WRAP;
    sm.AddressW = D3D11_TEXTURE_ADDRESS_WRAP;
    sm.MaxLOD = D3D11_FLOAT32_MAX;
    hr = g_device->lpVtbl->CreateSamplerState(g_device, &sm, &g_sampler);
    if (FAILED(hr)) { printf("CreateSamplerState 0x%08lx\n", (unsigned long)hr); return 0; }

    printf("texture %ux%u loaded\n", w, h);
    return 1;
}

// ---------------------------------------------------------------- geometry
typedef struct { float x, y, z; float nx, ny, nz; float u, v; } Vertex;

// Terrain from the level height field, not from a flat plate.
//
// The height field is written by the level generator: width, height, cell size, then one float
// per sample, with -999 marking a sample that has no ground (the two slits, outside the strips
// that fill them). Triangles are emitted only where all four corners have ground, so the slits
// are genuine gaps and the ground follows the same surface the navigation mesh was built from.
static int buildTerrain(int halfCells, float tile)
{
    const char* path = "assets/derived/terrain_heightfield.bin";
    FILE* f = fopen(path, "rb");
    if (!f) { printf("heightfield missing\n"); return 0; }

    unsigned int nx = 0, nz = 0;
    float step = 0.0f, z0min = 0.0f;
    if (fread(&nx, 4, 1, f) != 1 || fread(&nz, 4, 1, f) != 1 ||
        fread(&step, 4, 1, f) != 1 || fread(&z0min, 4, 1, f) != 1) {
        fclose(f); printf("heightfield header bad\n"); return 0;
    }
    const size_t n = (size_t)nx * nz;
    float* hf = (float*)malloc(sizeof(float) * n);
    if (!hf) { fclose(f); return 0; }
    if (fread(hf, sizeof(float), n, f) != n) {
        free(hf); fclose(f); printf("heightfield short\n"); return 0;
    }
    fclose(f);

    const float x0min = -((float)nx * step) * 0.5f;
    #define HF(gx, gz) hf[(size_t)(gz) * nx + (gx)]
    #define HF_OK(gx, gz) ((gx) >= 0 && (gz) >= 0 && (gx) < (int)nx && (gz) < (int)nz && HF(gx, gz) > -900.0f)

    // Count the quads that have ground on all four corners.
    int quads = 0;
    for (int j = 0; j + 1 < (int)nz; ++j)
        for (int i = 0; i + 1 < (int)nx; ++i)
            if (HF_OK(i,j) && HF_OK(i+1,j) && HF_OK(i,j+1) && HF_OK(i+1,j+1)) ++quads;
    if (quads == 0) { free(hf); printf("heightfield has no quads\n"); return 0; }

    const int vertCount = quads * 4;
    Vertex* v = (Vertex*)malloc(sizeof(Vertex) * vertCount);
    unsigned int* idx = (unsigned int*)malloc(sizeof(unsigned int) * quads * 6);
    if (!v || !idx) { free(hf); free(v); free(idx); return 0; }

    int vi = 0, ii = 0;
    for (int j = 0; j + 1 < (int)nz; ++j) {
        for (int i = 0; i + 1 < (int)nx; ++i) {
            if (!(HF_OK(i,j) && HF_OK(i+1,j) && HF_OK(i,j+1) && HF_OK(i+1,j+1))) continue;
            const float xs[2] = { x0min + i * step, x0min + (i + 1) * step };
            const float zs[2] = { z0min + j * step, z0min + (j + 1) * step };
            const float ys[2][2] = {
                { HF(i,   j),   HF(i+1, j)   },
                { HF(i,   j+1), HF(i+1, j+1) },
            };
            // Per corner normal from the height differences, so the surface shades as a slope.
            const float dxh = (HF(i+1,j) + HF(i+1,j+1)) * 0.5f - (HF(i,j) + HF(i,j+1)) * 0.5f;
            const float dzh = (HF(i,j+1) + HF(i+1,j+1)) * 0.5f - (HF(i,j) + HF(i+1,j)) * 0.5f;
            float nX = -dxh / step, nY = 1.0f, nZ = -dzh / step;
            {
                const float len = sqrtf(nX*nX + nY*nY + nZ*nZ);
                if (len > 1e-6f) { nX /= len; nY /= len; nZ /= len; }
            }
            const int base = vi;
            const float cxs[4] = { xs[0], xs[1], xs[1], xs[0] };
            const float czs[4] = { zs[0], zs[0], zs[1], zs[1] };
            const float cys[4] = { ys[0][0], ys[0][1], ys[1][1], ys[1][0] };
            for (int k = 0; k < 4; ++k) {
                v[vi].x = cxs[k];
                v[vi].y = cys[k];
                v[vi].z = czs[k];
                v[vi].nx = nX; v[vi].ny = nY; v[vi].nz = nZ;
                v[vi].u = cxs[k] / tile;
                v[vi].v = czs[k] / tile;
                ++vi;
            }
            // counter clockwise seen from above
            idx[ii++] = base + 0; idx[ii++] = base + 1; idx[ii++] = base + 2;
            idx[ii++] = base + 0; idx[ii++] = base + 2; idx[ii++] = base + 3;
        }
    }
    #undef HF
    #undef HF_OK
    free(hf);

    D3D11_BUFFER_DESC bd;
    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_IMMUTABLE;
    bd.ByteWidth = sizeof(Vertex) * vertCount;
    bd.BindFlags = D3D11_BIND_VERTEX_BUFFER;
    D3D11_SUBRESOURCE_DATA sd = { v, 0, 0 };
    HRESULT hr = g_device->lpVtbl->CreateBuffer(g_device, &bd, &sd, &g_vb);
    free(v);
    if (FAILED(hr)) { printf("vb 0x%08lx\n", (unsigned long)hr); free(idx); return 0; }

    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_IMMUTABLE;
    bd.ByteWidth = sizeof(unsigned int) * quads * 6;
    bd.BindFlags = D3D11_BIND_INDEX_BUFFER;
    D3D11_SUBRESOURCE_DATA si = { idx, 0, 0 };
    hr = g_device->lpVtbl->CreateBuffer(g_device, &bd, &si, &g_ib);
    g_indexCount = quads * 6;
    free(idx);
    if (FAILED(hr)) { printf("ib 0x%08lx\n", (unsigned long)hr); return 0; }

    printf("terrain from heightfield %ux%u: %d quads, %d verts, %u indices\n",
           nx, nz, quads, vertCount, g_indexCount);
    return 1;
}

// constant buffer layout must match terrain.hlsl exactly
typedef struct {
    mat4 world;
    mat4 worldViewProjection;
    mat4 normalMatrix;
    float cameraOrigin[4];
    float lightPosition[4];
    float lightColor[4];
    float groundAmbientColor[4];
    float skyAmbientColor[4];
    float diffuseColor[4];
    float fogParams[4];
    float shadowParams[4];   // x = shadowIntensity, AmbianceManager::GetShadowIntensity
} TerrainConstants;

// ---------------------------------------------------------------- level solids
//
// The solids use the shipped rock mesh, rock02.msh, the way the game does: a real piece of
// level art drawn at an entity's transform. What makes it a wall is the carve box, not the
// mesh, which is the split the engine itself keeps: NavMeshBuilder only ever accumulates
// oriented boxes and flat quads (AddBox 0x1801063b0, AddQuadXZ 0x180105df0) and never reads
// triangle data from a model.
//
// The mesh is exported normalised: centred on the origin, longest side 2.0 units. Scaling it
// onto a carve box and translating it are baked into the vertex buffer here, so the draw uses
// the plain camera matrix exactly like the terrain. Composing a placement matrix with the
// camera instead produced products whose fourth row or column carried the translation, which
// makes w depend on the vertex and folds geometry toward the screen centre.
#define LEVEL_SOLID_COUNT 2

typedef struct { float x, y, z; float nx, ny, nz; float u, v; } SolidVertex;

typedef struct {
    ID3D11Buffer* vb;
    ID3D11Buffer* ib;
    UINT          indexCount;
} LevelSolid;

// Navigation mesh overlay geometry. Read from navmesh_render.bin, which recast_cli writes
// alongside its polygon dump. Drawn as a translucent slab a little above each polygon so the
// topology is visible over the terrain.
static float*        g_navVerts = NULL;
static unsigned int  g_navVertCount = 0;
static ID3D11Buffer* g_navVB = NULL;
static ID3D11Buffer* g_navIB = NULL;
static UINT          g_navIndexCount = 0;

static int loadNavMeshOverlay(void)
{
    FILE* f = _wfopen(driver.navMesh, L"rb");
    if (!f) { printf("navmesh_render.bin missing\n"); return 0; }
    unsigned int magic = 0, vc = 0, tc = 0;
    if (fread(&magic, 4, 1, f) != 1 || magic != 0x4756414Eu ||
        fread(&vc, 4, 1, f) != 1 || fread(&tc, 4, 1, f) != 1) {
        fclose(f); printf("navmesh_render.bin header bad\n"); return 0;
    }
    if (vc == 0 || tc == 0 || vc > 4000000u || tc > 4000000u) { fclose(f); return 0; }

    // tc counts indices, not triangles.
    //
    // It used to be the triangle count, so the loader read 3 * tc indices from a payload that
    // held tc of them; the short read made this function return 0 and the overlay never loaded.
    // The writer was changed to emit an index count and this side has to agree.
    float* pos = (float*)malloc(sizeof(float) * 3 * vc);
    unsigned int* tri = (unsigned int*)malloc(sizeof(unsigned int) * tc);
    if (!pos || !tri || fread(pos, 4, 3 * vc, f) != (size_t)3 * vc ||
        fread(tri, 4, tc, f) != (size_t)tc) {
        free(pos); free(tri); fclose(f); printf("navmesh_render.bin short\n"); fflush(stdout); return 0;
    }
    fclose(f);

    // Lift the overlay clear of the surface.
    //
    // At 0.06 units the overlay sat inside the terrain's own depth range almost everywhere, so
    // the two fought for the same pixels across the whole plate. With the tiled level that is
    // 73200 overlay vertices over ground that z-fights all of them, and the frame rate collapsed
    // to 0.3 fps. 0.25 clears the terrain without visibly floating.
    const float LIFT = 0.25f;
    const int vertCount = (int)tc;
    Vertex* v = (Vertex*)malloc(sizeof(Vertex) * vertCount);
    unsigned int* idx = (unsigned int*)malloc(sizeof(unsigned int) * vertCount);
    if (!v || !idx) { free(pos); free(tri); free(v); free(idx); return 0; }
    for (int i = 0; i < vertCount; ++i) {
        const unsigned int src = tri[i];
        if (src >= vc) { v[i].x = v[i].y = v[i].z = 0.0f; }
        else {
            v[i].x = pos[src * 3 + 0];
            v[i].y = pos[src * 3 + 1] + LIFT;
            v[i].z = pos[src * 3 + 2];
        }
        v[i].nx = 0.0f; v[i].ny = 1.0f; v[i].nz = 0.0f;
        v[i].u = v[i].x / 8.0f;
        v[i].v = v[i].z / 8.0f;
        idx[i] = (unsigned int)i;
    }
    free(pos);
    free(tri);

    // Keep a copy of the vertex positions for picking.
    //
    // The overlay is the only place that holds a deck cell at deck height, so screenToGround needs
    // it to answer "what is under the cursor" without mistaking the bridge for the ground below.
    if (g_navVerts) { free(g_navVerts); g_navVerts = NULL; }
    g_navVertCount = (unsigned int)vertCount;
    g_navVerts = (float*)malloc(sizeof(float) * 3 * (size_t)vertCount);
    if (g_navVerts) {
        for (int i = 0; i < vertCount; ++i) {
            g_navVerts[i * 3 + 0] = v[i].x;
            g_navVerts[i * 3 + 1] = v[i].y;
            g_navVerts[i * 3 + 2] = v[i].z;
        }
    }

    D3D11_BUFFER_DESC bd;
    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_IMMUTABLE;
    bd.ByteWidth = sizeof(Vertex) * vertCount;
    bd.BindFlags = D3D11_BIND_VERTEX_BUFFER;
    D3D11_SUBRESOURCE_DATA sd = { v, 0, 0 };
    HRESULT hr = g_device->lpVtbl->CreateBuffer(g_device, &bd, &sd, &g_navVB);
    free(v);
    if (FAILED(hr)) { free(idx); printf("navmesh vb failed\n"); return 0; }

    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_IMMUTABLE;
    bd.ByteWidth = sizeof(unsigned int) * vertCount;
    bd.BindFlags = D3D11_BIND_INDEX_BUFFER;
    D3D11_SUBRESOURCE_DATA si = { idx, 0, 0 };
    hr = g_device->lpVtbl->CreateBuffer(g_device, &bd, &si, &g_navIB);
    g_navIndexCount = (UINT)vertCount;
    free(idx);
    if (FAILED(hr)) { printf("navmesh ib failed\n"); return 0; }

    printf("navmesh overlay: %u verts, %u indices (%u tris)\n", vc, tc, tc / 3);
    fflush(stdout);
    return 1;
}

static LevelSolid g_solids[LEVEL_SOLID_COUNT];
static int        g_solidCount = 0;

// Overpass test pieces. These are drawn to be looked at, not to be walked on yet: the
// navigation still has one level, so they hang in the air above the ground plane.
#define BRIDGE_COUNT 2
static LevelSolid g_bridges[BRIDGE_COUNT];
static int        g_bridgeCount = 0;
static ID3D11Texture2D*         g_bridgeTex = NULL;
static ID3D11ShaderResourceView* g_bridgeView = NULL;
static ID3D11SamplerState*      g_bridgeSampler = NULL;

// Loads a mesh file written as [u32 nv][u32 ntri], nv records of 8 floats, ntri of 3 u16.
static int loadMeshFile(const char* path, LevelSolid* out, const float* offset,
                        float scale, float liftY)
{
    FILE* f = fopen(path, "rb");
    if (!f) { printf("mesh missing %s\n", path); return 0; }
    unsigned int nv = 0, ntri = 0;
    if (fread(&nv, 4, 1, f) != 1 || fread(&ntri, 4, 1, f) != 1) { fclose(f); return 0; }
    if (nv == 0 || nv > 65535 || ntri == 0) { fclose(f); return 0; }

    SolidVertex* v = (SolidVertex*)malloc(sizeof(SolidVertex) * nv);
    unsigned short* idx = (unsigned short*)malloc(sizeof(unsigned short) * ntri * 3);
    if (!v || !idx) { free(v); free(idx); fclose(f); return 0; }
    if (fread(v, sizeof(SolidVertex), nv, f) != nv ||
        fread(idx, sizeof(unsigned short), ntri * 3, f) != ntri * 3) {
        free(v); free(idx); fclose(f); printf("mesh truncated %s\n", path); return 0;
    }
    fclose(f);

    for (unsigned int i = 0; i < nv; ++i) {
        v[i].x = v[i].x * scale + offset[0];
        v[i].y = v[i].y * scale + offset[1] + liftY;
        v[i].z = v[i].z * scale + offset[2];
    }

    D3D11_BUFFER_DESC bd;
    D3D11_SUBRESOURCE_DATA sd;
    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_IMMUTABLE;
    bd.BindFlags = D3D11_BIND_VERTEX_BUFFER;
    bd.ByteWidth = sizeof(SolidVertex) * nv;
    ZeroMemory(&sd, sizeof(sd));
    sd.pSysMem = v;
    HRESULT hr = g_device->lpVtbl->CreateBuffer(g_device, &bd, &sd, &out->vb);
    free(v);
    if (FAILED(hr)) { free(idx); return 0; }

    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_IMMUTABLE;
    bd.BindFlags = D3D11_BIND_INDEX_BUFFER;
    bd.ByteWidth = sizeof(unsigned short) * ntri * 3;
    ZeroMemory(&sd, sizeof(sd));
    sd.pSysMem = idx;
    hr = g_device->lpVtbl->CreateBuffer(g_device, &bd, &sd, &out->ib);
    free(idx);
    if (FAILED(hr)) return 0;

    out->indexCount = ntri * 3;
    return 1;
}

// Two bridges for inspection, placed across the figure's path and held above the floor so the
// gap underneath is obvious.
static int buildBridges(void)
{
    // The bridge is the shipped cliffbridgecenter01 mesh with its placement already baked into
    // the vertices: the level generator maps the mesh's long axis to world z and its width to
    // world x, then lifts it so its mean top surface sits at the deck height the navigation
    // mesh was built against. Baking keeps the draw free of a second transform convention.
    const float zero[3] = { 0.0f, 0.0f, 0.0f };
    if (0 && loadMeshFile("assets/derived/bridge_placed.bin", &g_bridges[0], zero, 1.0f, 0.0f)) ++g_bridgeCount;
    if (!loadTextureInto("assets/derived/terrain_bump_rgba.bin", &g_bridgeTex,
                         &g_bridgeView, &g_bridgeSampler)) {
        printf("bridge texture missing\n");
    }
    printf("bridges loaded: %d\n", g_bridgeCount);
    return g_bridgeCount > 0;
}

static int buildLevelSolids(void)
{
    // Must stay in step with the carve boxes in drive-d3d.py, which are the source of truth for
    // what blocks. A mismatch here would show the player a solid that does not block, or block
    // where nothing is drawn.
    static const float centre[LEVEL_SOLID_COUNT][2] = { { -2.0f, -1.0f }, { 2.0f, 1.5f } };
    static const float half[LEVEL_SOLID_COUNT][3]   = { { 1.1f, 0.9f, 1.1f }, { 1.1f, 0.9f, 0.9f } };

    FILE* f = fopen("assets/derived/obstacle_mesh.bin", "rb");
    if (!f) { printf("obstacle mesh missing\n"); return 0; }
    unsigned int nv = 0, ntri = 0;
    if (fread(&nv, 4, 1, f) != 1 || fread(&ntri, 4, 1, f) != 1) { fclose(f); return 0; }
    if (nv == 0 || nv > 65535 || ntri == 0) { fclose(f); printf("obstacle mesh header bad\n"); return 0; }

    SolidVertex* src = (SolidVertex*)malloc(sizeof(SolidVertex) * nv);
    unsigned short* idx = (unsigned short*)malloc(sizeof(unsigned short) * ntri * 3);
    if (!src || !idx) { free(src); free(idx); fclose(f); return 0; }
    if (fread(src, sizeof(SolidVertex), nv, f) != nv ||
        fread(idx, sizeof(unsigned short), ntri * 3, f) != ntri * 3) {
        free(src); free(idx); fclose(f); printf("obstacle mesh truncated\n"); return 0;
    }
    fclose(f);

    for (int k = 0; k < LEVEL_SOLID_COUNT; ++k) {
        const float cx = centre[k][0], cz = centre[k][1];
        const float hx = half[k][0], hy = half[k][1], hz = half[k][2];

        // The exported mesh is centred on the origin with its longest side at 2.0, so a half
        // extent of h maps a unit half extent to h. The mesh is then lifted so its lowest point
        // sits on the ground.
        float lo = src[0].y;
        for (unsigned int i = 1; i < nv; ++i) if (src[i].y < lo) lo = src[i].y;

        SolidVertex* dst = (SolidVertex*)malloc(sizeof(SolidVertex) * nv);
        if (!dst) { free(src); free(idx); return 0; }
        for (unsigned int i = 0; i < nv; ++i) {
            dst[i] = src[i];
            dst[i].x = src[i].x * hx + cx;
            dst[i].y = (src[i].y - lo) * hy + hy;   // stand it on the ground, centre at hy
            dst[i].z = src[i].z * hz + cz;
        }

        D3D11_BUFFER_DESC bd;
        D3D11_SUBRESOURCE_DATA sd;
        ZeroMemory(&bd, sizeof(bd));
        bd.Usage = D3D11_USAGE_IMMUTABLE;
        bd.BindFlags = D3D11_BIND_VERTEX_BUFFER;
        bd.ByteWidth = sizeof(SolidVertex) * nv;
        ZeroMemory(&sd, sizeof(sd));
        sd.pSysMem = dst;
        if (FAILED(g_device->lpVtbl->CreateBuffer(g_device, &bd, &sd, &g_solids[k].vb))) {
            free(dst); free(src); free(idx); return 0;
        }

        ZeroMemory(&bd, sizeof(bd));
        bd.Usage = D3D11_USAGE_IMMUTABLE;
        bd.BindFlags = D3D11_BIND_INDEX_BUFFER;
        bd.ByteWidth = sizeof(unsigned short) * ntri * 3;
        ZeroMemory(&sd, sizeof(sd));
        sd.pSysMem = idx;
        if (FAILED(g_device->lpVtbl->CreateBuffer(g_device, &bd, &sd, &g_solids[k].ib))) {
            free(dst); free(src); free(idx); return 0;
        }

        g_solids[k].indexCount = ntri * 3;
        free(dst);
    }
    free(src);
    free(idx);
    g_solidCount = LEVEL_SOLID_COUNT;
    printf("level solids from rock02.msh: %u verts, %u tris, %d instances\n", nv, ntri, g_solidCount);
    return 1;
}

// ---------------------------------------------------------------- character
typedef struct { float x,y,z; float nx,ny,nz; float u,v; unsigned char bi[4]; float bw[4]; } CharVertex;
// sizeof(CharVertex) must be 52: 3+3+2 floats then 4 bytes then 4 floats, no padding
typedef char CharVertexSizeCheck[(sizeof(CharVertex) == 52) ? 1 : -1];

#ifdef MING_WORLD
static int localSkin;
#include "ming/armor.h"
#endif

static int loadCharacter(void)
{
#ifdef MING_WORLD
    FILE *f;
    UINT count,icount;
    D3D11_BUFFER_DESC bd;
    if (!loadArmor(&count,&icount)) return 0;
#else
    // vertices
    FILE* f = fopen("assets/derived/char_verts.bin", "rb");
    if (!f) { printf("missing char_verts.bin\n"); return 0; }
    unsigned int count = 0, stride = 0;
    if (fread(&count, 4, 1, f) != 1 || fread(&stride, 4, 1, f) != 1) { fclose(f); return 0; }
    if (stride != CHAR_STRIDE) { printf("stride mismatch %u\n", stride); fclose(f); return 0; }
    CharVertex* verts = (CharVertex*)malloc(sizeof(CharVertex) * count);
    for (unsigned int i = 0; i < count; ++i) {
        CharVertex cv;
        fread(&cv.x, 4, 1, f); fread(&cv.y, 4, 1, f); fread(&cv.z, 4, 1, f);
        fread(&cv.nx, 4, 1, f); fread(&cv.ny, 4, 1, f); fread(&cv.nz, 4, 1, f);
        fread(&cv.u, 4, 1, f); fread(&cv.v, 4, 1, f);
        fread(cv.bi, 1, 4, f);
        for (int k = 0; k < 4; ++k) fread(&cv.bw[k], 4, 1, f);
        verts[i] = cv;
    }
    fclose(f);

    D3D11_BUFFER_DESC bd;
    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_IMMUTABLE;
    bd.ByteWidth = sizeof(CharVertex) * count;
    bd.BindFlags = D3D11_BIND_VERTEX_BUFFER;
    D3D11_SUBRESOURCE_DATA sd = { verts, 0, 0 };
    HRESULT hr = g_device->lpVtbl->CreateBuffer(g_device, &bd, &sd, &g_charVB);
    free(verts);
    if (FAILED(hr)) { printf("char vb 0x%08lx\n", (unsigned long)hr); return 0; }

    // indices
    f = fopen("assets/derived/char_idx.bin", "rb");
    if (!f) { printf("missing char_idx.bin\n"); return 0; }
    unsigned int icount = 0;
    fread(&icount, 4, 1, f);
    unsigned short* idx = (unsigned short*)malloc(icount * 2);
    fread(idx, 2, icount, f);
    fclose(f);
    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_IMMUTABLE;
    bd.ByteWidth = icount * 2;
    bd.BindFlags = D3D11_BIND_INDEX_BUFFER;
    D3D11_SUBRESOURCE_DATA si = { idx, 0, 0 };
    hr = g_device->lpVtbl->CreateBuffer(g_device, &bd, &si, &g_charIB);
    free(idx);
    if (FAILED(hr)) { printf("char ib 0x%08lx\n", (unsigned long)hr); return 0; }
    g_charIndexCount = icount;
#endif

    // animation: bones x maxFrames x 16 floats, written into a dynamic structured buffer
    f = fopen("assets/derived/char_anim.bin", "rb");
    if (!f) { printf("missing char_anim.bin\n"); return 0; }
    unsigned int boneCount = 0, maxFrames = 0, clipCount = 0;
    fread(&boneCount, 4, 1, f); fread(&maxFrames, 4, 1, f); fread(&clipCount, 4, 1, f);
    fread(&g_animFrames[0], 4, 1, f); fread(&g_animFrameCount, 4, 1, f);
    // first clip is run: rewind to read its matrices, store the stride for later
    const long animDataStart = ftell(f);
    fclose(f);
    g_boneCount = boneCount;

    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_DYNAMIC;
    bd.ByteWidth = sizeof(float) * 16 * boneCount;
    bd.BindFlags = D3D11_BIND_SHADER_RESOURCE;
    bd.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
    bd.MiscFlags = D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    bd.StructureByteStride = sizeof(float) * 16;
    if (FAILED(g_device->lpVtbl->CreateBuffer(g_device, &bd, NULL, &g_boneBuf))) {
        printf("bone buffer failed\n"); return 0;
    }
    D3D11_SHADER_RESOURCE_VIEW_DESC bv;
    ZeroMemory(&bv, sizeof(bv));
    bv.Format = DXGI_FORMAT_UNKNOWN;
    bv.ViewDimension = D3D11_SRV_DIMENSION_BUFFER;
    bv.Buffer.FirstElement = 0;
    bv.Buffer.NumElements = boneCount;
    if (FAILED(g_device->lpVtbl->CreateShaderResourceView(g_device, (ID3D11Resource*)g_boneBuf, &bv, &g_boneSRV))) {
        printf("bone SRV failed\n"); return 0;
    }

    // constant buffer
    ZeroMemory(&bd, sizeof(bd));
    bd.Usage = D3D11_USAGE_DYNAMIC;
#ifndef MING_WORLD
    bd.ByteWidth = sizeof(CharacterConstants);
    bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    bd.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
    if (FAILED(g_device->lpVtbl->CreateBuffer(g_device, &bd, NULL, &g_charCB))) {
        printf("char cb failed\n"); return 0;
    }

    if (!loadTextureInto("assets/derived/char_rgba.bin", &g_charTex, &g_charTexView, &g_charSampler)) return 0;

    // Character normal map, hero02_nml. Missing is not fatal: the figure just shades unperturbed.
    if (!loadTextureInto("assets/derived/char_bump_rgba.bin", &g_charBumpTex,
                         &g_charBumpView, &g_charBumpSampler)) {
        printf("character bump texture missing\n");
    }
#endif
    printf("character: %u verts, %u indices, %u bones, %u frames\n", count, icount, boneCount, g_animFrameCount);
    (void)animDataStart;
    return 1;
}

// Reads one animation frame's bone matrices straight from the file. The file layout puts
// both clips back to back, so a seek per frame is simpler than holding all 126 frames of
// matrices in memory for a demo.
// Reads the bone matrices the driver baked, which already include the figure's placement.
static int uploadBonesFromShared(void)
{
    if (!g_snapshotValid) return 0;
    D3D11_MAPPED_SUBRESOURCE map;
    if (FAILED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)g_boneBuf, 0,
                                      D3D11_MAP_WRITE_DISCARD, 0, &map)))
        return 0;
    memcpy(map.pData, g_snapshot.bones, sizeof(g_snapshot.bones));
    g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)g_boneBuf, 0);
    return 1;
}

static int uploadBoneFrame(unsigned int clipIndex, unsigned int frame)
{
    // R1_NO_SKIN fills the bone buffer with identity matrices. If the figure appears in
    // bind pose with this set, the pipeline and the vertex data are sound and the fault is
    // in the skin matrices; if it still does not appear, the fault is upstream of them.
    static int noSkin = -1;
    if (noSkin < 0) noSkin = getenv("R1_NO_SKIN") ? 1 : 0;
    if (noSkin) {
        float* ident = (float*)malloc(sizeof(float) * 16 * g_boneCount);
        for (unsigned int b = 0; b < g_boneCount; ++b) {
            float* m = ident + b * 16;
            for (int k = 0; k < 16; ++k) m[k] = 0.0f;
            m[0] = m[5] = m[10] = m[15] = 1.0f;
        }
        D3D11_MAPPED_SUBRESOURCE map;
        if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)g_boneBuf, 0,
                                             D3D11_MAP_WRITE_DISCARD, 0, &map))) {
            memcpy(map.pData, ident, sizeof(float) * 16 * g_boneCount);
            g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)g_boneBuf, 0);
        }
        free(ident);
        return 1;
    }
    FILE* f = fopen("assets/derived/char_anim.bin", "rb");
    if (!f) return 0;
    unsigned int boneCount = 0, maxFrames = 0, clipCount = 0;
    fread(&boneCount, 4, 1, f); fread(&maxFrames, 4, 1, f); fread(&clipCount, 4, 1, f);
    long off = ftell(f);
    for (unsigned int c = 0; c < clipCount; ++c) {
        unsigned int first = 0, cnt = 0;
        fseek(f, off, SEEK_SET);
        fread(&first, 4, 1, f); fread(&cnt, 4, 1, f);
        off += 8;
        if (c == clipIndex) {
            if (frame >= cnt) frame = cnt - 1;
            fseek(f, off + (long)frame * boneCount * 16 * 4, SEEK_SET);
            float* mats = (float*)malloc(sizeof(float) * 16 * boneCount);
            fread(mats, 4, 16 * boneCount, f);
            D3D11_MAPPED_SUBRESOURCE map;
            if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)g_boneBuf, 0,
                                                 D3D11_MAP_WRITE_DISCARD, 0, &map))) {
                memcpy(map.pData, mats, sizeof(float) * 16 * boneCount);
                g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)g_boneBuf, 0);
            }
            free(mats);
            fclose(f);
            return 1;
        }
        off += (long)cnt * boneCount * 16 * 4;
    }
    fclose(f);
    return 0;
}

// Screen point to a point on the y = 0 ground plane.
//
// Rather than inverting the 4x4, this walks the same basis the projection was built from, the
// way the verified CPU renderer's unproject_ground does: build a ray through the pixel, then
// intersect it with the ground plane. Reusing the construction that was already checked
// against the CPU camera avoids a second, independent derivation that could disagree with the
// first.
// The navigation surface at a world (x, z), at or below a probe height.
//
// The overlay geometry already holds every navigation cell with its own height, so the surface
// question is answered from it rather than from the terrain height field: the terrain has no
// deck, and picking from it is what made a click on the bridge resolve to the ground under it.
// Returns the highest cell at that column that is not above the probe, which mirrors
// World::PutOnFloor probing downward from the figure's head height.
static int navSurfaceAt(float x, float z, float probeY, float* outY)
{
    if (!g_navVerts || g_navVertCount == 0) return 0;
    const float cell = 0.25f;
    const int gx = (int)floorf(x / cell + 0.5f);
    const int gz = (int)floorf(z / cell + 0.5f);
    int found = 0;
    float best = -1e30f;
    float bestNear = 1e30f;
    // A cell is four vertices; walk the cell index and read its centre height.
    for (unsigned int i = 0; i + 3 < g_navVertCount; i += 4) {
        const float cx = g_navVerts[i * 3 + 0];
        const float cz = g_navVerts[i * 3 + 2];
        const int cgx = (int)floorf(cx / cell + 0.5f);
        const int cgz = (int)floorf(cz / cell + 0.5f);
        if (cgx != gx || cgz != gz) continue;
        const float cy = g_navVerts[i * 3 + 1];
        // Highest surface in this column, regardless of the probe.
        //
        // Filtering by the probe here made the crossing test below impossible: every candidate
        // was at or under the ray point, so the difference never changed sign and every click
        // missed. The probe is only used to prefer the surface the figure is on when a column
        // has both a deck and a floor.
        // The highest surface in the column is the one a downward ray meets first. Picking the
        // one nearest the probe instead made the answer chase the ray, and the crossing test lost
        // its sign change.
        if (!found || cy > best) { best = cy; found = 1; }
        (void)bestNear;
    }
    if (!found) return 0;
    *outY = best;
    return 1;
}

#ifdef MING_WORLD
#include "ming/render.h"
#endif
static int screenToGround(float sx, float sy, float* outX, float* outZ)
{
    if (!g_haveFrame) return 0;
    const float focal = g_frameFocal;
    const float fx = (sx - g_frameW * 0.5f) / focal;
    const float fy = -(sy - g_frameH * 0.5f) / focal;
    const float dx = g_eyeFwd[0] + g_eyeRight[0] * fx + g_eyeUp[0] * fy;
    const float dy = g_eyeFwd[1] + g_eyeRight[1] * fx + g_eyeUp[1] * fy;
    const float dz = g_eyeFwd[2] + g_eyeRight[2] * fx + g_eyeUp[2] * fy;
    if (fabsf(dy) < 1e-6f) return 0;
#ifdef MING_WORLD
    return pickMing(dx,dy,dz,outX,outZ);
#endif

    // March the ray instead of intersecting the y = 0 plane.
    //
    // The old form solved for y = 0. The ground here is not flat, it moves between about -1.2
    // and 0.5, and the deck sits at 5.27; a click on the deck was answered with wherever the ray
    // crossed y = 0, which is past the deck and lower down, so the figure walked under the bridge
    // instead of onto it. With the camera turned the ray is shallower and the error grows, which
    // is why a 90 degree view made it much worse.
    //
    // Stepping along the ray and asking the navigation mesh for the surface at each step finds
    // the first real surface, deck included, and the step is small enough to keep the hit point
    // within a cell.
    // The first surface the ray crosses, not the first one near it.
    //
    // The test is a crossing: the previous sample was above the surface and this one is below.
    // Testing only "this sample is near a surface" made a click high on the screen miss
    // altogether, because the ray passes well above the ground for most of its length and the
    // sample that did cross stepped over the surface between two samples.
    const float stepLen = 0.2f;
    const float maxDist = 400.0f;
    float prevDiff = 0.0f;
    int havePrev = 0;
    for (float t = stepLen; t < maxDist; t += stepLen) {
        const float px = g_eyePos[0] + dx * t;
        const float py = g_eyePos[1] + dy * t;
        const float pz = g_eyePos[2] + dz * t;
        float sy = 0.0f;
        if (!navSurfaceAt(px, pz, py, &sy)) { havePrev = 0; continue; }
        const float diff = py - sy;
        if (havePrev && prevDiff > 0.0f && diff <= 0.0f) {
            *outX = px;
            *outZ = pz;
            return 1;
        }
        prevDiff = diff;
        havePrev = 1;
    }
    return 0;
}

static LRESULT CALLBACK wndProc(HWND h, UINT msg, WPARAM wp, LPARAM lp)
{
#ifdef MING_WORLD
    if (mapInput(h,msg,wp,lp)) return 0;
#endif
    switch (msg) {
    case WM_DESTROY:
        g_running = 0; PostQuitMessage(0); return 0;
    case WM_MOUSEWHEEL:
    {
        // GameCamera::Zoom takes an amount, scales it by 0.1 and adds it to the normalised
        // value, then clamps to 0..1. One notch is one unit of amount, so the change is 0.1.
        const short delta = (short)HIWORD(wp);
        const float amount = (delta > 0) ? 1.0f : -1.0f;
        g_zoomNorm += amount * 0.1f;
        if (g_zoomNorm < 0.0f) g_zoomNorm = 0.0f;
        if (g_zoomNorm > 1.0f) g_zoomNorm = 1.0f;
        g_camDistanceTarget = (CAM_DIST_MAX - CAM_DIST_MIN) * g_zoomNorm + CAM_DIST_MIN;
        return 0;
    }
    case WM_LBUTTONDOWN:
    {
        float wx = 0.0f, wz = 0.0f;
        const int mx = (int)(short)LOWORD(lp), my = (int)(short)HIWORD(lp);
        const int hit = screenToGround((float)mx, (float)my, &wx, &wz);
        // Log every click, hit or miss, to a file. Whether the window receives the message at
        // all, and whether the ray reaches the ground, are two different failures and the log
        // separates them.
        FILE* lg = fopen("click.log", "a");
        if (lg) {
            fprintf(lg, "LBUTTONDOWN screen=(%d,%d) haveFrame=%d hit=%d world=(%.3f,%.3f)\n",
                    mx, my, g_haveFrame, hit, wx, wz);
            fclose(lg);
        }
        if (hit) writeInput(wx, wz, 1);
        g_dragging = 1;
        SetCapture(h);
        return 0;
    }
    case WM_LBUTTONUP:
        g_dragging = 0;
        ReleaseCapture();
        return 0;
    case WM_MOUSEMOVE:
        if (g_dragging) {
            // Hold and drag repaths continuously, matching the shipped behaviour where the
            // destination follows the cursor until the button is released.
            float wx = 0.0f, wz = 0.0f;
            const int mx = (int)(short)LOWORD(lp), my = (int)(short)HIWORD(lp);
            if (screenToGround((float)mx, (float)my, &wx, &wz)) writeInput(wx, wz, 2);
        }
        return 0;
    case WM_KEYDOWN:
        if (wp == VK_F12) { g_dumpRequest = 1; return 0; }
        // Camera rotation. Q turns one way, E the other.
        if (wp == 'Q') { g_camYaw -= CAM_YAW_STEP; return 0; }
        if (wp == 'E') { g_camYaw += CAM_YAW_STEP; return 0; }
        // T toggles the navigation mesh overlay.
        if (wp == 'T') { g_showNavMesh = !g_showNavMesh; return 0; }
    // Display settings, until there is a menu to hold them.
    //
    //   F  cycle 30 / 60 / 120 / uncapped
    //   V  toggle vertical sync
    //
    // Both write through to options_r1.txt, so a choice survives a restart. Neither key is
    // claimed by the shipped game for this purpose, and both are additions: the shipped product
    // exposes vertical sync only as a settings-file key and has no frame cap at all.
    if (wp == 'F') {
        int idx = 0;
        for (int i = 0; i < 4; ++i) if (kFpsChoices[i] == g_fpsLimit) { idx = i; break; }
        idx = (idx + 1) % 4;
        g_fpsLimit = kFpsChoices[idx];
        writeSettingInt(kVsyncOptionFile, "fpsLimit", g_fpsLimit);
        printf("[settings] fpsLimit=%d\n", g_fpsLimit); fflush(stdout);
        return 0;
    }
    if (wp == 'V') {
        g_vsyncOn = !g_vsyncOn;
        writeSettingInt(kVsyncOptionFile, "vsync", g_vsyncOn);
        printf("[settings] vsync=%s\n", g_vsyncOn ? "on" : "off"); fflush(stdout);
        return 0;
    }
        // Escape no longer quits. Every session was ending on the clean teardown path after a few
        // seconds, which from outside looked like a crash: a stray Escape closed it. Quitting now needs
        // Alt+F4 or the close button, both deliberate.
        return 0;
    }
    return DefWindowProcA(h, msg, wp, lp);
}

static int createDepth(int w, int h)
{
    if (g_dsv) { g_dsv->lpVtbl->Release(g_dsv); g_dsv = NULL; }
    if (g_depthTex) { g_depthTex->lpVtbl->Release(g_depthTex); g_depthTex = NULL; }

    D3D11_TEXTURE2D_DESC dd;
    ZeroMemory(&dd, sizeof(dd));
    dd.Width = w; dd.Height = h; dd.MipLevels = 1; dd.ArraySize = 1;
    dd.Format = DXGI_FORMAT_D32_FLOAT;
    dd.SampleDesc.Count = 1;
    dd.Usage = D3D11_USAGE_DEFAULT;
    dd.BindFlags = D3D11_BIND_DEPTH_STENCIL;
    if (FAILED(g_device->lpVtbl->CreateTexture2D(g_device, &dd, NULL, &g_depthTex))) return 0;

    D3D11_DEPTH_STENCIL_VIEW_DESC dv;
    ZeroMemory(&dv, sizeof(dv));
    dv.Format = dd.Format;
    dv.ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D;
    if (FAILED(g_device->lpVtbl->CreateDepthStencilView(g_device, (ID3D11Resource*)g_depthTex, &dv, &g_dsv)))
        return 0;
    return 1;
}

static int createRTV(void)
{
    ID3D11Texture2D* back = NULL;
    if (FAILED(g_swapchain->lpVtbl->GetBuffer(g_swapchain, 0, &IID_ID3D11Texture2D, (void**)&back)))
        return 0;
    HRESULT hr = g_device->lpVtbl->CreateRenderTargetView(g_device, (ID3D11Resource*)back, NULL, &g_rtv);
    back->lpVtbl->Release(back);
    if (FAILED(hr)) return 0;
    return createDepth(g_width, g_height);
}

static void pumpStartupMessages(void)
{
    MSG msg;
    while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    if (startupWindow && !IsWindow(startupWindow)) driver.cancelled = TRUE;
}

static void windowsDriverError(const wchar_t *action, DWORD error)
{
    swprintf(driverReason, 512, L"%ls（Windows 错误 %lu）。", action, error);
}

// TRUE ends interpreter discovery, including definitive application failures.
static BOOL tryDriverPython(const wchar_t *python, BOOL launcher, void *unused)
{
    (void)unused;
    pumpStartupMessages();
    if (driver.cancelled) return TRUE;
    wchar_t cmd[DRIVER_PYTHON_PATH_CAP];
    int length = swprintf(cmd, DRIVER_PYTHON_PATH_CAP,
        L"\"%ls\" %ls-u drive-d3d.py --session-id %lu --work-dir \"%ls\"",
        python, launcher ? L"-3 " : L"", GetCurrentProcessId(), driver.dir);
    if (length <= 0 || length >= DRIVER_PYTHON_PATH_CAP) {
        wcscpy(driverReason, L"Python 启动路径过长。");
        return FALSE;
    }
    driver.job = CreateJobObjectW(NULL, NULL);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits = {0};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!driver.job || !SetInformationJobObject(driver.job, JobObjectExtendedLimitInformation,
                                                &limits, sizeof(limits))) {
        windowsDriverError(L"无法创建驱动进程组", GetLastError());
        closeDriverProcesses();
        return TRUE;
    }
    SECURITY_ATTRIBUTES inherit = {sizeof(inherit), NULL, TRUE};
    HANDLE output = CreateFileW(driver.log, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                                &inherit, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    HANDLE input = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                               &inherit, OPEN_EXISTING, 0, NULL);
    if (output == INVALID_HANDLE_VALUE || input == INVALID_HANDLE_VALUE) {
        windowsDriverError(L"无法打开驱动日志或标准输入", GetLastError());
        if (output != INVALID_HANDLE_VALUE) CloseHandle(output);
        if (input != INVALID_HANDLE_VALUE) CloseHandle(input);
        closeDriverProcesses();
        return TRUE;
    }
    STARTUPINFOW si = {0};
    si.cb = sizeof(si);
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = si.hStdError = output;
    si.hStdInput = input;
    PROCESS_INFORMATION pi = {0};
    BOOL launched = CreateProcessW(python, cmd, NULL, NULL, TRUE, CREATE_SUSPENDED | CREATE_NO_WINDOW,
                                   NULL, clientDir, &si, &pi);
    DWORD error = launched ? 0 : GetLastError();
    CloseHandle(output);
    CloseHandle(input);
    if (!launched) {
        windowsDriverError(L"无法启动 Python", error);
        closeDriverProcesses();
        return FALSE;
    }
    // Bind the child before it can start Recast. A close or crash of the renderer
    // releases the job and all descendants, including interpreter launcher shims.
    driver.process = pi.hProcess;
    if (!AssignProcessToJobObject(driver.job, pi.hProcess) || ResumeThread(pi.hThread) == (DWORD)-1) {
        windowsDriverError(L"无法启动受管驱动", GetLastError());
        TerminateProcess(pi.hProcess, 1);
        CloseHandle(pi.hThread);
        closeDriverProcesses();
        return TRUE;
    }
    CloseHandle(pi.hThread);
    const ULONGLONG deadline = GetTickCount64() + 60000;
    while (!driver.cancelled) {
        pumpStartupMessages();
        DWORD wait = MsgWaitForMultipleObjects(1, &driver.process, FALSE, 20, QS_ALLINPUT);
        if (wait == WAIT_OBJECT_0) {
            DWORD code = 0;
            GetExitCodeProcess(driver.process, &code);
            swprintf(driverReason, 512, L"角色驱动在初始化时退出（退出码 %lu）。", code);
            closeDriverProcesses();
            return code == 70;
        }
        if (wait == WAIT_FAILED) {
            windowsDriverError(L"无法读取驱动状态", GetLastError());
            break;
        }
        readCharState();
        if (g_snapshotValid) return TRUE;
        if (GetTickCount64() >= deadline) {
            wcscpy(driverReason, L"角色驱动在 60 秒内未完成初始化。");
            break;
        }
    }
    closeDriverProcesses();
    return TRUE;
}

static BOOL startDriver(void)
{
#ifdef MING_WORLD
    if (capturing) {
        find_driver_python(clientDir, tryDriverPython, NULL);
        if (!g_snapshotValid) {
            driver.keepLog=TRUE;
            printf("Driver initialization failed, log: %ls\n",driver.log);
        }
        return g_snapshotValid;
    }
#endif
    wcscpy(driverReason, L"未找到可启动角色驱动的 Python 3.8 或更高版本。");
    startupWindow = CreateWindowExW(WS_EX_APPWINDOW, L"STATIC", L"Grim Dawn R1 · 正在启动角色驱动…",
        WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_VISIBLE,
        CW_USEDEFAULT, CW_USEDEFAULT, 380, 84, NULL, NULL, GetModuleHandleW(NULL), NULL);
    if (startupWindow) {
        CreateWindowW(L"STATIC", L"正在准备角色和寻路数据…", WS_CHILD | WS_VISIBLE,
                      15, 10, 320, 24, startupWindow, NULL, GetModuleHandleW(NULL), NULL);
        UpdateWindow(startupWindow);
    }
    find_driver_python(clientDir, tryDriverPython, NULL);
    if (startupWindow && IsWindow(startupWindow)) DestroyWindow(startupWindow);
    startupWindow = NULL;
    if (!driver.cancelled && !g_snapshotValid) showDriverError(NULL);
    return !driver.cancelled && g_snapshotValid;
}

#ifdef MING_WORLD
// During startup this worker exclusively owns the immediate context. The
// window thread only services the launcher and waits for the first valid pose.
static ULONGLONG launchTime;
static DWORD WINAPI prepareMingGraphics(void *unused)
{
    (void)unused;
    if (!initMing() || !loadCharacter()) return 0;
    printf("startup graphics %llu ms (%u cached, %u compiled)\n",
           GetTickCount64()-launchTime,cachedShaders,compiledShaders);
    return 1;
}
#endif

int main(void)
{
    atexit(stopDriver);
#ifdef MING_WORLD
    launchTime=GetTickCount64();
    SetEnvironmentVariableW(L"R1_STREAM_SCENE",L"1");
    SetEnvironmentVariableW(L"R1_MING_LOCAL_SKIN",L"1");
    SetEnvironmentVariableW(L"R1_MING_SCENE_WEATHER",L"1");
    capturing=getenv("MING_CAPTURE")!=NULL;
    // Existing motion captures include absolute translations. The interactive
    // driver always uses actor-local matrices with this version of the client.
    localSkin=!(capturing && getenv("MING_MOTION")) || getenv("MING_MOTION_LOCAL")!=NULL;
    UINT poseCount=0,poseIndex=0;
    LARGE_INTEGER windEpoch;
    QueryPerformanceCounter(&windEpoch);
    static CharSnapshot trace[300];
    // Optional capture-only camera keyframes use the gameplay pitch, terrain
    // clearance and projection. Each pose has a yaw and an eased distance.
    static float cameraKeys[300][2];
    int trackCamera=0;
    if(capturing && getenv("MING_MOTION")) {
        FILE *file=fopen("ming/preview/pose.bin","rb");
        if(!file)return 1;
        int loaded=fread(&poseCount,4,1,file)==1 && poseCount && poseCount<=300 &&
                   fread(trace,sizeof *trace,poseCount,file)==poseCount;
        fclose(file);
        if(!loaded)return 1;
        if(getenv("MING_CAMERA_TRACK")) {
            file=fopen("ming/preview/camera.bin","rb");
            if(!file)return 1;
            trackCamera=fread(cameraKeys,sizeof cameraKeys[0],poseCount,file)==poseCount &&
                        fgetc(file)==EOF;
            fclose(file);
            if(!trackCamera)return 1;
            for(UINT i=0;i<poseCount;i++) {
                float yaw=cameraKeys[i][0],d=cameraKeys[i][1];
                if(!(yaw>=-12.57f && yaw<=12.57f && d>=CAM_DIST_MIN && d<=CAM_DIST_MAX))return 1;
            }
        }
    }
    if (capturing) {
        freopen("ming/preview/capture.log","w",stdout);
        setvbuf(stdout,NULL,_IONBF,0);
        printf("Preparing capture\n");
    }
    g_camYaw=0.0f;
    g_zoomNorm=.50f;
    g_camDistance=g_camDistanceTarget=30.f;
    if (capturing && getenv("MING_DETAIL")) {
        mingCamera=getenv("MING_STREET")?STREET_CAMERA:PORTRAIT_CAMERA;
        g_camYaw=(float)atof(getenv("MING_DETAIL"));
    }
#endif
    if (!prepareDriver()) {
#ifdef MING_WORLD
        if (capturing) { printf("prepareDriver failed %lu\n",GetLastError()); return 1; }
#endif
        windowsDriverError(L"无法准备游戏目录或驱动临时目录", GetLastError());
        showDriverError(NULL);
        return 1;
    }
    SetProcessDPIAware();
#ifdef MING_WORLD
    if (capturing) printf("Directory prepared %ls\n",driver.dir);
#endif
#ifndef MING_WORLD
    if (!startDriver()) return driver.cancelled ? 0 : 1;
#endif
    WNDCLASSA wc;
    ZeroMemory(&wc, sizeof(wc));
    wc.style = CS_HREDRAW | CS_VREDRAW;
    wc.lpfnWndProc = wndProc;
    wc.hInstance = GetModuleHandleA(NULL);
    wc.hCursor = LoadCursorA(NULL, IDC_ARROW);
    wc.lpszClassName = "R1Terrain";
    RegisterClassA(&wc);

    g_width = GetSystemMetrics(SM_CXSCREEN);
    g_height = GetSystemMetrics(SM_CYSCREEN);
    loadDisplaySettings();
#ifdef MING_WORLD
    if (capturing) { g_width=1360; g_height=816; }
#endif

    // Raise the scheduler's timer resolution while the program runs.
    //
    // Sleep is quantised to the system tick, which defaults to about 15.6ms. That is longer than
    // a 30 or 60 fps interval, so a cap built on Sleep undershoots: measured 21.4 fps when 30 was
    // asked for and 51.4 when 60 was. timeBeginPeriod(1) drops the tick to a millisecond, which
    // makes the pacing land on the interval rather than past it. The matching timeEndPeriod runs
    // on exit.

#ifdef MING_WORLD
    HWND hwnd=CreateWindowExA(0,wc.lpszClassName,"Grim Dynasty | 1627",
        WS_POPUP,0,0,g_width,g_height,NULL,NULL,wc.hInstance,NULL);
    if (!hwnd) return 1;
#else
    HWND hwnd = CreateWindowExA(0, wc.lpszClassName, "Grim Dawn R1 - D3D11 terrain",
                                WS_POPUP | WS_VISIBLE, 0, 0, g_width, g_height,
                                NULL, NULL, wc.hInstance, NULL);
    if (!hwnd) { printf("CreateWindow failed\n"); return 1; }
    SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, g_width, g_height, SWP_SHOWWINDOW);
    SetForegroundWindow(hwnd);
    SetFocus(hwnd);

#endif
    const D3D_FEATURE_LEVEL want[] = { D3D_FEATURE_LEVEL_11_0 };
    D3D_FEATURE_LEVEL got = 0;
    // The debug layer names the fault instead of leaving a black screen. It costs frame
    // rate, so it is opt in through an environment variable.
    UINT createFlags = 0;
    if (getenv("R1_DEBUG_LAYER")) createFlags |= D3D11_CREATE_DEVICE_DEBUG;
    HRESULT hr = D3D11CreateDevice(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, createFlags, want, 1,
                                   D3D11_SDK_VERSION, &g_device, &got, &g_context);
    if (FAILED(hr) && createFlags) {
        printf("debug device failed, retrying without it\n");
        hr = D3D11CreateDevice(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, 0, want, 1,
                               D3D11_SDK_VERSION, &g_device, &got, &g_context);
    }
#ifdef MING_WORLD
    if (FAILED(hr)) hr=D3D11CreateDevice(NULL,D3D_DRIVER_TYPE_WARP,NULL,0,want,1,
        D3D11_SDK_VERSION,&g_device,&got,&g_context);
#endif
    if (FAILED(hr)) { printf("device 0x%08lx\n", (unsigned long)hr); return 1; }
    printf("device ok 0x%x\n", (unsigned)got);

    IDXGIDevice* dxdev = NULL;
    g_device->lpVtbl->QueryInterface(g_device, &IID_IDXGIDevice, (void**)&dxdev);
    IDXGIAdapter* ad = NULL;
    if (dxdev) dxdev->lpVtbl->GetAdapter(dxdev, &ad);
    IDXGIFactory2* factory = NULL;
    if (ad) {
        IDXGIFactory* f1 = NULL;
        ad->lpVtbl->GetParent(ad, &IID_IDXGIFactory, (void**)&f1);
        if (f1) { f1->lpVtbl->QueryInterface(f1, &IID_IDXGIFactory2, (void**)&factory); f1->lpVtbl->Release(f1); }
    }

    DXGI_SWAP_CHAIN_DESC1 sd;
    ZeroMemory(&sd, sizeof(sd));
    sd.Width = g_width; sd.Height = g_height;
    sd.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    sd.SampleDesc.Count = 1;
    sd.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    sd.BufferCount = 2;
    sd.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    hr = factory->lpVtbl->CreateSwapChainForHwnd(factory, (IUnknown*)g_device, hwnd, &sd, NULL, NULL, &g_swapchain);
    factory->lpVtbl->MakeWindowAssociation(factory, hwnd, DXGI_MWA_NO_ALT_ENTER);
    factory->lpVtbl->Release(factory);
    if (ad) ad->lpVtbl->Release(ad);
    if (dxdev) dxdev->lpVtbl->Release(dxdev);
    if (FAILED(hr)) { printf("swapchain 0x%08lx\n", (unsigned long)hr); return 1; }

    if (!createRTV()) { printf("rtv failed\n"); return 1; }

    // ---- shaders
#ifndef MING_WORLD
    ID3DBlob *vsBlob = NULL, *psBlob = NULL;
    if (!compileShader("terrain.hlsl", "VSMain", "vs_5_0", &vsBlob)) return 1;
    if (!compileShader("terrain.hlsl", "PSMain", "ps_5_0", &psBlob)) return 1;
    g_device->lpVtbl->CreateVertexShader(g_device, vsBlob->lpVtbl->GetBufferPointer(vsBlob),
                                         vsBlob->lpVtbl->GetBufferSize(vsBlob), NULL, &g_vs);
    g_device->lpVtbl->CreatePixelShader(g_device, psBlob->lpVtbl->GetBufferPointer(psBlob),
                                        psBlob->lpVtbl->GetBufferSize(psBlob), NULL, &g_ps);

    D3D11_INPUT_ELEMENT_DESC elems[] = {
        { "POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0,  D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "NORMAL",   0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 12, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "TEXCOORD", 0, DXGI_FORMAT_R32G32_FLOAT,    0, 24, D3D11_INPUT_PER_VERTEX_DATA, 0 },
    };
    g_device->lpVtbl->CreateInputLayout(g_device, elems, 3,
                                        vsBlob->lpVtbl->GetBufferPointer(vsBlob),
                                        vsBlob->lpVtbl->GetBufferSize(vsBlob), &g_layout);
    vsBlob->lpVtbl->Release(vsBlob);
    psBlob->lpVtbl->Release(psBlob);
#endif
    // ---- character shaders
    ID3DBlob *cvs = NULL, *cps = NULL;
#ifdef MING_WORLD
    const char* heroShader="ming/armor.hlsl";
#else
    const char* heroShader="character.hlsl";
#endif
    if (!compileShader(heroShader, "VSMain", "vs_5_0", &cvs)) return 1;
    if (!compileShader(heroShader, "PSMain", "ps_5_0", &cps)) return 1;
    HRESULT hrc = g_device->lpVtbl->CreateVertexShader(g_device, cvs->lpVtbl->GetBufferPointer(cvs),
                                         cvs->lpVtbl->GetBufferSize(cvs), NULL, &g_charVS);
    printf("char VS create 0x%08lx ptr=%p\n", (unsigned long)hrc, (void*)g_charVS);
    hrc = g_device->lpVtbl->CreatePixelShader(g_device, cps->lpVtbl->GetBufferPointer(cps),
                                        cps->lpVtbl->GetBufferSize(cps), NULL, &g_charPS);
    printf("char PS create 0x%08lx ptr=%p\n", (unsigned long)hrc, (void*)g_charPS);
    D3D11_INPUT_ELEMENT_DESC celems[] = {
        { "POSITION",    0, DXGI_FORMAT_R32G32B32_FLOAT,    0,  0, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "NORMAL",      0, DXGI_FORMAT_R32G32B32_FLOAT,    0, 12, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "TEXCOORD",    0, DXGI_FORMAT_R32G32_FLOAT,       0, 24, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "BLENDINDICES",0, DXGI_FORMAT_R8G8B8A8_UINT,      0, 32, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "BLENDWEIGHT", 0, DXGI_FORMAT_R32G32B32A32_FLOAT, 0, 36, D3D11_INPUT_PER_VERTEX_DATA, 0 },
    };
    hrc = g_device->lpVtbl->CreateInputLayout(g_device, celems, 5,
                                        cvs->lpVtbl->GetBufferPointer(cvs),
                                        cvs->lpVtbl->GetBufferSize(cvs), &g_charLayout);
    printf("char input layout 0x%08lx ptr=%p\n", (unsigned long)hrc, (void*)g_charLayout);
    cvs->lpVtbl->Release(cvs);
    cps->lpVtbl->Release(cps);
    printf("shaders ok\n");

    // ---- constant buffer
    D3D11_BUFFER_DESC cbd;
    ZeroMemory(&cbd, sizeof(cbd));
    cbd.Usage = D3D11_USAGE_DYNAMIC;
    cbd.ByteWidth = sizeof(TerrainConstants);
    cbd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    cbd.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
    if (FAILED(g_device->lpVtbl->CreateBuffer(g_device, &cbd, NULL, &g_cb))) { printf("cb failed\n"); return 1; }

#ifdef MING_WORLD
    HANDLE loading=CreateThread(NULL,0,prepareMingGraphics,NULL,0,NULL);
    BOOL ready=startDriver();
    printf("startup driver %llu ms\n", GetTickCount64()-launchTime);
    DWORD haveChar=0;
    if (loading) {
        if (WaitForSingleObject(loading,INFINITE)==WAIT_OBJECT_0)
            GetExitCodeThread(loading,&haveChar);
        CloseHandle(loading);
    } else if (ready) haveChar=prepareMingGraphics(NULL);
    if (!ready) return driver.cancelled ? 0 : 1;
    if (haveChar!=1 || g_boneCount!=56 || !g_charLayout || !g_charPS || !g_charVS) {
        printf("Ming graphics or skeleton unavailable\n"); return 1;
    }
    if (!capturing) {
        ShowWindow(hwnd,SW_SHOW);
        SetForegroundWindow(hwnd);
        SetFocus(hwnd);
    }
#else
    if (!loadTexture("assets/derived/terrain_rgba.bin")) return 1;

    // Ground normal map. Non fatal: if it is missing the ground still draws, just flat, so a
    // fresh checkout without the derived asset still runs.
    if (!loadTextureInto("assets/derived/terrain_bump_rgba.bin", &g_bumpTex, &g_bumpView, &g_bumpSampler)) {
        printf("bump texture missing, ground will shade flat\n");
    }
    // 30 half cells is 480 units of ground, which keeps the plate edge outside the view at
    // the shipped 40 unit camera distance. The edge of the old 12 cell plate would have been
    // visible at 40 units even with a larger far plane.
    // DEMO terrain.
    //
    // The ground is a flat plane at y = 0, 30 cells either side, with the slate texture tiled
    // every 24 units. The original has a real heightfield reached through Terrain::GetHeight
    // 0x1cc700, and a different tiling. The plate size and the tile size are both choices made
    // here so the frame is filled at the shipped camera distance.
    if (!buildTerrain(30, 24.0f)) return 1;
    // The rock solids are removed. buildLevelSolids is left compiled and callable so the
    // obstacle path can be restored by calling it again.
    loadNavMeshOverlay();

    buildBridges();
    const int haveChar = loadCharacter();
#endif
    const int previewCharacter = getenv("R1_CHAR_ONLY") || getenv("R1_NO_SKIN") ||
                                 getenv("R1_CHAR_AS_TERRAIN");

    D3D11_RASTERIZER_DESC rd;
    ZeroMemory(&rd, sizeof(rd));
    rd.FillMode = D3D11_FILL_SOLID;
    rd.CullMode = D3D11_CULL_NONE;
    rd.DepthClipEnable = TRUE;
    ID3D11RasterizerState* rs = NULL;
    g_device->lpVtbl->CreateRasterizerState(g_device, &rd, &rs);

    LARGE_INTEGER freq, t0, t1;
    QueryPerformanceFrequency(&freq);
    QueryPerformanceCounter(&t0);
    int frames = 0;

    MSG msg;
    int runResult = 0;
    while (g_running) {
        while (PeekMessageA(&msg, NULL, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) g_running = 0;
            TranslateMessage(&msg); DispatchMessageA(&msg);
        }
        if (!g_running) break;
        if (WaitForSingleObject(driver.process, 0) == WAIT_OBJECT_0) {
            DWORD code = 0;
            GetExitCodeProcess(driver.process, &code);
            swprintf(driverReason, 512, L"角色驱动已退出（退出码 %lu）。", code);
            showDriverError(hwnd);
            runResult = 1;
            break;
        }

        // ---- camera, from the recovered parameters
        // The camera follows the character, which is what the shipped game does. With a
        // fixed camera aimed at the origin the figure simply walks out of frame and the
        // scene stops changing, which looked like a broken renderer rather than a camera
        // that never moved.
        LARGE_INTEGER _t0, _t1, _t2, _t3;
        QueryPerformanceCounter(&_t0);
        readCharState();
        QueryPerformanceCounter(&_t1);
#ifdef MING_WORLD
        if(poseCount){ g_snapshot=trace[poseIndex];g_snapshotValid=1; }
#endif
        const CharState charState = g_snapshot.state;
        RootPosition root = {0};
        if (g_snapshotValid)
            root = presentationRoot(&charState, (double)_t1.QuadPart / (double)freq.QuadPart);

        // Constrain only the camera to the rendered terrain. The figure retains its world position.
#ifdef MING_WORLD
        if(poseCount)root=(RootPosition){charState.x,charState.y,charState.z};
        const float halfPlate = 50000.f;
#else
        const float halfPlate = 30.0f * CELL_UNITS;
#endif
        const float camX = fminf(halfPlate, fmaxf(-halfPlate, root.x));
        const float camZ = fminf(halfPlate, fmaxf(-halfPlate, root.z));

        // Distance easing, following GameCamera::Update 0x1802bf120.
        //
        // The shipped easing is not a fixed time constant. It takes the remaining gap,
        // multiplies by the frame time in seconds and by 4, then clamps the step so it can
        // never overshoot: with the target below the current value the step is at most the
        // gap, and likewise above. It is a ratio of the gap, so it closes fast when the gap is
        // large and slowly when it is small, which is what a wheel notch looks like in game.
        {
            const float dtSec = 1.0f / 60.0f;
            const float gap = g_camDistanceTarget - g_camDistance;
            if (fabsf(gap) > 0.0001f) {
                float step = gap * dtSec * 4.0f;
                if (g_camDistanceTarget <= g_camDistance) {
                    if (step <= gap) step = gap;
                } else {
                    if (gap <= step) step = gap;
                }
                g_camDistance += step;
            } else {
                g_camDistance = g_camDistanceTarget;
            }
        }

#ifdef MING_WORLD
        if(trackCamera){
            g_camYaw=cameraKeys[poseIndex][0];
            g_camDistance=g_camDistanceTarget=cameraKeys[poseIndex][1];
        }
#endif
        // RECOVERED: the pitch follows the distance, it is not held constant.
        float camPitchDeg = pitchForDistance(g_camDistance);
        float eyePlaneY = root.y + 1.05f;
        float viewDistance = g_camDistance;
        float fovY=CAMERA_FOVY;
        float targetX=camX, targetZ=camZ;
#ifdef MING_WORLD
        receiveMing(SCENE_FILE);
        const float radians=.01745329252f;
        // Match the near views to the same human scale. A longer portrait
        // lens keeps the apparent size of hat and shoes close to bind space.
        if (capturing && getenv("MING_PAVING_VIEW")) {
            // A repeatable ground inspection shot. The interactive cameras
            // and the character's simulation coordinates are untouched.
            float ahead=(float)atof(getenv("MING_PAVING_VIEW"));
            targetX+=sinf(g_camYaw)*ahead;
            targetZ+=cosf(g_camYaw)*ahead;
            camPitchDeg=32.f;
            eyePlaneY=root.y;
            viewDistance=4.32f;
            fovY=30.f*radians;
        } else if (mingCamera==PORTRAIT_CAMERA) {
            camPitchDeg=2.1f;
            eyePlaneY=root.y+1.34f;
            viewDistance=5.13f;
            fovY=35.5f*radians;
        } else if (mingCamera==STREET_CAMERA) {
            camPitchDeg=.9f;
            eyePlaneY=root.y+2.09f;
            viewDistance=8.15f;
            fovY=42.f*radians;
        } else {
            fovY=48.f*radians;
            camPitchDeg=mingClearPitch(camX,eyePlaneY,camZ,g_camYaw,g_camDistance,camPitchDeg);
        }
#endif
        mat4 wvp = buildViewProjectionAt(targetX, targetZ, eyePlaneY, viewDistance, camPitchDeg,
                                         g_camYaw, fovY,
                                         CAMERA_NEAR, CAMERA_FAR,
                                         (float)g_width, (float)g_height);
        const float eyeX = g_eyePos[0], eyeY = g_eyePos[1], eyeZ = g_eyePos[2];
#ifdef MING_WORLD
        if(trackCamera)printf("camera %u %.8f %.8f %.8f %.8f %.8f %.8f\n",poseIndex,
                              g_camYaw,viewDistance,camPitchDeg,g_mingOrbit[0],g_mingOrbit[1],g_mingOrbit[2]);
#endif

        TerrainConstants c;
        ZeroMemory(&c, sizeof(c));
        c.world = matIdentity();
        c.worldViewProjection = wvp;
        c.normalMatrix = matIdentity();
        c.cameraOrigin[0] = eyeX; c.cameraOrigin[1] = eyeY; c.cameraOrigin[2] = eyeZ;
        // DEMO lighting.
        //
        // None of the four colours below came from the original. The shipped terrain shader
        // takes shadow samplers, a bump sampler and an opacity sampler, and its exact ambient
        // and directional expression was not recovered, so these are a hemispheric ambient
        // plus one directional lobe chosen to look plausible against the real slate texture.
        // They are not a finding, and anything that compares shading to the original will
        // disagree here.
        c.lightPosition[0] = 0.28f; c.lightPosition[1] = 0.86f; c.lightPosition[2] = -0.42f;
        c.lightColor[0] = 1.0f; c.lightColor[1] = 0.97f; c.lightColor[2] = 0.92f; c.lightColor[3] = 1.0f;
        c.groundAmbientColor[0] = 0.10f; c.groundAmbientColor[1] = 0.11f; c.groundAmbientColor[2] = 0.09f;
        c.skyAmbientColor[0] = 0.26f; c.skyAmbientColor[1] = 0.30f; c.skyAmbientColor[2] = 0.36f;
        c.diffuseColor[0] = 1.0f; c.diffuseColor[1] = 1.0f; c.diffuseColor[2] = 1.0f;
        c.fogParams[0] = 20.0f; c.fogParams[1] = CAMERA_FAR; c.fogParams[2] = 0.85f;
        // RECOVERED mechanism, unset value.
        //
        // AmbianceManager::GetShadowIntensity 0x180032cc0 returns the single float at +0xcc and
        // the shipped shader uses it to attenuate direct light. The value itself is runtime
        // world data and was not read, so 0 is written here, which leaves albedo unshadowed.
        // Zero is the neutral value: the shader computes saturate(1 - x).
        c.shadowParams[0] = 0.0f;
#ifdef MING_WORLD
        c.shadowParams[0]=camX; c.shadowParams[1]=camZ;
        // The first unused normal-matrix register is the eye in the same
        // XZ-relative frame as the animated vertices. Y is already local.
        c.normalMatrix.m[0]=g_mingOrbit[0]+(targetX-camX);
        c.normalMatrix.m[1]=eyeY;
        c.normalMatrix.m[2]=g_mingOrbit[2]+(targetZ-camZ);
        c.normalMatrix.m[3]=1.f;
        // One continuous wind clock for the garment solver and both scene passes.
        double windTime=capturing ? poseIndex/30. : (double)(_t1.QuadPart-windEpoch.QuadPart)/freq.QuadPart;
        c.shadowParams[2]=12.f+(float)windTime;
        c.shadowParams[3]=root.y;
        c.lightPosition[0]=root.x-charState.x;
        c.lightPosition[1]=root.y-charState.y;
        c.lightPosition[2]=root.z-charState.z;
        c.lightPosition[3]=(float)localSkin;
        mingWeather(&c,&g_sceneWeather,GetTickCount64());
        // Weather chips are authored in sRGB. Fog and its clear colour
        // share the linear HDR space of the two material passes.
        for (int j=0;j<3;j++) {
            c.fogParams[j]=linearChannel(c.fogParams[j])*.57f;
            c.skyAmbientColor[j]=linearChannel(c.skyAmbientColor[j]);
            c.lightColor[j]=linearChannel(c.lightColor[j]);
        }
        c.fogParams[3]=0.f;
        c.diffuseColor[2]=(float)pbrView;
#endif

        D3D11_MAPPED_SUBRESOURCE map;
        if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)g_cb, 0,
                                             D3D11_MAP_WRITE_DISCARD, 0, &map))) {
            memcpy(map.pData, &c, sizeof(c));
            g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)g_cb, 0);
        }

#ifdef MING_WORLD
        const float *clear=c.fogParams;
#else
        const float clear[4] = { 0.05f, 0.06f, 0.08f, 1.0f };
#endif
        g_context->lpVtbl->OMSetRenderTargets(g_context, 1, &g_rtv, g_dsv);
        g_context->lpVtbl->ClearRenderTargetView(g_context, g_rtv, clear);
        g_context->lpVtbl->ClearDepthStencilView(g_context, g_dsv, D3D11_CLEAR_DEPTH, 1.0f, 0);


        D3D11_VIEWPORT vp = { 0, 0, (float)g_width, (float)g_height, 0.0f, 1.0f };
        g_context->lpVtbl->RSSetViewports(g_context, 1, &vp);
        g_context->lpVtbl->RSSetState(g_context, rs);

        g_context->lpVtbl->IASetPrimitiveTopology(g_context, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
#ifndef MING_WORLD
        UINT stride = sizeof(Vertex), offset = 0;
        g_context->lpVtbl->IASetInputLayout(g_context, g_layout);
        g_context->lpVtbl->IASetVertexBuffers(g_context, 0, 1, &g_vb, &stride, &offset);
        g_context->lpVtbl->IASetIndexBuffer(g_context, g_ib, DXGI_FORMAT_R32_UINT, 0);

        g_context->lpVtbl->VSSetShader(g_context, g_vs, NULL, 0);
        g_context->lpVtbl->VSSetConstantBuffers(g_context, 0, 1, &g_cb);
        g_context->lpVtbl->PSSetShader(g_context, g_ps, NULL, 0);
        g_context->lpVtbl->PSSetConstantBuffers(g_context, 0, 1, &g_cb);
        g_context->lpVtbl->PSSetShaderResources(g_context, 0, 1, &g_texView);
        g_context->lpVtbl->PSSetSamplers(g_context, 0, 1, &g_sampler);
        if (g_bumpView) {
            g_context->lpVtbl->PSSetShaderResources(g_context, 1, 1, &g_bumpView);
            g_context->lpVtbl->PSSetSamplers(g_context, 1, 1, &g_bumpSampler);
        }
#endif

        static int skipTerrain = -1;
        if (skipTerrain < 0) skipTerrain = getenv("R1_CHAR_ONLY") ? 1 : 0;
        // R1_SOLIDS_ONLY draws the level solids on their own, which is the only way to tell
        // whether they are being drawn at all: against the textured ground a solid tinted close
        // to the ground measures the same average colour, so a frame grab cannot separate the
        // two. Alone on the clear colour there is nothing to hide behind.
        static int solidsOnly = -1;
        if (solidsOnly < 0) solidsOnly = getenv("R1_SOLIDS_ONLY") ? 1 : 0;
#ifdef MING_WORLD
        BOOL hero = !getenv("R1_NO_CHAR") && !solidsOnly && (g_snapshotValid || previewCharacter);
        if (hero && !uploadBonesFromShared())
            uploadBoneFrame(charState.clip?1:0,charState.frame>=0?(UINT)charState.frame:0);
        if(hero) updateFabric(windTime,
                              (Thread3){root.x,root.y,root.z},capturing && !poseCount);
        drawMing(&vp,hero,clear,(Thread3){root.x,root.y,root.z},c.shadowParams[2]);
#else
        if (!skipTerrain && !solidsOnly)
            g_context->lpVtbl->DrawIndexed(g_context, g_indexCount, 0, 0);

        // ---- level solids
        //
        // Drawn with the camera matrix untouched. The world positions are already in the vertex
        // data, so this is the same call the terrain makes and needs no matrix composition.
        if (g_solidCount > 0) {
            UINT bstride = sizeof(SolidVertex), boff = 0;
            g_context->lpVtbl->IASetInputLayout(g_context, g_layout);
            g_context->lpVtbl->VSSetShader(g_context, g_vs, NULL, 0);
            g_context->lpVtbl->PSSetShader(g_context, g_ps, NULL, 0);
            g_context->lpVtbl->VSSetConstantBuffers(g_context, 0, 1, &g_cb);
            g_context->lpVtbl->PSSetConstantBuffers(g_context, 0, 1, &g_cb);
            g_context->lpVtbl->PSSetShaderResources(g_context, 0, 1, &g_texView);
            g_context->lpVtbl->PSSetSamplers(g_context, 0, 1, &g_sampler);
            if (g_bumpView) {
                g_context->lpVtbl->PSSetShaderResources(g_context, 1, 1, &g_bumpView);
                g_context->lpVtbl->PSSetSamplers(g_context, 1, 1, &g_bumpSampler);
            }

            TerrainConstants bc;
            ZeroMemory(&bc, sizeof(bc));
            bc.world = matIdentity();
            bc.worldViewProjection = wvp;      // exactly what the terrain uses
            bc.normalMatrix = matIdentity();
            memcpy(bc.cameraOrigin, c.cameraOrigin, sizeof(bc.cameraOrigin));
            memcpy(bc.lightPosition, c.lightPosition, sizeof(bc.lightPosition));
            memcpy(bc.lightColor, c.lightColor, sizeof(bc.lightColor));
            memcpy(bc.groundAmbientColor, c.groundAmbientColor, sizeof(bc.groundAmbientColor));
            memcpy(bc.skyAmbientColor, c.skyAmbientColor, sizeof(bc.skyAmbientColor));
            bc.diffuseColor[0] = 0.55f; bc.diffuseColor[1] = 0.62f;
            bc.diffuseColor[2] = 0.95f; bc.diffuseColor[3] = 1.0f;
            memcpy(bc.fogParams, c.fogParams, sizeof(bc.fogParams));
            memcpy(bc.shadowParams, c.shadowParams, sizeof(bc.shadowParams));

            D3D11_MAPPED_SUBRESOURCE bmap;
            if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)g_cb, 0,
                                                 D3D11_MAP_WRITE_DISCARD, 0, &bmap))) {
                memcpy(bmap.pData, &bc, sizeof(bc));
                g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)g_cb, 0);
            }

            for (int k = 0; k < g_solidCount; ++k) {
                g_context->lpVtbl->IASetVertexBuffers(g_context, 0, 1, &g_solids[k].vb, &bstride, &boff);
                g_context->lpVtbl->IASetIndexBuffer(g_context, g_solids[k].ib, DXGI_FORMAT_R16_UINT, 0);
                g_context->lpVtbl->DrawIndexed(g_context, g_solids[k].indexCount, 0, 0);
            }
        }

        // ---- navigation mesh overlay
        if (g_showNavMesh && g_navIndexCount > 0 && g_navVB && g_navIB) {
            UINT nstride = sizeof(Vertex), noff = 0;
            g_context->lpVtbl->IASetInputLayout(g_context, g_layout);
            g_context->lpVtbl->VSSetShader(g_context, g_vs, NULL, 0);
            g_context->lpVtbl->PSSetShader(g_context, g_ps, NULL, 0);
            g_context->lpVtbl->VSSetConstantBuffers(g_context, 0, 1, &g_cb);
            g_context->lpVtbl->PSSetConstantBuffers(g_context, 0, 1, &g_cb);
            g_context->lpVtbl->PSSetShaderResources(g_context, 0, 1, &g_texView);
            g_context->lpVtbl->PSSetSamplers(g_context, 0, 1, &g_sampler);
            if (g_bumpView) {
                g_context->lpVtbl->PSSetShaderResources(g_context, 1, 1, &g_bumpView);
                g_context->lpVtbl->PSSetSamplers(g_context, 1, 1, &g_bumpSampler);
            }
            TerrainConstants nc;
            ZeroMemory(&nc, sizeof(nc));
            nc.world = matIdentity();
            nc.worldViewProjection = wvp;
            nc.normalMatrix = matIdentity();
            memcpy(nc.cameraOrigin, c.cameraOrigin, sizeof(nc.cameraOrigin));
            memcpy(nc.lightPosition, c.lightPosition, sizeof(nc.lightPosition));
            memcpy(nc.lightColor, c.lightColor, sizeof(nc.lightColor));
            memcpy(nc.groundAmbientColor, c.groundAmbientColor, sizeof(nc.groundAmbientColor));
            memcpy(nc.skyAmbientColor, c.skyAmbientColor, sizeof(nc.skyAmbientColor));
            // Bright cyan, unlit-looking: the overlay is a diagram, not a surface.
            nc.diffuseColor[0] = 0.25f; nc.diffuseColor[1] = 0.95f;
            nc.diffuseColor[2] = 1.10f; nc.diffuseColor[3] = 1.0f;
            memcpy(nc.fogParams, c.fogParams, sizeof(nc.fogParams));
            memcpy(nc.shadowParams, c.shadowParams, sizeof(nc.shadowParams));
            D3D11_MAPPED_SUBRESOURCE nm;
            if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)g_cb, 0,
                                                 D3D11_MAP_WRITE_DISCARD, 0, &nm))) {
                memcpy(nm.pData, &nc, sizeof(nc));
                g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)g_cb, 0);
            }
            g_context->lpVtbl->IASetVertexBuffers(g_context, 0, 1, &g_navVB, &nstride, &noff);
            g_context->lpVtbl->IASetIndexBuffer(g_context, g_navIB, DXGI_FORMAT_R32_UINT, 0);
            g_context->lpVtbl->DrawIndexed(g_context, g_navIndexCount, 0, 0);
        }

        // ---- overpass test pieces
        if (g_bridgeCount > 0) {
            UINT bstride = sizeof(SolidVertex), boff = 0;
            g_context->lpVtbl->IASetInputLayout(g_context, g_layout);
            g_context->lpVtbl->VSSetShader(g_context, g_vs, NULL, 0);
            g_context->lpVtbl->PSSetShader(g_context, g_ps, NULL, 0);
            g_context->lpVtbl->VSSetConstantBuffers(g_context, 0, 1, &g_cb);
            g_context->lpVtbl->PSSetConstantBuffers(g_context, 0, 1, &g_cb);
            g_context->lpVtbl->PSSetShaderResources(g_context, 0, 1, &g_texView);
            g_context->lpVtbl->PSSetSamplers(g_context, 0, 1, &g_sampler);
            // The bridge is drawn without the bump pass while the frame rate fault is being
            // narrowed down.
            {
                ID3D11ShaderResourceView* none = NULL;
                g_context->lpVtbl->PSSetShaderResources(g_context, 1, 1, &none);
            }
            TerrainConstants br;
            ZeroMemory(&br, sizeof(br));
            br.world = matIdentity();
            br.worldViewProjection = wvp;
            br.normalMatrix = matIdentity();
            memcpy(br.cameraOrigin, c.cameraOrigin, sizeof(br.cameraOrigin));
            memcpy(br.lightPosition, c.lightPosition, sizeof(br.lightPosition));
            memcpy(br.lightColor, c.lightColor, sizeof(br.lightColor));
            memcpy(br.groundAmbientColor, c.groundAmbientColor, sizeof(br.groundAmbientColor));
            memcpy(br.skyAmbientColor, c.skyAmbientColor, sizeof(br.skyAmbientColor));
            // Warmer than the rocks so the two pieces are easy to tell apart from the ground.
            br.diffuseColor[0] = 1.10f; br.diffuseColor[1] = 0.95f;
            br.diffuseColor[2] = 0.75f; br.diffuseColor[3] = 1.0f;
            memcpy(br.fogParams, c.fogParams, sizeof(br.fogParams));
            memcpy(br.shadowParams, c.shadowParams, sizeof(br.shadowParams));
            D3D11_MAPPED_SUBRESOURCE bm;
            if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)g_cb, 0,
                                                 D3D11_MAP_WRITE_DISCARD, 0, &bm))) {
                memcpy(bm.pData, &br, sizeof(br));
                g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)g_cb, 0);
            }
            for (int k = 0; k < g_bridgeCount; ++k) {
                g_context->lpVtbl->IASetVertexBuffers(g_context, 0, 1, &g_bridges[k].vb, &bstride, &boff);
                g_context->lpVtbl->IASetIndexBuffer(g_context, g_bridges[k].ib, DXGI_FORMAT_R16_UINT, 0);
                g_context->lpVtbl->DrawIndexed(g_context, g_bridges[k].indexCount, 0, 0);
            }
        }

        // ---- character
        static int drawChar = -1;
        if (drawChar < 0) { const char* e = getenv("R1_NO_CHAR"); drawChar = e ? 0 : 1; }
        if (haveChar && drawChar && !solidsOnly && (g_snapshotValid || previewCharacter)) {
            const unsigned int clip = (unsigned int)(charState.clip ? 1 : 0);
            unsigned int frame;
            if (charState.frame >= 0) {
                frame = (unsigned int)charState.frame;
            } else {
                frame = (unsigned int)(frames % (g_animFrameCount ? g_animFrameCount : 1));
            }
            if (!uploadBonesFromShared())
                uploadBoneFrame(clip, frame);

            // Skin matrices include the sampled world root. Shift them to the same
            // interpolated root used for this frame's camera.
            CharacterConstants cc;
            ZeroMemory(&cc, sizeof(cc));
            cc.worldViewProjection = wvp;
            cc.normalMatrix = matIdentity();
            cc.anchorDelta[0] = root.x - charState.x;
            cc.anchorDelta[1] = root.y - charState.y;
            cc.anchorDelta[2] = root.z - charState.z;
            memcpy(cc.cameraOrigin, c.cameraOrigin, sizeof(cc.cameraOrigin));
            memcpy(cc.lightPosition, c.lightPosition, sizeof(cc.lightPosition));
            memcpy(cc.lightColor, c.lightColor, sizeof(cc.lightColor));
            memcpy(cc.groundAmbientColor, c.groundAmbientColor, sizeof(cc.groundAmbientColor));
            memcpy(cc.skyAmbientColor, c.skyAmbientColor, sizeof(cc.skyAmbientColor));
            cc.diffuseColor[0] = 1.0f; cc.diffuseColor[1] = 1.0f;
            cc.diffuseColor[2] = 1.0f; cc.diffuseColor[3] = 1.0f;
            memcpy(cc.fogParams, c.fogParams, sizeof(cc.fogParams));
            memcpy(cc.shadowParams, c.shadowParams, sizeof(cc.shadowParams));

            D3D11_MAPPED_SUBRESOURCE cm;
            if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)g_charCB, 0,
                                                 D3D11_MAP_WRITE_DISCARD, 0, &cm))) {
                memcpy(cm.pData, &cc, sizeof(cc));
                g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)g_charCB, 0);
            }

            static int asTerrain = -1;
            if (asTerrain < 0) asTerrain = getenv("R1_CHAR_AS_TERRAIN") ? 1 : 0;

            UINT cstride = CHAR_STRIDE, coff = 0;
            if (asTerrain) {
                // Draw the same vertex buffer with the terrain pipeline, which has no
                // skinning and no bone buffer. If the figure appears this way, the vertex
                // data and the placement matrix are fine and the fault is in the skinning
                // path; if it does not, the fault is in the data or the placement.
                g_context->lpVtbl->IASetInputLayout(g_context, g_layout);
                g_context->lpVtbl->IASetVertexBuffers(g_context, 0, 1, &g_charVB, &cstride, &coff);
                g_context->lpVtbl->IASetIndexBuffer(g_context, g_charIB, DXGI_FORMAT_R16_UINT, 0);
                g_context->lpVtbl->VSSetShader(g_context, g_vs, NULL, 0);
                g_context->lpVtbl->VSSetConstantBuffers(g_context, 0, 1, &g_cb);
                g_context->lpVtbl->PSSetShader(g_context, g_ps, NULL, 0);
                g_context->lpVtbl->PSSetConstantBuffers(g_context, 0, 1, &g_cb);
                g_context->lpVtbl->PSSetShaderResources(g_context, 0, 1, &g_charTexView);
                g_context->lpVtbl->PSSetSamplers(g_context, 0, 1, &g_charSampler);
            if (g_charBumpView) {
                g_context->lpVtbl->PSSetShaderResources(g_context, 2, 1, &g_charBumpView);
                g_context->lpVtbl->PSSetSamplers(g_context, 2, 1, &g_charBumpSampler);
            }
                g_context->lpVtbl->DrawIndexed(g_context, g_charIndexCount, 0, 0);
                goto afterCharDraw;
            }

            g_context->lpVtbl->IASetInputLayout(g_context, g_charLayout);
            g_context->lpVtbl->IASetVertexBuffers(g_context, 0, 1, &g_charVB, &cstride, &coff);
            g_context->lpVtbl->IASetIndexBuffer(g_context, g_charIB, DXGI_FORMAT_R16_UINT, 0);
            g_context->lpVtbl->VSSetShader(g_context, g_charVS, NULL, 0);
            g_context->lpVtbl->VSSetConstantBuffers(g_context, 0, 1, &g_charCB);
            g_context->lpVtbl->PSSetShader(g_context, g_charPS, NULL, 0);
            g_context->lpVtbl->PSSetConstantBuffers(g_context, 0, 1, &g_charCB);
            ID3D11ShaderResourceView* views[2] = { g_charTexView, g_boneSRV };
            g_context->lpVtbl->PSSetShaderResources(g_context, 0, 1, &views[0]);
            g_context->lpVtbl->VSSetShaderResources(g_context, 1, 1, &views[1]);
            g_context->lpVtbl->PSSetSamplers(g_context, 0, 1, &g_charSampler);
            static int reported = 0;
            if (!reported) {
                reported = 1;
                printf("char draw: vb=%p ib=%p il=%p vs=%p ps=%p cb=%p srv=%p bones=%p idx=%u\n",
                       (void*)g_charVB, (void*)g_charIB, (void*)g_charLayout,
                       (void*)g_charVS, (void*)g_charPS, (void*)g_charCB,
                       (void*)g_charTexView, (void*)g_boneSRV, g_charIndexCount);
                D3D11_BUFFER_DESC vbd;
                if (g_charVB) { g_charVB->lpVtbl->GetDesc(g_charVB, &vbd);
                    printf("  vb bytes=%u\n", vbd.ByteWidth); }
                D3D11_BUFFER_DESC ibd;
                if (g_charIB) { g_charIB->lpVtbl->GetDesc(g_charIB, &ibd);
                    printf("  ib bytes=%u\n", ibd.ByteWidth); }
            }
            g_context->lpVtbl->DrawIndexed(g_context, g_charIndexCount, 0, 0);
            static int drawn = 0;
            if (drawn < 3) { ++drawn; printf("  DrawIndexed issued, count=%u\n", g_charIndexCount); }
            afterCharDraw: ;
        }
#endif

        // Self check: every second, read the back buffer back and count pixels that differ
        // from the terrain only pass. With no window visible to screenshot, this is how the
        // renderer reports whether the figure is actually on screen and moving.
        // Off by default: this block reads the whole back buffer back to the CPU and walks
        // it pixel by pixel, which stalls the render loop for several milliseconds. During
        // that stall the driver keeps writing, so the camera resumes several frames behind
        // and jumps to catch up. That is the periodic terrain shift. It is kept behind an
        // environment variable because it is genuinely useful for verification, but it must
        // not run during normal play.
        static int selfCheckOn = -1;
        if (selfCheckOn < 0) selfCheckOn = getenv("R1_SELFCHECK") ? 1 : 0;
        if (selfCheckOn && haveChar && (frames % 60) == 59) {
            ID3D11Texture2D* back = NULL;
            if (SUCCEEDED(g_swapchain->lpVtbl->GetBuffer(g_swapchain, 0, &IID_ID3D11Texture2D, (void**)&back))) {
                D3D11_TEXTURE2D_DESC bd2;
                back->lpVtbl->GetDesc(back, &bd2);
                bd2.Usage = D3D11_USAGE_STAGING;
                bd2.BindFlags = 0;
                bd2.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
                bd2.MiscFlags = 0;
                ID3D11Texture2D* staging = NULL;
                if (SUCCEEDED(g_device->lpVtbl->CreateTexture2D(g_device, &bd2, NULL, &staging))) {
                    g_context->lpVtbl->CopyResource(g_context, (ID3D11Resource*)staging, (ID3D11Resource*)back);
                    D3D11_MAPPED_SUBRESOURCE mm;
                    if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)staging, 0,
                                                         D3D11_MAP_READ, 0, &mm))) {
                        // Compare against the previous sample instead of guessing at colours.
                        // A colour threshold cannot separate the figure from the slate floor:
                        // the texture contains plenty of pixels where red exceeds blue, which
                        // is why a warm pixel count sat at a constant 72880 covering the whole
                        // screen while the figure was moving. Only the difference between two
                        // samples can say what moved.
                        static unsigned char* prev = NULL;
                        const size_t need = (size_t)g_width * g_height * 4;
                        if (!prev) prev = (unsigned char*)calloc(1, need);
                        unsigned int changed = 0, total = 0;
                        unsigned int x0 = g_width, x1 = 0, y0 = g_height, y1 = 0;
                        for (unsigned int y = 0; y < g_height; y += 2) {
                            const unsigned char* row = (const unsigned char*)mm.pData + (size_t)y * mm.RowPitch;
                            unsigned char* prow = prev + (size_t)y * g_width * 4;
                            for (unsigned int x = 0; x < g_width; x += 2) {
                                const unsigned char b = row[x * 4 + 0];
                                const unsigned char g2 = row[x * 4 + 1];
                                const unsigned char r = row[x * 4 + 2];
                                ++total;
                                const int d = abs((int)r - prow[x * 4 + 2]) + abs((int)g2 - prow[x * 4 + 1]) + abs((int)b - prow[x * 4 + 0]);
                                if (d > 24) {
                                    ++changed;
                                    if (x < x0) x0 = x;
                                    if (x > x1) x1 = x;
                                    if (y < y0) y0 = y;
                                    if (y > y1) y1 = y;
                                }
                                prow[x * 4 + 0] = b; prow[x * 4 + 1] = g2; prow[x * 4 + 2] = r;
                            }
                        }
                        const unsigned int warm = changed;
                        g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)staging, 0);
                        char buf2[200];
                        if (warm > 50) {
                            snprintf(buf2, sizeof(buf2),
                                     "moved %u px  bbox x[%u,%u] y[%u,%u]  state (%.1f,%.1f) h=%.2f f=%d",
                                     warm, x0, x1, y0, y1,
                                     charState.x, charState.z, charState.heading,
                                     charState.frame);
                        } else {
                            snprintf(buf2, sizeof(buf2), "nothing moved (%u px)", warm);
                        }
                        printf("%s\n", buf2);
                        fflush(stdout);
                    }
                    staging->lpVtbl->Release(staging);
                }
                back->lpVtbl->Release(back);
            }
        }

#ifdef MING_WORLD
        if (!(capturing && getenv("MING_DETAIL"))) drawPanel();
        if (!frames) printf("startup first draw %llu ms\n", GetTickCount64()-launchTime);
        if (capturing && landBuffer && panelView && titleView) {
            g_dumpRequest=1;
            if(poseCount && !measureFabric())return 1;
            if(!poseCount || ++poseIndex>=poseCount)g_running=0;
        }
#endif
        // F12 dumps one frame to disk so the picture can be inspected offline.
        //
        // Screenshots taken from outside are not reliable here: a full screen flip model
        // swapchain is not captured by an ordinary desktop grab, and an earlier round of
        // analysis ended up measuring a browser window instead of this one. Reading the back
        // buffer on demand, once per keypress, avoids both that and the frame stall that a
        // periodic readback caused.
        if (g_dumpRequest) {
            g_dumpRequest = 0;
            ID3D11Texture2D* back = NULL;
            if (SUCCEEDED(g_swapchain->lpVtbl->GetBuffer(g_swapchain, 0, &IID_ID3D11Texture2D, (void**)&back))) {
                D3D11_TEXTURE2D_DESC dd2; back->lpVtbl->GetDesc(back, &dd2);
                dd2.Usage = D3D11_USAGE_STAGING; dd2.BindFlags = 0;
                dd2.CPUAccessFlags = D3D11_CPU_ACCESS_READ; dd2.MiscFlags = 0;
                ID3D11Texture2D* stg = NULL;
                if (SUCCEEDED(g_device->lpVtbl->CreateTexture2D(g_device, &dd2, NULL, &stg))) {
                    g_context->lpVtbl->CopyResource(g_context, (ID3D11Resource*)stg, (ID3D11Resource*)back);
                    D3D11_MAPPED_SUBRESOURCE dmap;
                    if (SUCCEEDED(g_context->lpVtbl->Map(g_context, (ID3D11Resource*)stg, 0, D3D11_MAP_READ, 0, &dmap))) {
#ifdef MING_WORLD
                        if(poseCount) {
                            FILE *movie=fopen("ming/preview/motion.bgra",poseIndex==1?"wb":"ab");
                            if(!movie)return 1;
                            for (UINT y=0;y<dd2.Height;y++)
                                fwrite((const BYTE*)dmap.pData+y*dmap.RowPitch,4,dd2.Width,movie);
                            fclose(movie);
                        } else
#endif
                        {
#ifdef MING_WORLD
                        FILE* df = fopen(capturing?"ming/preview/capture.bin":"ming_frame.bin", "wb");
#else
                        FILE* df = fopen("frame_dump.bin", "wb");
#endif
                        if (df) {
                            unsigned int dw = (unsigned int)g_width, dh = (unsigned int)g_height;
                            fwrite(&dw, 4, 1, df); fwrite(&dh, 4, 1, df);
                            for (unsigned int yy = 0; yy < dh; ++yy) {
                                const unsigned char* row = (const unsigned char*)dmap.pData + (size_t)yy * dmap.RowPitch;
                                for (unsigned int xx = 0; xx < dw; ++xx) {
                                    const unsigned char b4 = row[xx*4+0], g4 = row[xx*4+1], r4 = row[xx*4+2];
                                    fputc(r4, df); fputc(g4, df); fputc(b4, df);
                                }
                            }
                            fclose(df);
                            printf("frame_dump.bin written\n");
                            fflush(stdout);
                        }
                        }
                        g_context->lpVtbl->Unmap(g_context, (ID3D11Resource*)stg, 0);
                    }
                    stg->lpVtbl->Release(stg);
                }
                back->lpVtbl->Release(back);
            }
        }

        {
            static int dbg = -1;
            if (dbg < 0) dbg = getenv("R1_CAMDBG") ? 1 : 0;
            if (dbg && (frames % 60) == 0) {
                FILE* d = fopen("camdebug.log", "a");
                if (d) {
                    fprintf(d, "frame=%d cam=(%.3f,%.3f) eye=(%.3f,%.3f,%.3f) char=(%.3f,%.3f) dist=%.2f\n",
                            frames, camX, camZ, eyeX, eyeY, eyeZ,
                            charState.x, charState.z, g_camDistance);
                    fclose(d);
                }
            }
        }
        QueryPerformanceCounter(&_t2);
        // Present policy.
        //
        // Two settings decide the sync interval, and they follow the two plans that were asked
        // for:
        //
        //   vertical sync on  (plan B): sync interval 1, Present paces the loop at the refresh
        //                              rate, and a frame cap above the refresh rate cannot be
        //                              reached, which is expected.
        //   vertical sync off (plan A): sync interval 0 plus a frame cap applied by the loop, so
        //                              30 / 60 / 120 / uncapped all mean what they say.
        //
        // One more rule is needed and it is not optional: when the window is not the foreground
        // window the platform stops honouring the interval-1 wait and parks the call for three
        // seconds. The diagnostic run recorded exactly that, with the window still visible and
        // still topmost:
        //
        //   [present-slow] 3004.8ms hr=SUCCESS fg=other iconic=0 visible=1 topmost=1
        //
        // So a non foreground window always presents with interval 0, whatever the settings say.
        // That keeps the loop and the game logic running while the user is in another window,
        // without grabbing focus, which is the behaviour the shipped engine gets from presenting
        // conditionally and doing its work before the present.
        const BOOL isFg = (GetForegroundWindow() == hwnd);
        const UINT syncInterval = (g_vsyncOn && isFg) ? 1u : 0u;
        HRESULT presentHr = g_swapchain->lpVtbl->Present(g_swapchain, syncInterval, 0);
        QueryPerformanceCounter(&_t3);
        // Diagnose a slow present instead of guessing at its cause.
        //
        // A present that takes longer than 100ms is logged with the state that could explain it:
        // whether the window is the foreground window, whether it is iconic, whether it is
        // visible, whether it is still topmost, the present's own return code, and how many
        // other processes hold a D3D device. Set R1_PRESENTDIAG to enable.
        {
            static LARGE_INTEGER dfreq = {0};
            static int diag = -1;
            if (diag < 0) { QueryPerformanceFrequency(&dfreq); diag = getenv("R1_PRESENTDIAG") ? 1 : 0; }
            const double ms = (double)(_t3.QuadPart - _t2.QuadPart) * 1000.0 / (double)dfreq.QuadPart;
            if (diag && ms > 100.0) {
                const HWND fg = GetForegroundWindow();
                RECT rc; GetWindowRect(hwnd, &rc);
                const BOOL iconic  = IsIconic(hwnd);
                const BOOL visible = IsWindowVisible(hwnd);
                const LONG exStyle = GetWindowLongA(hwnd, GWL_EXSTYLE);
                printf("[present-slow] %.1fms hr=0x%08lx fg=%s iconic=%d visible=%d topmost=%d rect=%ld,%ld,%ld,%ld frame=%u\n",
                       ms, (unsigned long)presentHr,
                       (fg == hwnd) ? "self" : "other",
                       (int)iconic, (int)visible,
                       (exStyle & WS_EX_TOPMOST) ? 1 : 0,
                       (long)rc.left, (long)rc.top, (long)rc.right, (long)rc.bottom,
                       (unsigned)frames);
                fflush(stdout);
            }
        }
        {
            static LARGE_INTEGER freq = {0};
            static int tm = -1;
            if (tm < 0) { QueryPerformanceFrequency(&freq); tm = getenv("R1_TIMING") ? 1 : 0; }
            // Every 5 frames, not 60: when the loop is running at 0.3 fps a 60 frame interval
            // is three minutes, so the instrument was silent exactly when it was needed.
            if (tm && (frames % 5) == 0 && freq.QuadPart) {
                const double toMs = 1000.0 / (double)freq.QuadPart;
                printf("[timing] read=%.2fms draw=%.2fms present=%.2fms\n",
                       (double)(_t1.QuadPart - _t0.QuadPart) * toMs,
                       (double)(_t2.QuadPart - _t1.QuadPart) * toMs,
                       (double)(_t3.QuadPart - _t2.QuadPart) * toMs);
                // stdout is fully buffered when it is a pipe, so at 0.3 fps nothing reached the
                // reader: a few lines do not fill the 4 KB buffer. Flushing makes the instrument
                // usable exactly when the loop is slow.
                fflush(stdout);
            }
        }

        // Apply the frame cap when the loop has to pace itself.
        //
        // With vertical sync on and the window in front, Present already paces the loop, so this
        // only has work to do when the sync interval is 0. When a cap is set, sleep just long
        // enough to reach the target interval; measure against the loop's own start so the
        // sleep accounts for the frame time already spent.
        if (syncInterval == 0 && g_fpsLimit > 0) {
            // Accumulated pacing.
            //
            // Each frame records when it should start, not how long to sleep. Sleeping for the
            // remainder every frame loses the part of the interval that the sleep itself
            // overshoots, and the error compounds in whichever direction the timer resolution
            // rounds, which is why 120 was delivering 130. Carrying a deadline forward absorbs
            // both the overshoot and the undershoot: the average lands on the requested rate even
            // though individual frames are a millisecond off.
            static LARGE_INTEGER pfreq = {0};
            static LARGE_INTEGER pdeadline = {0};
            if (!pfreq.QuadPart) {
                QueryPerformanceFrequency(&pfreq);
                QueryPerformanceCounter(&pdeadline);
            }
            const LONGLONG step = (LONGLONG)((double)pfreq.QuadPart / (double)g_fpsLimit);
            LARGE_INTEGER now;
            QueryPerformanceCounter(&now);
            // Wait until the slot for this frame arrives.
            while (now.QuadPart < pdeadline.QuadPart) {
                const LONGLONG left = pdeadline.QuadPart - now.QuadPart;
                const double msLeft = (double)left * 1000.0 / (double)pfreq.QuadPart;
                if (msLeft > 2.0) Sleep((DWORD)(msLeft - 1.0));
                else Sleep(0);
                QueryPerformanceCounter(&now);
            }
            // Advance by one slot; if the frame overran by more than a slot, resynchronise so the
            // loop does not try to catch up with a burst of frames.
            pdeadline.QuadPart += step;
            if (now.QuadPart - pdeadline.QuadPart > step * 2) pdeadline = now;
        }

        ++frames;
        QueryPerformanceCounter(&t1);
        const double el = (double)(t1.QuadPart - t0.QuadPart) / (double)freq.QuadPart;
        if (el >= 1.0) {
            char buf[160];
            snprintf(buf, sizeof(buf), "Grim Dawn R1 - D3D11 terrain  %.1f fps  %dx%d",
                     frames / el, g_width, g_height);
            SetWindowTextA(hwnd, buf);
            // No foreground grabbing here.
            //
            // An earlier revision called SetForegroundWindow when frames stopped arriving. That
            // fights the user: they switch to another window and this program pulls focus back
            // once a second. The window is topmost already, so it is not occluded in the normal
            // case, and the stall is diagnosed rather than papered over.
            // The title bar already reports this. Printing it every second as well is what made
            // the whole loop crawl: when the process is started in a way that leaves stdout with
            // no reader, printf blocks once the console buffer fills, and the render loop waits
            // on it. Measured: 0.3 fps with stdout attached and unread, 60.0 fps with stdout
            // redirected to a file or detached. Set R1_FPSLOG to get the line back.
            frames = 0;
            QueryPerformanceCounter(&t0);
        }
    }

    if (rs) rs->lpVtbl->Release(rs);
    if (g_sampler) g_sampler->lpVtbl->Release(g_sampler);
    if (g_bumpSampler) g_bumpSampler->lpVtbl->Release(g_bumpSampler);
    for (int k = 0; k < BRIDGE_COUNT; ++k) {
        if (g_bridges[k].vb) g_bridges[k].vb->lpVtbl->Release(g_bridges[k].vb);
        if (g_bridges[k].ib) g_bridges[k].ib->lpVtbl->Release(g_bridges[k].ib);
    }
    if (g_bridgeSampler) g_bridgeSampler->lpVtbl->Release(g_bridgeSampler);
    if (g_bridgeView) g_bridgeView->lpVtbl->Release(g_bridgeView);
    if (g_charBumpSampler) g_charBumpSampler->lpVtbl->Release(g_charBumpSampler);
    if (g_charBumpView) g_charBumpView->lpVtbl->Release(g_charBumpView);
#ifdef MING_WORLD
    releaseMing();
    if (g_charVB) g_charVB->lpVtbl->Release(g_charVB);
    if (g_charIB) g_charIB->lpVtbl->Release(g_charIB);
    if (g_charVS) g_charVS->lpVtbl->Release(g_charVS);
    if (g_charPS) g_charPS->lpVtbl->Release(g_charPS);
    if (g_charLayout) g_charLayout->lpVtbl->Release(g_charLayout);
    if (g_boneSRV) g_boneSRV->lpVtbl->Release(g_boneSRV);
    if (g_boneBuf) g_boneBuf->lpVtbl->Release(g_boneBuf);
#endif
    if (g_bumpView) g_bumpView->lpVtbl->Release(g_bumpView);
    if (g_texView) g_texView->lpVtbl->Release(g_texView);
    if (g_tex) g_tex->lpVtbl->Release(g_tex);
    if (g_cb) g_cb->lpVtbl->Release(g_cb);
    if (g_ib) g_ib->lpVtbl->Release(g_ib);
    if (g_vb) g_vb->lpVtbl->Release(g_vb);
    if (g_layout) g_layout->lpVtbl->Release(g_layout);
    if (g_ps) g_ps->lpVtbl->Release(g_ps);
    if (g_vs) g_vs->lpVtbl->Release(g_vs);
    if (g_dsv) g_dsv->lpVtbl->Release(g_dsv);
    if (g_depthTex) g_depthTex->lpVtbl->Release(g_depthTex);
    if (g_rtv) g_rtv->lpVtbl->Release(g_rtv);
    if (g_swapchain) g_swapchain->lpVtbl->Release(g_swapchain);
    if (g_context) g_context->lpVtbl->Release(g_context);
    if (g_device) g_device->lpVtbl->Release(g_device);
    printf("teardown ok\n");
    return runResult;
}
