"""Camera projection matrices (WebGPU NDC z in [0, 1]) and framing diagnostics."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from hce.core.math3d import AABB, Mat4Array, Vec3Array, as_vec3, normalize
from hce.scene.schema import CameraSpec


def look_at_matrix(
    position: tuple[float, float, float] | Vec3Array,
    target: tuple[float, float, float] | Vec3Array,
    up: tuple[float, float, float] | Vec3Array = (0.0, 1.0, 0.0),
) -> Mat4Array:
    """Right-handed Y-up LookAt view matrix mapping world space into camera space (-Z forward)."""
    eye = as_vec3(position)
    center = as_vec3(target)
    up_vec = normalize(as_vec3(up))

    forward = normalize(center - eye)
    if float(np.linalg.norm(forward)) < 1e-9:
        forward = np.array([0.0, 0.0, -1.0], dtype=np.float64)

    # Handle collinear up vector gracefully (e.g. top-down camera)
    if abs(float(np.dot(forward, up_vec))) > 0.999:
        up_vec = np.array([0.0, 0.0, -1.0], dtype=np.float64)

    right = normalize(np.cross(forward, up_vec))
    true_up = np.cross(right, forward)

    mat = np.eye(4, dtype=np.float64)
    mat[0, :3] = right
    mat[1, :3] = true_up
    mat[2, :3] = -forward
    mat[0, 3] = -float(np.dot(right, eye))
    mat[1, 3] = -float(np.dot(true_up, eye))
    mat[2, 3] = float(np.dot(forward, eye))
    return mat


def perspective_matrix(
    fov_deg: float,
    aspect: float,
    near: float,
    far: float,
) -> Mat4Array:
    """Right-handed perspective projection for WebGPU NDC z in [0, 1]."""
    fov_rad = math.radians(fov_deg)
    f = 1.0 / math.tan(fov_rad * 0.5)
    mat = np.zeros((4, 4), dtype=np.float64)
    mat[0, 0] = f / aspect
    mat[1, 1] = f
    mat[2, 2] = far / (near - far)
    mat[2, 3] = (far * near) / (near - far)
    mat[3, 2] = -1.0
    return mat


def orthographic_matrix(
    left: float,
    right: float,
    bottom: float,
    top: float,
    near: float,
    far: float,
) -> Mat4Array:
    """Right-handed orthographic projection for WebGPU NDC z in [0, 1]."""
    mat = np.eye(4, dtype=np.float64)
    mat[0, 0] = 2.0 / (right - left)
    mat[1, 1] = 2.0 / (top - bottom)
    mat[2, 2] = 1.0 / (near - far)
    mat[0, 3] = -(right + left) / (right - left)
    mat[1, 3] = -(top + bottom) / (top - bottom)
    mat[2, 3] = near / (near - far)
    return mat


def camera_matrices(
    camera: CameraSpec,
    width: int,
    height: int,
) -> tuple[Mat4Array, Mat4Array, Mat4Array]:
    """Compute (view, projection, view_proj) matrices for a CameraSpec."""
    aspect = float(width) / float(height)
    view = look_at_matrix(camera.position, camera.target, camera.up)
    if camera.projection == "orthographic":
        half_h = camera.ortho_size * 0.5
        half_w = half_h * aspect
        proj = orthographic_matrix(
            -half_w, half_w, -half_h, half_h, camera.near, camera.far
        )
    else:
        proj = perspective_matrix(camera.fov_deg, aspect, camera.near, camera.far)
    view_proj: Mat4Array = proj @ view
    return view, proj, view_proj


def mat4_to_wgsl_bytes(matrix: Mat4Array) -> bytes:
    """Pack a row-major 4x4 matrix into column-major float32 bytes for WGSL `mat4x4<f32>`."""
    return np.ascontiguousarray(matrix.T, dtype=np.float32).tobytes()


@dataclass(frozen=True, slots=True)
class FramingDiagnostic:
    """Screen-space framing metrics for one object (used by AI Agent preview loops)."""

    object_id: str
    in_frustum: bool
    ndc_min: tuple[float, float]
    ndc_max: tuple[float, float]
    screen_coverage: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "object_id": self.object_id,
            "in_frustum": self.in_frustum,
            "ndc_min": [round(self.ndc_min[0], 4), round(self.ndc_min[1], 4)],
            "ndc_max": [round(self.ndc_max[0], 4), round(self.ndc_max[1], 4)],
            "screen_coverage": round(self.screen_coverage, 4),
        }


def analyze_bounds_framing(
    object_id: str,
    bounds: AABB,
    view_proj: Mat4Array,
) -> FramingDiagnostic:
    """Project an object's world AABB into NDC space to report camera framing visibility."""
    mn = bounds.min_point
    mx = bounds.max_point
    corners = np.array(
        [
            [x, y, z, 1.0]
            for x in (mn[0], mx[0])
            for y in (mn[1], mx[1])
            for z in (mn[2], mx[2])
        ],
        dtype=np.float64,
    )
    clip = corners @ view_proj.T
    w = clip[:, 3]
    in_front = w > 1e-6
    if not np.any(in_front):
        return FramingDiagnostic(
            object_id=object_id,
            in_frustum=False,
            ndc_min=(0.0, 0.0),
            ndc_max=(0.0, 0.0),
            screen_coverage=0.0,
        )

    valid_clip = clip[in_front]
    ndc = valid_clip[:, :3] / valid_clip[:, 3:4]
    min_x, max_x = float(np.min(ndc[:, 0])), float(np.max(ndc[:, 0]))
    min_y, max_y = float(np.min(ndc[:, 1])), float(np.max(ndc[:, 1]))
    min_z, max_z = float(np.min(ndc[:, 2])), float(np.max(ndc[:, 2]))

    overlaps = (max_x >= -1.0 and min_x <= 1.0) and (max_y >= -1.0 and min_y <= 1.0) and (
        max_z >= 0.0 and min_z <= 1.0
    )

    if not overlaps:
        coverage = 0.0
    else:
        cx0, cx1 = max(-1.0, min_x), min(1.0, max_x)
        cy0, cy1 = max(-1.0, min_y), min(1.0, max_y)
        coverage = max(0.0, (cx1 - cx0) * (cy1 - cy0) / 4.0)

    return FramingDiagnostic(
        object_id=object_id,
        in_frustum=overlaps,
        ndc_min=(min_x, min_y),
        ndc_max=(max_x, max_y),
        screen_coverage=coverage,
    )
