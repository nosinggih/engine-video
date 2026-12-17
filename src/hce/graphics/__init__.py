"""Low-level headless GPU abstraction layer backed by `wgpu`."""

from hce.graphics.buffers import VERTEX_STRIDE_BYTES, GpuMesh, create_uniform_buffer, upload_mesh
from hce.graphics.device import GpuContext, GpuInfo, OffscreenTarget

__all__ = [
    "VERTEX_STRIDE_BYTES",
    "GpuContext",
    "GpuInfo",
    "GpuMesh",
    "OffscreenTarget",
    "create_uniform_buffer",
    "upload_mesh",
]
