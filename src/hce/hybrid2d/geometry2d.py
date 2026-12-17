"""World-space 2D geometry builders: image planes, billboards/sprites, and 3D strokes."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from hce.core.errors import GeometryError
from hce.core.math3d import Mat4Array, Vec3Array, as_vec3, extract_translation, normalize
from hce.geometry.mesh import MeshData


def create_image_plane(width: float = 1.0, height: float = 1.0) -> MeshData:
    """Create a vertical XY quad centered at origin, facing +Z, with standard UVs."""
    if width <= 0.0 or height <= 0.0:
        raise GeometryError("Image plane width and height must be positive")
    hw, hh = width * 0.5, height * 0.5
    positions = np.array(
        [
            [-hw, -hh, 0.0],
            [hw, -hh, 0.0],
            [hw, hh, 0.0],
            [-hw, hh, 0.0],
        ],
        dtype=np.float32,
    )
    normals = np.array(
        [
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )
    # Top-left UV (0, 0) matches standard 2D image top-left origin in WebGPU textures
    uvs = np.array(
        [
            [0.0, 1.0],
            [1.0, 1.0],
            [1.0, 0.0],
            [0.0, 0.0],
        ],
        dtype=np.float32,
    )
    indices = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.uint32)
    return MeshData(positions=positions, normals=normals, uvs=uvs, indices=indices)


def create_stroke_3d_mesh(
    points: Sequence[Sequence[float]],
    *,
    width: float = 0.06,
    closed: bool = False,
    radial_segments: int = 6,
) -> MeshData:
    """Build a Grease Pencil-inspired 3D vector stroke as a smooth parallel-transport tube mesh.

    Participates naturally in 3D depth occlusion, toon/flat shading, and stylized line art.
    """
    if len(points) < 2:
        raise GeometryError("Stroke3D requires at least 2 points")
    if width <= 0.0:
        raise GeometryError("Stroke3D width must be positive")
    if radial_segments < 3:
        raise GeometryError("Stroke3D radial_segments must be >= 3")

    pts = [as_vec3(p) for p in points]
    if closed and float(np.linalg.norm(pts[0] - pts[-1])) > 1e-6:
        pts.append(pts[0].copy())

    n_pts = len(pts)
    radius = width * 0.5

    # Compute smooth tangents along polyline
    tangents: list[Vec3Array] = []
    for i in range(n_pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tn = normalize(t)
        if float(np.linalg.norm(tn)) < 1e-9:
            tn = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        tangents.append(tn)

    # Parallel-transport framing (avoids Frenet twist flips at inflection points)
    ref_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    if abs(float(np.dot(tangents[0], ref_up))) > 0.95:
        ref_up = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    normal_vec = normalize(np.cross(tangents[0], ref_up))
    binormal_vec = normalize(np.cross(tangents[0], normal_vec))

    frames: list[tuple[Vec3Array, Vec3Array]] = [(normal_vec, binormal_vec)]
    for i in range(1, n_pts):
        prev_t = tangents[i - 1]
        cur_t = tangents[i]
        axis = np.cross(prev_t, cur_t)
        axis_len = float(np.linalg.norm(axis))
        n_prev = frames[-1][0]
        if axis_len > 1e-7:
            k = axis / axis_len
            cos_a = max(-1.0, min(1.0, float(np.dot(prev_t, cur_t))))
            angle = math.acos(cos_a)
            # Rodrigues rotation of n_prev around k by angle
            n_cur = (
                n_prev * math.cos(angle)
                + np.cross(k, n_prev) * math.sin(angle)
                + k * float(np.dot(k, n_prev)) * (1.0 - math.cos(angle))
            )
            n_cur = normalize(n_cur)
        else:
            n_cur = n_prev
        b_cur = normalize(np.cross(cur_t, n_cur))
        n_cur = normalize(np.cross(b_cur, cur_t))
        frames.append((n_cur, b_cur))

    positions: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    indices: list[tuple[int, int, int]] = []

    ring_stride = radial_segments + 1
    for i, (pt, (n_vec, b_vec)) in enumerate(zip(pts, frames, strict=True)):
        u_coord = i / float(max(n_pts - 1, 1))
        for s in range(ring_stride):
            v_coord = s / float(radial_segments)
            theta = v_coord * 2.0 * math.pi
            radial = n_vec * math.cos(theta) + b_vec * math.sin(theta)
            vpos = pt + radial * radius
            positions.append((float(vpos[0]), float(vpos[1]), float(vpos[2])))
            normals.append((float(radial[0]), float(radial[1]), float(radial[2])))
            uvs.append((u_coord, v_coord))

    for i in range(n_pts - 1):
        r0 = i * ring_stride
        r1 = (i + 1) * ring_stride
        for s in range(radial_segments):
            i0 = r0 + s
            i1 = i0 + 1
            i2 = r1 + s
            i3 = i2 + 1
            indices.append((i0, i2, i1))
            indices.append((i1, i2, i3))

    # End caps for open strokes so brush ends look clean
    if not closed:
        for cap_i, sign in ((0, -1.0), (n_pts - 1, 1.0)):
            pt = pts[cap_i]
            n_cap = tangents[cap_i] * sign
            n_vec, b_vec = frames[cap_i]
            center_idx = len(positions)
            positions.append((float(pt[0]), float(pt[1]), float(pt[2])))
            normals.append((float(n_cap[0]), float(n_cap[1]), float(n_cap[2])))
            uvs.append((0.5, 0.5))
            ring_start = len(positions)
            for s in range(ring_stride):
                theta = (s / float(radial_segments)) * 2.0 * math.pi
                radial = n_vec * math.cos(theta) + b_vec * math.sin(theta)
                vpos = pt + radial * radius
                positions.append((float(vpos[0]), float(vpos[1]), float(vpos[2])))
                normals.append((float(n_cap[0]), float(n_cap[1]), float(n_cap[2])))
                uvs.append((0.5, 0.5))
            for s in range(radial_segments):
                if sign > 0:
                    indices.append((center_idx, ring_start + s, ring_start + s + 1))
                else:
                    indices.append((center_idx, ring_start + s + 1, ring_start + s))

    return MeshData(
        positions=np.array(positions, dtype=np.float32),
        normals=np.array(normals, dtype=np.float32),
        uvs=np.array(uvs, dtype=np.float32),
        indices=np.array(indices, dtype=np.uint32),
    )


def billboard_world_matrix(
    world_matrix: Mat4Array,
    camera_position: Sequence[float] | Vec3Array,
    *,
    mode: str = "spherical",
) -> Mat4Array:
    """Orient a world-space sprite quad (+Z front) to face the active camera cleanly."""
    pos = extract_translation(world_matrix)
    sx = float(np.linalg.norm(world_matrix[:3, 0]))
    sy = float(np.linalg.norm(world_matrix[:3, 1]))
    sz = float(np.linalg.norm(world_matrix[:3, 2]))

    cam = as_vec3(camera_position)
    to_cam = cam - pos
    if mode == "cylindrical":
        to_cam = np.array([to_cam[0], 0.0, to_cam[2]], dtype=np.float64)

    fwd = normalize(to_cam)
    if float(np.linalg.norm(fwd)) < 1e-9:
        fwd = np.array([0.0, 0.0, 1.0], dtype=np.float64)

    up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    if abs(float(np.dot(fwd, up_ref))) > 0.999:
        up_ref = np.array([0.0, 0.0, -1.0], dtype=np.float64)

    right = normalize(np.cross(up_ref, fwd))
    up = np.cross(fwd, right)

    mat = np.eye(4, dtype=np.float64)
    mat[:3, 0] = right * sx
    mat[:3, 1] = up * sy
    mat[:3, 2] = fwd * sz
    mat[:3, 3] = pos
    return mat
