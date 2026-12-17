"""GPU vertex/index/uniform buffer helpers."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import wgpu

from hce.geometry.mesh import MeshData
from hce.graphics.device import GpuContext

# Interleaved vertex stride: position(3f) + normal(3f) + uv(2f) = 8 * 4 = 32 bytes
VERTEX_STRIDE_BYTES = 32


@dataclass(frozen=True, slots=True)
class GpuMesh:
    """Uploaded GPU vertex and index buffers for a MeshData instance."""

    vertex_buffer: wgpu.GPUBuffer
    index_buffer: wgpu.GPUBuffer
    vertex_count: int
    index_count: int


def upload_mesh(ctx: GpuContext, mesh: MeshData, *, label: str = "mesh") -> GpuMesh:
    """Interleave positions, normals, and UVs into a single GPU vertex + index buffer pair."""
    interleaved = np.empty((mesh.vertex_count, 8), dtype=np.float32)
    interleaved[:, 0:3] = mesh.positions
    interleaved[:, 3:6] = mesh.normals
    interleaved[:, 6:8] = mesh.uvs
    vdata = np.ascontiguousarray(interleaved, dtype=np.float32)
    idata = np.ascontiguousarray(mesh.indices.reshape(-1), dtype=np.uint32)

    vb = ctx.device.create_buffer_with_data(
        label=f"{label}_vb",
        data=vdata,
        usage=wgpu.BufferUsage.VERTEX,
    )
    ib = ctx.device.create_buffer_with_data(
        label=f"{label}_ib",
        data=idata,
        usage=wgpu.BufferUsage.INDEX,
    )
    return GpuMesh(
        vertex_buffer=vb,
        index_buffer=ib,
        vertex_count=mesh.vertex_count,
        index_count=int(idata.shape[0]),
    )


def create_uniform_buffer(
    ctx: GpuContext,
    data: bytes,
    *,
    label: str = "uniform",
) -> wgpu.GPUBuffer:
    """Create a 16-byte-aligned GPU uniform buffer initialized with `data`."""
    pad = (16 - (len(data) % 16)) % 16
    padded = data + (b"\x00" * pad) if pad else data
    return ctx.device.create_buffer_with_data(
        label=label,
        data=padded,
        usage=wgpu.BufferUsage.UNIFORM | wgpu.BufferUsage.COPY_DST,
    )
