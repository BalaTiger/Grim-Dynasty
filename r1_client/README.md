# R1 client: D3D11 reconstruction of the original movement and camera

This is the R1 milestone reconstruction: the shipped game's mouse navigation, camera and
character rendering, rebuilt against the original binaries rather than reimplemented from
scratch. It is the code that used to live under `.tooling/`, which is gitignored, so none of
it was visible to version control. It lives here now so changes can be reviewed and rolled
back like any other source.

## What each file is

| File | Role | Origin |
| --- | --- | --- |
| `d3d_terrain.c` | The renderer. Win32 window, D3D11 device and swapchain, terrain draw, GPU skinned character draw, mouse input, camera follow. | Written for this project |
| `terrain.hlsl` | Terrain shader pair. Samples the shipped slate texture, hemispheric ambient plus one directional lobe. | Written for this project |
| `character.hlsl` | Character shader pair with four influence GPU skinning from a `StructuredBuffer` of bone matrices. | Written for this project |
| `r1kernels.zig` | Zig rasteriser and skinning kernels, kept from the earlier CPU path. Superseded by the D3D11 renderer but still compiled and used for reference measurements. | Written for this project |
| `drive-d3d.py` | The driver. Owns the route, the animation clock and the click goal, and publishes character state plus baked bone matrices through shared memory. | Written for this project |
| `r1_navmesh.py` | Walkable cell grid, obstacle carving, A* and string pulling. Fallback only; Detour is the real path. | Earlier phases |
| `r1_detour_paths.py` | Thin wrapper that queries the Recast/Detour CLI built from the shipped Recast source. | Earlier phases |
| `r1_anm.py` | Reader for the shipped `.anm` animation clips. | Earlier phases |
| `export-character.py` | Exports the character mesh, bone chain and per frame skin matrices for GPU skinning. | Written for this project |
| `export-cliff.py` | Exports a shipped cliff mesh to a format the renderer can load. | Written for this project |

## What is recovered from the original, and what is mine

Recovered from the shipped binaries and data, with evidence under `docs/reverse-client/`:

- the textures, from `rock_slateMossy01A_dif.tex` and `hero02-fixed.dds`
- the projection convention, from `Camera::Project 0x180044c20`: vertical FOV, horizontal
  derived from the aspect ratio
- the camera distance range and default, from `ingameui/hud.tpl`: 10, 40 and 50 units, with
  pitch 30, 40 and 50 degrees
- the zoom behaviour, from `GameCamera::Zoom 0x1802befb0` and `SetZoom 0x1802bf3d0`
- the 8.0 unit cell spacing, the run speed of 9.5406 units per second, and the 0.025 unit
  drag dead zone

Written for this project, and not the shipped rendering mechanism:

- the renderer itself. The original draws through `Direct3DDevice11`, a real D3D11 renderer
  reached through `Direct3D.dll`'s `CreateRenderDevice`. This file is a separate
  implementation of the same job, not a copy of the engine's pipeline
- the lighting expression and its coefficients, the flat ground plane, the texture tile size
- the camera is rigid: it sits on the figure every frame with no smoothing lag

## Matrix convention, which cost several rounds to get right

Everything here is column vector: a vertex is transformed as `M * v`, translation lives in
the last column, and HLSL's default matrix layout already matches that. Consequences:

- `char_anim.bin` stores skin matrices in that layout and must be passed through **without**
  transposing. Transposing made the shader transpose a second time, which inverted the
  rotation and flung vertices outward along the bone axes: the figure looked like tentacles.
- composition is `placement * skin`, because the skin is applied first and the placement
  second.
- the Y rotation that aims the figure is `[[cos,0,sin],[0,1,0],[-sin,0,cos]]`. The opposite
  sign sends the local forward axis to `(-sin, cos)` and makes the figure run backwards.

## Building

The Windows SDK is not needed. Zig ships a MinGW-w64 header set that includes `d3d11.h`.

```sh
zig cc -O2 -o d3d_terrain.exe d3d_terrain.c -ld3d11 -ldxgi -luser32 -lgdi32
zig build-lib r1kernels.zig -dynamic -O ReleaseFast -femit-bin=r1kernels.dll
```

## Running

Two processes, because the navigation and animation logic stays in Python where it was
verified, and the renderer stays free of game rules.

```sh
python drive-d3d.py      # owns route, animation clock, click goal
./d3d_terrain.exe        # renders, reads state, receives clicks
```

Input: left click to walk, hold and drag to steer, wheel to zoom, F11 full screen, F12 dumps
one frame to `frame_dump.bin` for offline inspection, Alt+F4 to quit.

## Assets

`assets/` is gitignored. Regenerate it with the export scripts above; they read the shipped
game files and write the binary dumps this renderer loads.
