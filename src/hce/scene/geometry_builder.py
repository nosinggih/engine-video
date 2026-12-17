"""Dispatches declarative GeometrySpec models to procedural & asset MeshData generators."""

from __future__ import annotations

import math
from pathlib import Path

from hce.core.errors import GeometryError
from hce.geometry.mesh import MeshData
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
from hce.hybrid2d.geometry2d import create_image_plane, create_stroke_3d_mesh
from hce.scene.schema import (
    AssetMeshGeometry,
    BevelBoxGeometry,
    ConeGeometry,
    CubeGeometry,
    CustomMeshGeometry,
    CylinderGeometry,
    ExtrudeGeometry,
    GeometrySpec,
    ImagePlaneGeometry,
    LatheGeometry,
    LoftGeometry,
    PlaneGeometry,
    ProceduralWaveGeometry,
    SphereGeometry,
    SpriteGeometry,
    Stroke3DGeometry,
)

# Cache parsed/normalized external meshes keyed by file path, mtime, and normalization parameters
_ASSET_MESH_CACHE: dict[
    tuple[str, int, str, float, float | None, str, bool],
    MeshData,
] = {}


def _resolve_asset_mesh(spec: AssetMeshGeometry, base_dir: Path | None = None) -> MeshData:
    from hce.assets.importer import load_mesh_file
    from hce.assets.registry import AssetRegistry

    resolved_path: Path
    if spec.asset_id is not None:
        if spec.assets_root is not None:
            root = Path(spec.assets_root)
            if not root.is_absolute() and base_dir is not None:
                root = (base_dir / root).resolve()
        else:
            root = (
                (base_dir / "assets").resolve()
                if base_dir is not None
                else Path("assets").resolve()
            )
        registry = AssetRegistry(root)
        _meta, resolved_path = registry.resolve(spec.asset_id)
    elif spec.mesh_path is not None:
        p = Path(spec.mesh_path)
        if not p.is_absolute() and base_dir is not None:
            cand = (base_dir / p).resolve()
            resolved_path = cand if cand.exists() else p.resolve()
        else:
            resolved_path = p.resolve()
    else:
        raise GeometryError("AssetMeshGeometry requires either asset_id or mesh_path")

    if not resolved_path.exists():
        raise GeometryError(f"Asset mesh file not found: {resolved_path}")

    mtime_ns = resolved_path.stat().st_mtime_ns
    cache_key = (
        str(resolved_path),
        mtime_ns,
        spec.up_axis,
        spec.scale_factor,
        spec.target_height_m,
        spec.pivot,
        spec.flat_shaded,
    )
    cached = _ASSET_MESH_CACHE.get(cache_key)
    if cached is not None:
        return cached

    info = load_mesh_file(
        resolved_path,
        up_axis=spec.up_axis,
        scale_factor=spec.scale_factor,
        target_height_m=spec.target_height_m,
        pivot=spec.pivot,
        flat_shaded=spec.flat_shaded,
    )
    _ASSET_MESH_CACHE[cache_key] = info.mesh
    return info.mesh


def build_mesh_from_spec(spec: GeometrySpec, *, base_dir: Path | None = None) -> MeshData:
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
    if isinstance(spec, ExtrudeGeometry):
        return extrude_polygon(
            points_2d=spec.points_2d,
            depth=spec.depth,
            cap_top=spec.cap_top,
            cap_bottom=spec.cap_bottom,
            bevel_width=spec.bevel_width,
            bevel_segments=spec.bevel_segments,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, BevelBoxGeometry):
        return bevel_box(
            width=spec.width,
            height=spec.height,
            depth=spec.depth,
            bevel_radius=spec.bevel_radius,
            segments=spec.segments,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, LatheGeometry):
        return lathe_profile(
            profile_ry=spec.profile_ry,
            segments=spec.segments,
            angle_deg=spec.angle_deg,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, LoftGeometry):
        return loft_profiles(
            profiles_3d=spec.profiles_3d,
            closed_ring=spec.closed_ring,
            closed_loft=spec.closed_loft,
            cap_ends=spec.cap_ends,
            flat_shaded=spec.flat_shaded,
        )
    if isinstance(spec, AssetMeshGeometry):
        return _resolve_asset_mesh(spec, base_dir=base_dir)
    raise GeometryError(f"Unsupported geometry spec: {spec!r}")
