"""Procedural 3D geometry primitives and mesh builders.

All primitives are centered at the local origin (0, 0, 0) with outward-facing
counter-clockwise (CCW) triangle winding, unit normals, and clean UVs.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import numpy as np

from hce.core.errors import GeometryError
from hce.geometry.mesh import MeshData, compute_smooth_normals, convert_to_flat_shaded


def create_cube(width: float = 1.0, height: float = 1.0, depth: float = 1.0) -> MeshData:
    """Create a 24-vertex box with crisp per-face normals and UVs."""
    if width <= 0.0 or height <= 0.0 or depth <= 0.0:
        raise GeometryError("Cube dimensions (width, height, depth) must be positive")

    hx, hy, hz = width * 0.5, height * 0.5, depth * 0.5

    # 6 faces, 4 vertices each (CCW looking from outside)
    faces = [
        # +Z front
        ([(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], (0.0, 0.0, 1.0)),
        # -Z back
        ([(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)], (0.0, 0.0, -1.0)),
        # +X right
        ([(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)], (1.0, 0.0, 0.0)),
        # -X left
        ([(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)], (-1.0, 0.0, 0.0)),
        # +Y top
        ([(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)], (0.0, 1.0, 0.0)),
        # -Y bottom
        ([(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)], (0.0, -1.0, 0.0)),
    ]

    positions: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    indices: list[tuple[int, int, int]] = []

    face_uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for face_idx, (verts, normal) in enumerate(faces):
        base = face_idx * 4
        positions.extend(verts)
        normals.extend([normal] * 4)
        uvs.extend(face_uvs)
        indices.append((base, base + 1, base + 2))
        indices.append((base, base + 2, base + 3))

    return MeshData(
        positions=np.array(positions, dtype=np.float32),
        normals=np.array(normals, dtype=np.float32),
        uvs=np.array(uvs, dtype=np.float32),
        indices=np.array(indices, dtype=np.uint32),
    )


def create_plane(
    width: float = 1.0,
    depth: float = 1.0,
    subdivisions_x: int = 1,
    subdivisions_z: int = 1,
) -> MeshData:
    """Create a horizontal XZ plane facing +Y, centered at the origin."""
    if width <= 0.0 or depth <= 0.0:
        raise GeometryError("Plane width and depth must be positive")
    if subdivisions_x < 1 or subdivisions_z < 1:
        raise GeometryError("Plane subdivisions must be >= 1")

    cols = subdivisions_x + 1
    rows = subdivisions_z + 1

    xs = np.linspace(-width * 0.5, width * 0.5, cols, dtype=np.float32)
    zs = np.linspace(-depth * 0.5, depth * 0.5, rows, dtype=np.float32)
    us = np.linspace(0.0, 1.0, cols, dtype=np.float32)
    vs = np.linspace(0.0, 1.0, rows, dtype=np.float32)

    grid_x, grid_z = np.meshgrid(xs, zs)
    grid_u, grid_v = np.meshgrid(us, vs)

    positions = np.stack(
        [grid_x.ravel(), np.zeros(cols * rows, dtype=np.float32), grid_z.ravel()],
        axis=1,
    )
    normals = np.tile(np.array([0.0, 1.0, 0.0], dtype=np.float32), (cols * rows, 1))
    uvs = np.stack([grid_u.ravel(), grid_v.ravel()], axis=1)

    indices: list[tuple[int, int, int]] = []
    for rz in range(subdivisions_z):
        for cx in range(subdivisions_x):
            i0 = rz * cols + cx
            i1 = i0 + 1
            i2 = (rz + 1) * cols + cx
            i3 = i2 + 1
            # CCW when viewed from +Y (looking down towards -Y)
            indices.append((i0, i2, i1))
            indices.append((i1, i2, i3))

    return MeshData(
        positions=positions,
        normals=normals,
        uvs=uvs,
        indices=np.array(indices, dtype=np.uint32),
    )


def create_sphere(
    radius: float = 0.5,
    segments: int = 24,
    rings: int = 16,
    *,
    flat_shaded: bool = False,
) -> MeshData:
    """Create a UV sphere centered at the origin."""
    if radius <= 0.0:
        raise GeometryError("Sphere radius must be positive")
    if segments < 3 or rings < 2:
        raise GeometryError("Sphere requires segments >= 3 and rings >= 2")

    positions: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    indices: list[tuple[int, int, int]] = []

    stride = segments + 1
    for r in range(rings + 1):
        v = r / rings
        phi = v * math.pi  # 0 (+Y pole) -> pi (-Y pole)
        sin_phi = math.sin(phi)
        cos_phi = math.cos(phi)

        for s in range(segments + 1):
            u = s / segments
            theta = u * 2.0 * math.pi
            nx = sin_phi * math.cos(theta)
            ny = cos_phi
            nz = sin_phi * math.sin(theta)
            positions.append((radius * nx, radius * ny, radius * nz))
            normals.append((nx, ny, nz))
            uvs.append((u, 1.0 - v))

    for r in range(rings):
        for s in range(segments):
            i0 = r * stride + s
            i1 = i0 + 1
            i2 = (r + 1) * stride + s
            i3 = i2 + 1
            if r != 0:
                indices.append((i0, i1, i2))
            if r != rings - 1:
                indices.append((i1, i3, i2))

    mesh = MeshData(
        positions=np.array(positions, dtype=np.float32),
        normals=np.array(normals, dtype=np.float32),
        uvs=np.array(uvs, dtype=np.float32),
        indices=np.array(indices, dtype=np.uint32),
    )
    return convert_to_flat_shaded(mesh) if flat_shaded else mesh


def create_cylinder(
    radius_top: float = 0.5,
    radius_bottom: float = 0.5,
    height: float = 1.0,
    segments: int = 24,
    *,
    capped: bool = True,
    flat_shaded: bool = False,
) -> MeshData:
    """Create a vertical cylinder or frustum along the Y axis, centered at origin."""
    if height <= 0.0:
        raise GeometryError("Cylinder height must be positive")
    if radius_top < 0.0 or radius_bottom < 0.0 or (radius_top == 0.0 and radius_bottom == 0.0):
        raise GeometryError("Cylinder radii must be non-negative and not both zero")
    if segments < 3:
        raise GeometryError("Cylinder requires segments >= 3")

    half_h = height * 0.5
    slope_y = (radius_bottom - radius_top) / height

    positions: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    indices: list[tuple[int, int, int]] = []

    # Side ring vertices (top row then bottom row)
    for s in range(segments + 1):
        u = s / segments
        theta = u * 2.0 * math.pi
        ct, st = math.cos(theta), math.sin(theta)
        n_len = math.hypot(1.0, slope_y)
        nx, ny, nz = ct / n_len, slope_y / n_len, st / n_len

        # Top vertex
        positions.append((radius_top * ct, half_h, radius_top * st))
        normals.append((nx, ny, nz))
        uvs.append((u, 1.0))

        # Bottom vertex
        positions.append((radius_bottom * ct, -half_h, radius_bottom * st))
        normals.append((nx, ny, nz))
        uvs.append((u, 0.0))

    for s in range(segments):
        t0 = s * 2
        b0 = t0 + 1
        t1 = t0 + 2
        b1 = t0 + 3
        if radius_top > 0.0:
            indices.append((t0, t1, b0))
        if radius_bottom > 0.0:
            indices.append((t1, b1, b0))

    if capped and radius_top > 0.0:
        center_idx = len(positions)
        positions.append((0.0, half_h, 0.0))
        normals.append((0.0, 1.0, 0.0))
        uvs.append((0.5, 0.5))
        ring_start = len(positions)
        for s in range(segments + 1):
            theta = (s / segments) * 2.0 * math.pi
            ct, st = math.cos(theta), math.sin(theta)
            positions.append((radius_top * ct, half_h, radius_top * st))
            normals.append((0.0, 1.0, 0.0))
            uvs.append((0.5 + 0.5 * ct, 0.5 + 0.5 * st))
        for s in range(segments):
            indices.append((center_idx, ring_start + s + 1, ring_start + s))

    if capped and radius_bottom > 0.0:
        center_idx = len(positions)
        positions.append((0.0, -half_h, 0.0))
        normals.append((0.0, -1.0, 0.0))
        uvs.append((0.5, 0.5))
        ring_start = len(positions)
        for s in range(segments + 1):
            theta = (s / segments) * 2.0 * math.pi
            ct, st = math.cos(theta), math.sin(theta)
            positions.append((radius_bottom * ct, -half_h, radius_bottom * st))
            normals.append((0.0, -1.0, 0.0))
            uvs.append((0.5 + 0.5 * ct, 0.5 - 0.5 * st))
        for s in range(segments):
            indices.append((center_idx, ring_start + s, ring_start + s + 1))

    mesh = MeshData(
        positions=np.array(positions, dtype=np.float32),
        normals=np.array(normals, dtype=np.float32),
        uvs=np.array(uvs, dtype=np.float32),
        indices=np.array(indices, dtype=np.uint32),
    )
    return convert_to_flat_shaded(mesh) if flat_shaded else mesh


def create_cone(
    radius: float = 0.5,
    height: float = 1.0,
    segments: int = 24,
    *,
    capped: bool = True,
    flat_shaded: bool = False,
) -> MeshData:
    """Create a vertical cone pointing +Y, centered at origin."""
    if radius <= 0.0:
        raise GeometryError("Cone radius must be positive")
    return create_cylinder(
        radius_top=0.0,
        radius_bottom=radius,
        height=height,
        segments=segments,
        capped=capped,
        flat_shaded=flat_shaded,
    )


def create_custom_mesh(
    vertices: Sequence[Sequence[float]],
    indices: Sequence[Sequence[int]],
    normals: Sequence[Sequence[float]] | None = None,
    uvs: Sequence[Sequence[float]] | None = None,
    *,
    flat_shaded: bool = False,
) -> MeshData:
    """Construct a validated MeshData from raw vertex and triangle index lists."""
    pos_arr = np.asarray(vertices, dtype=np.float32)
    idx_arr = np.asarray(indices, dtype=np.uint32)

    if pos_arr.ndim != 2 or pos_arr.shape[1] != 3 or pos_arr.shape[0] == 0:
        raise GeometryError(f"Custom mesh vertices must be (N, 3), got {pos_arr.shape}")
    if idx_arr.ndim != 2 or idx_arr.shape[1] != 3 or idx_arr.shape[0] == 0:
        raise GeometryError(f"Custom mesh indices must be (M, 3), got {idx_arr.shape}")

    if normals is not None:
        nrm_arr = np.asarray(normals, dtype=np.float32)
    else:
        nrm_arr = compute_smooth_normals(pos_arr, idx_arr)

    if uvs is not None:
        uv_arr = np.asarray(uvs, dtype=np.float32)
    else:
        # Simple deterministic XZ planar projection UVs
        mn = np.min(pos_arr[:, [0, 2]], axis=0)
        span = np.max(pos_arr[:, [0, 2]], axis=0) - mn
        safe_span = np.where(span > 1e-6, span, 1.0)
        uv_arr = ((pos_arr[:, [0, 2]] - mn) / safe_span).astype(np.float32)

    mesh = MeshData(positions=pos_arr, normals=nrm_arr, uvs=uv_arr, indices=idx_arr)
    return convert_to_flat_shaded(mesh) if flat_shaded else mesh


def create_procedural_surface(
    width: float = 4.0,
    depth: float = 4.0,
    subdivisions_x: int = 16,
    subdivisions_z: int = 16,
    height_fn: Callable[[float, float], float] | None = None,
    *,
    flat_shaded: bool = True,
) -> MeshData:
    """Create a procedural heightfield surface (great for stylized low-poly terrain)."""
    base = create_plane(
        width=width,
        depth=depth,
        subdivisions_x=subdivisions_x,
        subdivisions_z=subdivisions_z,
    )
    if height_fn is None:
        return convert_to_flat_shaded(base) if flat_shaded else base

    pos = base.positions.copy()
    for i in range(pos.shape[0]):
        pos[i, 1] = float(height_fn(float(pos[i, 0]), float(pos[i, 2])))

    nrm = compute_smooth_normals(pos, base.indices)
    mesh = MeshData(positions=pos, normals=nrm, uvs=base.uvs.copy(), indices=base.indices.copy())
    return convert_to_flat_shaded(mesh) if flat_shaded else mesh
