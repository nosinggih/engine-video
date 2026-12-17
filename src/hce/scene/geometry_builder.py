"""Dispatches declarative GeometrySpec models to procedural MeshData generators."""

from __future__ import annotations

import math

from hce.core.errors import GeometryError
from hce.geometry.mesh import MeshData
from hce.geometry.primitives import (
    create_cone,
    create_cube,
    create_custom_mesh,
    create_cylinder,
    create_plane,
    create_procedural_surface,
    create_sphere,
)
from hce.hybrid2d.geometry2d import create_image_plane, create_stroke_3d_mesh
from hce.scene.schema import (
    ConeGeometry,
    CubeGeometry,
    CustomMeshGeometry,
    CylinderGeometry,
    GeometrySpec,
    ImagePlaneGeometry,
    PlaneGeometry,
    ProceduralWaveGeometry,
    SphereGeometry,
    SpriteGeometry,
    Stroke3DGeometry,
)


def build_mesh_from_spec(spec: GeometrySpec) -> MeshData:
    """Convert any declarative GeometrySpec into a validated MeshData."""
    if isinstance(spec, CubeGeometry):
        return create_cube(width=spec.width, height=spec.height, depth=spec.depth)
    if isinstance(spec, SphereGeometry):
        return create_sphere(
            radius=spec.radius,
            segments=spec.segments,
            rings=spec.rings,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, PlaneGeometry):
        return create_plane(
            width=spec.width,
            depth=spec.depth,
            subdivisions_x=spec.subdivisions_x,
            subdivisions_z=spec.subdivisions_z,
        )
    if isinstance(spec, CylinderGeometry):
        return create_cylinder(
            radius_top=spec.radius_top,
            radius_bottom=spec.radius_bottom,
            height=spec.height,
            segments=spec.segments,
            capped=spec.capped,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, ConeGeometry):
        return create_cone(
            radius=spec.radius,
            height=spec.height,
            segments=spec.segments,
            capped=spec.capped,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, CustomMeshGeometry):
        return create_custom_mesh(
            vertices=spec.vertices,
            indices=spec.indices,
            normals=spec.normals,
            uvs=spec.uvs,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, ProceduralWaveGeometry):
        amp = spec.amplitude
        freq = spec.frequency
        phase = spec.phase

        def _wave(x: float, z: float) -> float:
            return amp * math.sin(x * freq + phase) * math.cos(z * freq + phase)

        return create_procedural_surface(
            width=spec.width,
            depth=spec.depth,
            subdivisions_x=spec.subdivisions_x,
            subdivisions_z=spec.subdivisions_z,
            height_fn=_wave,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, (ImagePlaneGeometry, SpriteGeometry)):
        return create_image_plane(width=spec.width, height=spec.height)
    if isinstance(spec, Stroke3DGeometry):
        return create_stroke_3d_mesh(
            points=spec.points,
            width=spec.width,
            closed=spec.closed,
            radial_segments=spec.radial_segments,
        )
    raise GeometryError(f"Unsupported geometry spec: {spec!r}")
