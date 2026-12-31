"""The isolated terrain worker imports only geometry and the Recast text writer."""
from pathlib import Path

from .crossings import milestones
from .scene import Patch, town_mesh
from .world import PLACES
from r1_detour_paths import write_triangles


def warm():
    # Expensive, read-only route and marker indexes are reused for the session.
    milestones()
    # The first few streamed plates still overlap the entire capital. Build
    # its reusable model while the player is in the baked starting plate.
    town_mesh(PLACES['京师'])


def stage(folder,x,z):
    patch=Patch(x,z)
    patch.stage(folder)
    write_triangles(Path(folder)/'r1_detour_cells.txt',patch.nav)
    # Both clients now have staged input on disk. Return just the driver's
    # collision, height and locality data through the executor.
    del patch.nav,patch.pick,patch.mesh
    return patch
