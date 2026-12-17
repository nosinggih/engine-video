"""Unit tests for procedural geometry primitives and mesh operations."""

from __future__ import annotations

import math

import numpy as np
import pytest

from hce.core.errors import GeometryError
from hce.core.math3d import compose_trs
from hce.geometry import (
    MeshData,
    create_cone,
    create_cube,
    create_custom_mesh,
    create_cylinder,
    create_plane,
    create_procedural_surface,
    create_sphere,
    merge_meshes,
    transform_mesh,
)


def _assert_valid_mesh(mesh: MeshData) -> None:
    assert mesh.vertex_count > 0
    assert mesh.triangle_count > 0
    assert mesh.positions.dtype == np.float32
    assert mesh.normals.dtype == np.float32
    assert mesh.uvs.dtype == np.float32
    assert mesh.indices.dtype == np.uint32
    lengths = np.linalg.norm(mesh.normals, axis=1)
    np.testing.assert_allclose(lengths, np.ones_like(lengths), atol=1e-4)


def test_all_primitives_generate_valid_meshes() -> None:
    cube = create_cube(2.0, 3.0, 4.0)
    _assert_valid_mesh(cube)
    assert cube.vertex_count == 24
    assert cube.triangle_count == 12
    assert cube.bounds().size == pytest.approx((2.0, 3.0, 4.0))

    sphere = create_sphere(radius=1.5, segments=16, rings=10)
    _assert_valid_mesh(sphere)
    assert sphere.bounds().size == pytest.approx((3.0, 3.0, 3.0), abs=1e-4)

    flat_sphere = create_sphere(radius=1.0, segments=8, rings=6, flat_shaded=True)
    _assert_valid_mesh(flat_sphere)
    assert flat_sphere.vertex_count == flat_sphere.triangle_count * 3

    plane = create_plane(width=4.0, depth=6.0, subdivisions_x=4, subdivisions_z=3)
    _assert_valid_mesh(plane)
    assert plane.triangle_count == 4 * 3 * 2
    np.testing.assert_allclose(plane.normals[:, 1], 1.0, atol=1e-6)

    cyl = create_cylinder(radius_top=0.4, radius_bottom=0.8, height=2.0, segments=16)
    _assert_valid_mesh(cyl)
    assert cyl.bounds().size == pytest.approx((1.6, 2.0, 1.6), abs=1e-4)

    cone = create_cone(radius=1.0, height=3.0, segments=16)
    _assert_valid_mesh(cone)
    assert cone.bounds().size == pytest.approx((2.0, 3.0, 2.0), abs=1e-4)


def test_custom_mesh_and_procedural_surface() -> None:
    # Single tetrahedron
    verts = [(0.0, 1.0, 0.0), (-1.0, 0.0, 1.0), (1.0, 0.0, 1.0), (0.0, 0.0, -1.0)]
    tris = [(0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)]
    tetra = create_custom_mesh(verts, tris, flat_shaded=True)
    _assert_valid_mesh(tetra)
    assert tetra.triangle_count == 4

    wave = create_procedural_surface(
        width=4.0,
        depth=4.0,
        subdivisions_x=8,
        subdivisions_z=8,
        height_fn=lambda x, z: 0.5 * math.sin(x) * math.cos(z),
        flat_shaded=True,
    )
    _assert_valid_mesh(wave)
    assert wave.bounds().size[1] > 0.1


def test_mesh_operations_and_determinism() -> None:
    c1 = create_cube(1.0, 1.0, 1.0)
    c2 = create_cube(1.0, 1.0, 1.0)
    assert c1.content_hash() == c2.content_hash()

    moved = transform_mesh(c1, compose_trs(position=(3.0, 0.0, 0.0)))
    assert moved.bounds().center == pytest.approx((3.0, 0.0, 0.0))

    merged = merge_meshes([c1, moved])
    _assert_valid_mesh(merged)
    assert merged.vertex_count == c1.vertex_count + moved.vertex_count
    assert merged.triangle_count == c1.triangle_count + moved.triangle_count
    assert merged.bounds().min_point == pytest.approx((-0.5, -0.5, -0.5))
    assert merged.bounds().max_point == pytest.approx((3.5, 0.5, 0.5))


def test_invalid_geometry_raises() -> None:
    with pytest.raises(GeometryError):
        create_cube(0.0, 1.0, 1.0)
    with pytest.raises(GeometryError):
        create_sphere(radius=-1.0)
    with pytest.raises(GeometryError):
        create_cylinder(radius_top=0.0, radius_bottom=0.0, height=1.0)
    with pytest.raises(GeometryError):
        MeshData(
            positions=np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float32),
            normals=np.array([[0, 0, 1], [0, 0, 1], [0, 0, 1]], dtype=np.float32),
            uvs=np.array([[0, 0], [1, 0], [0, 1]], dtype=np.float32),
            indices=np.array([[0, 1, 99]], dtype=np.uint32),
        )
