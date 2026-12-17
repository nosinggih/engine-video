"""Deterministic right-handed 3D mathematics (Y-up, column-vector convention).

Coordinate system conventions:
- Right-handed Cartesian coordinates: +X right, +Y up, +Z toward viewer (out of screen).
- Column-vector transform convention: v' = M @ v, with TRS order M = T @ R @ S.
- Rotation uses Euler angles in degrees applied in X -> Y -> Z order: R = Rz @ Ry @ Rx.
- Internal transform math uses float64 for deterministic precision across platforms.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

Vec3Array = NDArray[np.float64]
Mat4Array = NDArray[np.float64]
QuatArray = NDArray[np.float64]
Points3DArray = NDArray[np.float32]


def vec3(x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Vec3Array:
    """Create a 3-element float64 vector."""
    return np.array([float(x), float(y), float(z)], dtype=np.float64)


def as_vec3(values: Sequence[float] | NDArray[np.floating[Any]]) -> Vec3Array:
    """Convert any 3-element sequence/array to a contiguous float64 vector."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.shape != (3,):
        raise ValueError(f"Expected 3-element vector, got shape {arr.shape}")
    return arr


def normalize(vector: Vec3Array, eps: float = 1e-12) -> Vec3Array:
    """Return unit-length vector, or zero vector if magnitude is below eps."""
    norm = float(np.linalg.norm(vector))
    if norm < eps:
        return np.zeros(3, dtype=np.float64)
    return vector / norm


def identity_mat4() -> Mat4Array:
    """Return a 4x4 float64 identity matrix."""
    return np.eye(4, dtype=np.float64)


def translation_matrix(position: Sequence[float] | Vec3Array) -> Mat4Array:
    """Create a 4x4 translation matrix."""
    p = as_vec3(position)
    mat = np.eye(4, dtype=np.float64)
    mat[0, 3] = p[0]
    mat[1, 3] = p[1]
    mat[2, 3] = p[2]
    return mat


def scale_matrix(scale: Sequence[float] | Vec3Array) -> Mat4Array:
    """Create a 4x4 scale matrix."""
    s = as_vec3(scale)
    mat = np.eye(4, dtype=np.float64)
    mat[0, 0] = s[0]
    mat[1, 1] = s[1]
    mat[2, 2] = s[2]
    return mat


def euler_xyz_deg_to_matrix(rotation_deg: Sequence[float] | Vec3Array) -> Mat4Array:
    """Convert Euler angles (rx, ry, rz) in degrees to a 4x4 rotation matrix (Rz @ Ry @ Rx)."""
    r = as_vec3(rotation_deg)
    rx, ry, rz = math.radians(r[0]), math.radians(r[1]), math.radians(r[2])

    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    mat = np.eye(4, dtype=np.float64)
    mat[0, 0] = cy * cz
    mat[0, 1] = cz * sx * sy - cx * sz
    mat[0, 2] = cx * cz * sy + sx * sz

    mat[1, 0] = cy * sz
    mat[1, 1] = cx * cz + sx * sy * sz
    mat[1, 2] = cx * sy * sz - cz * sx

    mat[2, 0] = -sy
    mat[2, 1] = cy * sx
    mat[2, 2] = cx * cy
    return mat


def euler_xyz_deg_to_quat(rotation_deg: Sequence[float] | Vec3Array) -> QuatArray:
    """Convert Euler angles (rx, ry, rz) in degrees to unit quaternion [x, y, z, w]."""
    r = as_vec3(rotation_deg)
    hx = math.radians(r[0]) * 0.5
    hy = math.radians(r[1]) * 0.5
    hz = math.radians(r[2]) * 0.5

    cx, sx = math.cos(hx), math.sin(hx)
    cy, sy = math.cos(hy), math.sin(hy)
    cz, sz = math.cos(hz), math.sin(hz)

    # q = qz * qy * qx matching R = Rz @ Ry @ Rx
    x = sx * cy * cz - cx * sy * sz
    y = cx * sy * cz + sx * cy * sz
    z = cx * cy * sz - sx * sy * cz
    w = cx * cy * cz + sx * sy * sz

    q = np.array([x, y, z, w], dtype=np.float64)
    norm = float(np.linalg.norm(q))
    return q / norm if norm > 1e-12 else np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float64)


def quat_to_matrix(quat: Sequence[float] | QuatArray) -> Mat4Array:
    """Convert unit quaternion [x, y, z, w] to a 4x4 rotation matrix."""
    q = np.asarray(quat, dtype=np.float64)
    if q.shape != (4,):
        raise ValueError(f"Expected 4-element quaternion [x,y,z,w], got shape {q.shape}")
    norm = float(np.linalg.norm(q))
    if norm < 1e-12:
        return identity_mat4()
    x, y, z, w = q / norm

    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z

    mat = np.eye(4, dtype=np.float64)
    mat[0, 0] = 1.0 - 2.0 * (yy + zz)
    mat[0, 1] = 2.0 * (xy - wz)
    mat[0, 2] = 2.0 * (xz + wy)

    mat[1, 0] = 2.0 * (xy + wz)
    mat[1, 1] = 1.0 - 2.0 * (xx + zz)
    mat[1, 2] = 2.0 * (yz - wx)

    mat[2, 0] = 2.0 * (xz - wy)
    mat[2, 1] = 2.0 * (yz + wx)
    mat[2, 2] = 1.0 - 2.0 * (xx + yy)
    return mat


