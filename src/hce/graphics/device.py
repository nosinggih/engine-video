"""Thin headless `wgpu` Graphics Abstraction Layer (DirectX 12 / Vulkan)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import wgpu
from numpy.typing import NDArray

from hce.core.config import GpuBackend
from hce.core.errors import GraphicsError
from hce.core.logging import get_logger

logger = get_logger("graphics")


@dataclass(frozen=True, slots=True)
class GpuInfo:
    """Metadata describing the active GPU adapter."""

    device: str
    vendor: str
    backend_type: str
    adapter_type: str
    driver_info: str

    def to_dict(self) -> dict[str, str]:
        return {
            "device": self.device,
            "vendor": self.vendor,
            "backend_type": self.backend_type,
            "adapter_type": self.adapter_type,
            "driver_info": self.driver_info,
        }


@dataclass(frozen=True, slots=True)
class OffscreenTarget:
    """Offscreen RGBA color + G-buffer (normal/depth/id) + depth render targets."""

    width: int
    height: int
    sample_count: int
    resolve_texture: wgpu.GPUTexture
    resolve_view: wgpu.GPUTextureView
    color_texture: wgpu.GPUTexture
    color_view: wgpu.GPUTextureView
    gbuffer_resolve_texture: wgpu.GPUTexture
    gbuffer_resolve_view: wgpu.GPUTextureView
    gbuffer_color_texture: wgpu.GPUTexture
    gbuffer_color_view: wgpu.GPUTextureView
    post_texture: wgpu.GPUTexture
    post_view: wgpu.GPUTextureView
    depth_texture: wgpu.GPUTexture
    depth_view: wgpu.GPUTextureView


def _rank_adapter(adapter: wgpu.GPUAdapter, preferred_backend: GpuBackend) -> tuple[int, int, int]:
    """Higher tuple wins: (backend_match, hardware_tier, modern_api_preference)."""
    info = adapter.info
    backend = str(info.get("backend_type", "")).lower()
    atype = str(info.get("adapter_type", "")).lower()

    if preferred_backend == "d3d12":
        backend_match = 2 if backend == "d3d12" else 0
    elif preferred_backend == "vulkan":
        backend_match = 2 if backend == "vulkan" else 0
    else:
        # Auto prefers native modern APIs (D3D12 / Vulkan) over OpenGL
        backend_match = 2 if backend in {"d3d12", "vulkan"} else 1

    if "discrete" in atype:
        hw_tier = 3
    elif "integrated" in atype:
        hw_tier = 2
    else:
        hw_tier = 1

    # On Windows, D3D12 and Vulkan are both first-class; prefer Vulkan/D3D12 cleanly
    api_tiebreak = 2 if backend == "d3d12" else (1 if backend == "vulkan" else 0)
    return (backend_match, hw_tier, api_tiebreak)


def _select_adapter(backend: GpuBackend) -> wgpu.GPUAdapter:
    adapters = wgpu.gpu.enumerate_adapters_sync()
    if not adapters:
        adapter = wgpu.gpu.request_adapter_sync(power_preference="high-performance")
        if adapter is None:
            raise GraphicsError("No compatible GPU adapter found via wgpu")
        return adapter

    if backend in {"d3d12", "vulkan"}:
        filtered = [
            a for a in adapters if str(a.info.get("backend_type", "")).lower() == backend
        ]
        if not filtered:
            available = [
                f"{a.info.get('device')} ({a.info.get('backend_type')})" for a in adapters
            ]
            raise GraphicsError(
                f"Requested GPU backend '{backend}' is not available",
                details={"requested_backend": backend, "available_adapters": available},
            )
        candidates = filtered
    else:
        candidates = list(adapters)

    candidates.sort(key=lambda a: _rank_adapter(a, backend), reverse=True)
    return candidates[0]


class GpuContext:
    """Owns the headless `wgpu` adapter and logical device with zero GUI windows."""

    def __init__(self, adapter: wgpu.GPUAdapter, device: wgpu.GPUDevice) -> None:
        self.adapter = adapter
        self.device = device
        info = adapter.info
        self.info = GpuInfo(
            device=str(info.get("device", "Unknown GPU")),
            vendor=str(info.get("vendor", "Unknown")),
            backend_type=str(info.get("backend_type", "Unknown")),
            adapter_type=str(info.get("adapter_type", "Unknown")),
            driver_info=str(info.get("description", "")),
        )
        logger.debug(
            "Initialized headless wgpu device",
            extra={"hce_fields": self.info.to_dict()},
        )

    @classmethod
    def create(cls, backend: GpuBackend = "auto") -> GpuContext:
        """Create a headless GPU context targeting D3D12/Vulkan on Windows."""
        try:
            adapter = _select_adapter(backend)
            device = adapter.request_device_sync(label="hce_headless_device")
        except GraphicsError:
            raise
        except Exception as exc:
            raise GraphicsError(
                f"Failed to initialize headless wgpu device: {exc}",
                details={"backend": backend},
            ) from exc
        return cls(adapter=adapter, device=device)

    def create_offscreen_target(
        self,
        width: int,
        height: int,
        *,
        sample_count: int = 4,
    ) -> OffscreenTarget:
        """Allocate offscreen RGBA8 (sRGB) color target with optional MSAA and depth24plus."""
        if width < 16 or height < 16:
            raise GraphicsError(f"Offscreen target dimensions must be >= 16, got {width}x{height}")
        if sample_count not in {1, 4}:
            raise GraphicsError(f"Unsupported sample_count {sample_count}; use 1 or 4")

        resolve_tex = self.device.create_texture(
            label="hce_color_resolve",
            size=(width, height, 1),
            sample_count=1,
            dimension=wgpu.TextureDimension.d2,
            format=wgpu.TextureFormat.rgba8unorm_srgb,
            usage=(
                wgpu.TextureUsage.RENDER_ATTACHMENT
                | wgpu.TextureUsage.TEXTURE_BINDING
                | wgpu.TextureUsage.COPY_SRC
            ),
        )
        resolve_view = resolve_tex.create_view()

        gbuffer_resolve_tex = self.device.create_texture(
            label="hce_gbuffer_resolve",
            size=(width, height, 1),
            sample_count=1,
            dimension=wgpu.TextureDimension.d2,
            format=wgpu.TextureFormat.rgba16float,
            usage=wgpu.TextureUsage.RENDER_ATTACHMENT | wgpu.TextureUsage.TEXTURE_BINDING,
        )
        gbuffer_resolve_view = gbuffer_resolve_tex.create_view()

        post_tex = self.device.create_texture(
            label="hce_post_out",
            size=(width, height, 1),
            sample_count=1,
            dimension=wgpu.TextureDimension.d2,
            format=wgpu.TextureFormat.rgba8unorm_srgb,
            usage=wgpu.TextureUsage.RENDER_ATTACHMENT | wgpu.TextureUsage.COPY_SRC,
        )
        post_view = post_tex.create_view()

        if sample_count > 1:
            color_tex = self.device.create_texture(
                label="hce_color_msaa",
                size=(width, height, 1),
                sample_count=sample_count,
                dimension=wgpu.TextureDimension.d2,
                format=wgpu.TextureFormat.rgba8unorm_srgb,
                usage=wgpu.TextureUsage.RENDER_ATTACHMENT,
            )
            color_view = color_tex.create_view()
            gbuffer_color_tex = self.device.create_texture(
                label="hce_gbuffer_msaa",
                size=(width, height, 1),
                sample_count=sample_count,
                dimension=wgpu.TextureDimension.d2,
                format=wgpu.TextureFormat.rgba16float,
                usage=wgpu.TextureUsage.RENDER_ATTACHMENT,
            )
            gbuffer_color_view = gbuffer_color_tex.create_view()
        else:
            color_tex = resolve_tex
            color_view = resolve_view
            gbuffer_color_tex = gbuffer_resolve_tex
            gbuffer_color_view = gbuffer_resolve_view

        depth_tex = self.device.create_texture(
            label="hce_depth",
            size=(width, height, 1),
            sample_count=sample_count,
            dimension=wgpu.TextureDimension.d2,
            format=wgpu.TextureFormat.depth24plus,
            usage=wgpu.TextureUsage.RENDER_ATTACHMENT,
        )
        depth_view = depth_tex.create_view()

        return OffscreenTarget(
            width=width,
            height=height,
            sample_count=sample_count,
            resolve_texture=resolve_tex,
            resolve_view=resolve_view,
            color_texture=color_tex,
            color_view=color_view,
            gbuffer_resolve_texture=gbuffer_resolve_tex,
            gbuffer_resolve_view=gbuffer_resolve_view,
            gbuffer_color_texture=gbuffer_color_tex,
            gbuffer_color_view=gbuffer_color_view,
            post_texture=post_tex,
            post_view=post_view,
            depth_texture=depth_tex,
            depth_view=depth_view,
        )

    def create_shadow_target(self, size: int = 1024) -> tuple[wgpu.GPUTexture, wgpu.GPUTextureView]:
        """Allocate a `depth32float` shadow map texture and view."""
        if size < 64:
            raise GraphicsError(f"Shadow map size must be >= 64, got {size}")
        tex = self.device.create_texture(
            label="hce_shadow_map",
            size=(size, size, 1),
            sample_count=1,
            dimension=wgpu.TextureDimension.d2,
            format=wgpu.TextureFormat.depth32float,
            usage=wgpu.TextureUsage.RENDER_ATTACHMENT | wgpu.TextureUsage.TEXTURE_BINDING,
        )
        return tex, tex.create_view()

    def create_rgba_texture(
        self,
        rgba: NDArray[np.uint8],
        *,
        srgb: bool = True,
        label: str = "hce_texture",
    ) -> tuple[wgpu.GPUTexture, wgpu.GPUTextureView]:
        """Upload an (H, W, 4) uint8 RGBA image to a sampled GPU texture."""
        arr = np.ascontiguousarray(rgba, dtype=np.uint8)
        if arr.ndim != 3 or arr.shape[2] != 4:
            raise GraphicsError(f"Expected (H, W, 4) uint8 RGBA image, got {arr.shape}")
        height, width, _ = arr.shape
        fmt = wgpu.TextureFormat.rgba8unorm_srgb if srgb else wgpu.TextureFormat.rgba8unorm
        tex = self.device.create_texture(
            label=label,
            size=(width, height, 1),
            sample_count=1,
            dimension=wgpu.TextureDimension.d2,
            format=fmt,
            usage=wgpu.TextureUsage.TEXTURE_BINDING | wgpu.TextureUsage.COPY_DST,
        )
        self.device.queue.write_texture(
            {"texture": tex, "mip_level": 0, "origin": (0, 0, 0)},
            arr,
            {"offset": 0, "bytes_per_row": width * 4, "rows_per_image": height},
            (width, height, 1),
        )
        return tex, tex.create_view()

    def read_rgba_texture(
        self,
        texture: wgpu.GPUTexture,
        width: int,
        height: int,
    ) -> NDArray[np.uint8]:
        """Read back an RGBA8 GPU texture synchronously into a contiguous (H, W, 4) uint8 array."""
        raw: Any = self.device.queue.read_texture(
            {"texture": texture, "mip_level": 0, "origin": (0, 0, 0)},
            {"offset": 0, "bytes_per_row": width * 4, "rows_per_image": height},
            (width, height, 1),
        )
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 4)).copy()
        return arr
