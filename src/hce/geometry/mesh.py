"""Validated triangle mesh representation and basic mesh operations."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from hce.core.errors import GeometryError
from hce.core.math3d import AABB, Mat4Array, transform_normals, transform_points

Float32Array = NDArray[np.float32]
UInt32Array = NDArray[np.uint32]


@dataclass(frozen=True, slots=True)
class MeshData:
    """Renderer-independent triangle mesh container (CCW front-face winding).

    Attributes:
        positions: (N, 3) float32 vertex positions.
        normals: (N, 3) float32 unit vertex normals.
        uvs: (N, 2) float32 texture coordinates.
        indices: (M, 3) uint32 triangle vertex indices.
    """

    positions: Float32Array
    normals: Float32Array
    uvs: Float32Array
    indices: UInt32Array

    def __post_init__(self) -> None:
        pos = np.ascontiguousarray(self.positions, dtype=np.float32)
        nrm = np.ascontiguousarray(self.normals, dtype=np.float32)
        uv = np.ascontiguousarray(self.uvs, dtype=np.float32)
        idx = np.ascontiguousarray(self.indices, dtype=np.uint32)

        object.__setattr__(self, "positions", pos)
        object.__setattr__(self, "normals", nrm)
        object.__setattr__(self, "uvs", uv)
        object.__setattr__(self, "indices", idx)

        if pos.ndim != 2 or pos.shape[1] != 3 or pos.shape[0] == 0:
            raise GeometryError(
                f"Mesh positions must have shape (N, 3) with N > 0, got {pos.shape}"
            )
        n_verts = pos.shape[0]
        if nrm.shape != (n_verts, 3):
            raise GeometryError(
                f"Mesh normals shape {nrm.shape} does not match positions ({n_verts}, 3)"
            )
        if uv.shape != (n_verts, 2):
            raise GeometryError(
                f"Mesh uvs shape {uv.shape} does not match positions ({n_verts}, 2)"
            )
        if idx.ndim != 2 or idx.shape[1] != 3 or idx.shape[0] == 0:
            raise GeometryError(
                f"Mesh indices must have shape (M, 3) with M > 0, got {idx.shape}"
            )
        if not (np.all(np.isfinite(pos)) and np.all(np.isfinite(nrm)) and np.all(np.isfinite(uv))):
            raise GeometryError("Mesh buffers contain non-finite (NaN or Inf) values")
        max_idx = int(np.max(idx))
        if max_idx >= n_verts:
            raise GeometryError(
                f"Mesh triangle index {max_idx} out of bounds for {n_verts} vertices"
            )

    @property
    def vertex_count(self) -> int:
        return int(self.positions.shape[0])

    @property
    def triangle_count(self) -> int:
        return int(self.indices.shape[0])

    def bounds(self) -> AABB:
        """Compute local axis-aligned bounding box."""
        return AABB.from_points(self.positions)

    def content_hash(self) -> str:
        """Deterministic SHA-256 hash over vertex and index buffers."""
        hasher = hashlib.sha256()
        hasher.update(self.positions.astype("<f4", copy=False).tobytes())
        hasher.update(self.normals.astype("<f4", copy=False).tobytes())
        hasher.update(self.uvs.astype("<f4", copy=False).tobytes())
        hasher.update(self.indices.astype("<u4", copy=False).tobytes())
        return hasher.hexdigest()


def compute_smooth_normals(
    positions: NDArray[np.floating[Any]],
    indices: NDArray[np.integer[Any]],
) -> Float32Array:
    """Compute area-weighted smooth vertex normals from positions and triangle indices."""
    pos = np.asarray(positions, dtype=np.float64)
    idx = np.asarray(indices, dtype=np.uint32)
    accum = np.zeros_like(pos, dtype=np.float64)

    v0 = pos[idx[:, 0]]
    v1 = pos[idx[:, 1]]
    v2 = pos[idx[:, 2]]
    face_normals = np.cross(v1 - v0, v2 - v0)

    np.add.at(accum, idx[:, 0], face_normals)
    np.add.at(accum, idx[:, 1], face_normals)
    np.add.at(accum, idx[:, 2], face_normals)

    lengths = np.linalg.norm(accum, axis=1, keepdims=True)
    safe = np.where(lengths > 1e-12, lengths, 1.0)
    normalized = np.where(lengths > 1e-12, accum / safe, np.array([0.0, 1.0, 0.0]))
    return normalized.astype(np.float32)


def convert_to_flat_shaded(mesh: MeshData) -> MeshData:
    """Unshare triangle vertices and compute crisp flat face normals (low-poly style)."""
    flat_pos = mesh.positions[mesh.indices].reshape(-1, 3)
    flat_uv = mesh.uvs[mesh.indices].reshape(-1, 2)

    tri_pos = flat_pos.reshape(-1, 3, 3).astype(np.float64)
    edge1 = tri_pos[:, 1] - tri_pos[:, 0]
    edge2 = tri_pos[:, 2] - tri_pos[:, 0]
    face_n = np.cross(edge1, edge2)
    lengths = np.linalg.norm(face_n, axis=1, keepdims=True)
    face_n = np.where(lengths > 1e-12, face_n / np.where(lengths > 1e-12, lengths, 1.0), [0, 1, 0])
    flat_nrm = np.repeat(face_n.astype(np.float32), 3, axis=0)

    flat_idx = np.arange(flat_pos.shape[0], dtype=np.uint32).reshape(-1, 3)
    return MeshData(positions=flat_pos, normals=flat_nrm, uvs=flat_uv, indices=flat_idx)


def transform_mesh(mesh: MeshData, matrix: Mat4Array) -> MeshData:
    """Return a new MeshData transformed by a 4x4 matrix."""
    new_pos = transform_points(matrix, mesh.positions)
    new_nrm = transform_normals(matrix, mesh.normals)
    # Flip triangle winding if determinant is negative (mirrored scale)
    det = float(np.linalg.det(matrix[:3, :3]))
    new_idx = mesh.indices[:, [0, 2, 1]].copy() if det < 0.0 else mesh.indices.copy()
    return MeshData(
        positions=new_pos,
        normals=new_nrm,
        uvs=mesh.uvs.copy(),
        indices=new_idx,
    )


def merge_meshes(meshes: Sequence[MeshData]) -> MeshData:
    """Merge multiple MeshData instances into one combined MeshData."""
    if not meshes:
        raise GeometryError("Cannot merge an empty sequence of meshes")
    if len(meshes) == 1:
        m = meshes[0]
        return MeshData(
            positions=m.positions.copy(),
            normals=m.normals.copy(),
            uvs=m.uvs.copy(),
            indices=m.indices.copy(),
        )

    positions_list: list[Float32Array] = []
    normals_list: list[Float32Array] = []
    uvs_list: list[Float32Array] = []
    indices_list: list[UInt32Array] = []

    vertex_offset = 0
    for mesh in meshes:
        positions_list.append(mesh.positions)
        normals_list.append(mesh.normals)
        uvs_list.append(mesh.uvs)
        indices_list.append(mesh.indices + np.uint32(vertex_offset))
        vertex_offset += mesh.vertex_count

    return MeshData(
        positions=np.vstack(positions_list),
        normals=np.vstack(normals_list),
        uvs=np.vstack(uvs_list),
        indices=np.vstack(indices_list),
    )
