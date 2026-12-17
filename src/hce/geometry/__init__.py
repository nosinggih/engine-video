"""Procedural geometry primitives and mesh data utilities."""

from hce.geometry.mesh import (
    Float32Array,
    MeshData,
    UInt32Array,
    compute_smooth_normals,
    convert_to_flat_shaded,
    merge_meshes,
    transform_mesh,
)
from hce.geometry.modeling import (
    bevel_box,
    extrude_polygon,
    lathe_profile,
    loft_profiles,
)
from hce.geometry.primitives import (
    create_cone,
    create_cube,
    create_custom_mesh,
    create_cylinder,
    create_plane,
    create_procedural_surface,
    create_sphere,
)

__all__ = [
    "Float32Array",
    "MeshData",
    "UInt32Array",
    "bevel_box",
    "compute_smooth_normals",
    "convert_to_flat_shaded",
    "create_cone",
    "create_cube",
    "create_custom_mesh",
    "create_cylinder",
    "create_plane",
    "create_procedural_surface",
    "create_sphere",
    "extrude_polygon",
    "lathe_profile",
    "loft_profiles",
    "merge_meshes",
    "transform_mesh",
]