def compose_trs(
    position: Sequence[float] | Vec3Array = (0.0, 0.0, 0.0),
    rotation_deg: Sequence[float] | Vec3Array = (0.0, 0.0, 0.0),
    scale: Sequence[float] | Vec3Array = (1.0, 1.0, 1.0),
) -> Mat4Array:
    """Compose a 4x4 local transform matrix M = T @ R @ S."""
    t_mat = translation_matrix(position)
    r_mat = euler_xyz_deg_to_matrix(rotation_deg)
    s_mat = scale_matrix(scale)
    result: Mat4Array = t_mat @ r_mat @ s_mat
    return result


def extract_translation(matrix: Mat4Array) -> Vec3Array:
    """Extract world translation vector from a 4x4 column-vector transform matrix."""
    return np.array([matrix[0, 3], matrix[1, 3], matrix[2, 3]], dtype=np.float64)


def transform_points(matrix: Mat4Array, points: NDArray[np.floating[Any]]) -> Points3DArray:
    """Transform an (N, 3) array of 3D points by a 4x4 matrix, returning float32 (N, 3)."""
    pts = np.asarray(points, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError(f"Expected points of shape (N, 3), got {pts.shape}")
    if pts.shape[0] == 0:
        return np.zeros((0, 3), dtype=np.float32)
    linear = matrix[:3, :3]
    translation = matrix[:3, 3]
    transformed = pts @ linear.T + translation
    return transformed.astype(np.float32)


def transform_normals(matrix: Mat4Array, normals: NDArray[np.floating[Any]]) -> Points3DArray:
    """Transform an (N, 3) array of normals safely under non-uniform scale."""
    nrms = np.asarray(normals, dtype=np.float64)
    if nrms.ndim != 2 or nrms.shape[1] != 3:
        raise ValueError(f"Expected normals of shape (N, 3), got {nrms.shape}")
    if nrms.shape[0] == 0:
        return np.zeros((0, 3), dtype=np.float32)

    linear = matrix[:3, :3]
    det = float(np.linalg.det(linear))
    normal_matrix = np.linalg.inv(linear).T if abs(det) > 1e-12 else linear

    transformed = nrms @ normal_matrix.T
    lengths = np.linalg.norm(transformed, axis=1, keepdims=True)
    safe_lengths = np.where(lengths > 1e-12, lengths, 1.0)
    normalized = transformed / safe_lengths
    return normalized.astype(np.float32)


@dataclass(frozen=True, slots=True)
class AABB:
    """Axis-aligned 3D bounding box."""

    min_point: tuple[float, float, float]
    max_point: tuple[float, float, float]

    @property
    def center(self) -> tuple[float, float, float]:
        return (
            (self.min_point[0] + self.max_point[0]) * 0.5,
            (self.min_point[1] + self.max_point[1]) * 0.5,
            (self.min_point[2] + self.max_point[2]) * 0.5,
        )

    @property
    def size(self) -> tuple[float, float, float]:
        return (
            self.max_point[0] - self.min_point[0],
            self.max_point[1] - self.min_point[1],
            self.max_point[2] - self.min_point[2],
        )

    @classmethod
    def from_points(cls, points: NDArray[np.floating[Any]]) -> AABB:
        pts = np.asarray(points, dtype=np.float64)
        if pts.ndim != 2 or pts.shape[1] != 3 or pts.shape[0] == 0:
            raise ValueError("AABB.from_points requires non-empty (N, 3) array")
        mn = np.min(pts, axis=0)
        mx = np.max(pts, axis=0)
        return cls(
            min_point=(float(mn[0]), float(mn[1]), float(mn[2])),
            max_point=(float(mx[0]), float(mx[1]), float(mx[2])),
        )

    @classmethod
    def merge(cls, boxes: Sequence[AABB]) -> AABB:
        if not boxes:
            raise ValueError("Cannot merge empty AABB sequence")
        min_x = min(b.min_point[0] for b in boxes)
        min_y = min(b.min_point[1] for b in boxes)
        min_z = min(b.min_point[2] for b in boxes)
        max_x = max(b.max_point[0] for b in boxes)
        max_y = max(b.max_point[1] for b in boxes)
        max_z = max(b.max_point[2] for b in boxes)
        return cls((min_x, min_y, min_z), (max_x, max_y, max_z))

    def to_dict(self) -> dict[str, list[float]]:
        return {
            "min": list(self.min_point),
            "max": list(self.max_point),
            "center": list(self.center),
            "size": list(self.size),
        }
