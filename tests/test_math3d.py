"""Unit tests for deterministic 3D math utilities (`hce.core.math3d`)."""

from __future__ import annotations

import numpy as np

from hce.core.math3d import (
    AABB,
    compose_trs,
    euler_xyz_deg_to_matrix,
    euler_xyz_deg_to_quat,
    extract_translation,
    quat_to_matrix,
    transform_normals,
    transform_points,
)


def test_euler_and_quaternion_matrices_match() -> None:
    angles = (25.0, -40.0, 72.5)
    m_euler = euler_xyz_deg_to_matrix(angles)
    q = euler_xyz_deg_to_quat(angles)
    m_quat = quat_to_matrix(q)
    np.testing.assert_allclose(m_euler, m_quat, atol=1e-12)


def test_trs_composition_order() -> None:
    # Rotate +90 deg around Y maps (1, 0, 0) -> (0, 0, -1), scale by 2 -> (0, 0, -2),
    # then translate by (10, 5, 3) -> (10, 5, 1)
    mat = compose_trs(
        position=(10.0, 5.0, 3.0),
        rotation_deg=(0.0, 90.0, 0.0),
        scale=(2.0, 2.0, 2.0),
    )
    pts = np.array([[1.0, 0.0, 0.0]], dtype=np.float32)
    out = transform_points(mat, pts)
    np.testing.assert_allclose(out, np.array([[10.0, 5.0, 1.0]], dtype=np.float32), atol=1e-5)
    np.testing.assert_allclose(extract_translation(mat), np.array([10.0, 5.0, 3.0]), atol=1e-12)


def test_transform_normals_under_non_uniform_scale() -> None:
    # Surface sloped at 45 deg in XY: tangent (1, 1, 0), normal (-1, 1, 0)/sqrt(2)
    # Scaling X by 2 stretches tangent to (2, 1, 0); transformed normal must stay perpendicular!
    mat = compose_trs(scale=(2.0, 1.0, 1.0))
    tangent = np.array([[1.0, 1.0, 0.0]], dtype=np.float32)
    normal = np.array([[-1.0, 1.0, 0.0]], dtype=np.float32) / np.sqrt(2.0)

    t_out = transform_points(mat, tangent)[0]
    n_out = transform_normals(mat, normal)[0]

    assert abs(float(np.dot(t_out, n_out))) < 1e-6
    assert abs(float(np.linalg.norm(n_out)) - 1.0) < 1e-6


def test_aabb_from_points_and_merge() -> None:
    b1 = AABB.from_points(np.array([[-1.0, 0.0, -2.0], [1.0, 2.0, 0.0]], dtype=np.float32))
    b2 = AABB.from_points(np.array([[0.0, -3.0, 1.0], [4.0, 1.0, 5.0]], dtype=np.float32))
    merged = AABB.merge([b1, b2])

    assert merged.min_point == (-1.0, -3.0, -2.0)
    assert merged.max_point == (4.0, 2.0, 5.0)
    assert merged.center == (1.5, -0.5, 1.5)
    assert merged.size == (5.0, 5.0, 7.0)
