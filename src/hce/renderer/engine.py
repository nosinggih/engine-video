"""Headless stylized 3D & hybrid 2D/3D renderer powered by `wgpu` + `pycairo`."""

from __future__ import annotations

import struct
import time as time_mod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import wgpu
from numpy.typing import NDArray
from PIL import Image

from hce.core.config import GpuBackend
from hce.core.errors import RenderError
from hce.core.math3d import Mat4Array
from hce.graphics import (
    VERTEX_STRIDE_BYTES,
    GpuContext,
    GpuInfo,
    GpuMesh,
    create_uniform_buffer,
    upload_mesh,
)
from hce.hybrid2d import billboard_world_matrix, composite_hybrid_layers, render_2d_layer
from hce.renderer.camera import (
    FramingDiagnostic,
    analyze_bounds_framing,
    camera_matrices,
    mat4_to_wgsl_bytes,
)
from hce.renderer.choreography import resolve_active_shot
from hce.renderer.lights import (
    compute_directional_shadow_vp,
    resolve_lighting,
    srgb_to_linear_rgb,
)
from hce.renderer.postprocess import apply_post_process
from hce.renderer.shaders import (
    INVERTED_HULL_WGSL,
    LINE_ART_WGSL,
    SHADOW_WGSL,
    STYLIZED_MAIN_WGSL,
)
from hce.scene.graph import EvaluatedObject, Scene
from hce.scene.schema import CameraSpec, MaterialSpec

_STYLE_TO_ID: dict[str, float] = {
    "flat": 0.0,
    "gradient": 1.0,
    "toon": 2.0,
}

_FOG_MODE_TO_ID: dict[str, float] = {
    "linear": 1.0,
    "exp": 2.0,
    "exp2": 3.0,
}


@dataclass(frozen=True, slots=True)
class RenderConfig:
    """Configuration for a headless frame render."""

    width: int | None = None
    height: int | None = None
    samples: int = 4
    shadows: bool = True
    shadow_map_size: int = 1024
    camera_id: str | None = None
    time: float = 0.0
    base_dir: Path | None = None


@dataclass(frozen=True, slots=True)
class RenderResult:
    """Headless rendered RGBA8 frame with hardware info and AI framing diagnostics."""

    image: NDArray[np.uint8]
    width: int
    height: int
    time: float
    camera_id: str
    gpu: GpuInfo
    render_ms: float
    framing: list[FramingDiagnostic]
    warnings: list[str]

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "time": self.time,
            "camera_id": self.camera_id,
            "render_ms": round(self.render_ms, 2),
            "gpu": self.gpu.to_dict(),
            "visible_objects_in_frustum": sum(1 for f in self.framing if f.in_frustum),
            "total_evaluated_meshes": len(self.framing),
            "framing": [f.to_dict() for f in self.framing],
            "warnings": list(self.warnings),
        }


def _normal_matrix_mat4(world_matrix: Mat4Array) -> Mat4Array:
    """Compute 4x4 matrix containing inverse-transpose upper 3x3 for normal transformation."""
    linear = world_matrix[:3, :3]
    det = float(np.linalg.det(linear))
    normal_3x3 = np.linalg.inv(linear).T if abs(det) > 1e-12 else linear
    mat = np.eye(4, dtype=np.float64)
    mat[:3, :3] = normal_3x3
    return mat


def _pack_vec4(x: float, y: float, z: float, w: float) -> bytes:
    return struct.pack("<4f", float(x), float(y), float(z), float(w))


def _resolve_camera(
    evaluated_cameras: dict[str, CameraSpec],
    active_camera_id: str | None,
    camera_id: str | None,
) -> tuple[CameraSpec, str | None]:
    if camera_id is not None:
        if camera_id not in evaluated_cameras:
            raise RenderError(
                f"Camera '{camera_id}' not found in scene",
                details={
                    "camera_id": camera_id,
                    "available_cameras": list(evaluated_cameras.keys()),
                },
            )
        return evaluated_cameras[camera_id], None

    if active_camera_id is not None and active_camera_id in evaluated_cameras:
        return evaluated_cameras[active_camera_id], None
    if evaluated_cameras:
        return next(iter(evaluated_cameras.values())), None

    default_cam = CameraSpec(
        id="_default_camera",
        name="Default Camera",
        projection="perspective",
        position=(0.0, 2.5, 6.5),
        target=(0.0, 0.5, 0.0),
        fov_deg=45.0,
    )
    return default_cam, "No camera defined in scene; using automatic default perspective camera."


class HeadlessRenderer:
    """Offscreen multi-pass stylized 3D + Line-Art + Hybrid 2D/3D renderer."""

    def __init__(self, ctx: GpuContext | None = None, *, backend: GpuBackend = "auto") -> None:
        self.ctx = ctx if ctx is not None else GpuContext.create(backend=backend)
        self._device = self.ctx.device

        # Shared samplers & fallback 1x1 white albedo texture
        self._albedo_sampler = self._device.create_sampler(
            label="hce_albedo_sampler",
            mag_filter=wgpu.FilterMode.linear,
            min_filter=wgpu.FilterMode.linear,
            address_mode_u=wgpu.AddressMode.repeat,
            address_mode_v=wgpu.AddressMode.repeat,
        )
        self._albedo_clamp_sampler = self._device.create_sampler(
            label="hce_albedo_clamp_sampler",
            mag_filter=wgpu.FilterMode.linear,
            min_filter=wgpu.FilterMode.linear,
            address_mode_u=wgpu.AddressMode.clamp_to_edge,
            address_mode_v=wgpu.AddressMode.clamp_to_edge,
        )
        self._post_sampler = self._device.create_sampler(
            label="hce_post_sampler",
            mag_filter=wgpu.FilterMode.nearest,
            min_filter=wgpu.FilterMode.nearest,
            address_mode_u=wgpu.AddressMode.clamp_to_edge,
            address_mode_v=wgpu.AddressMode.clamp_to_edge,
        )
        self._shadow_sampler = self._device.create_sampler(
            label="hce_shadow_sampler",
            mag_filter=wgpu.FilterMode.linear,
            min_filter=wgpu.FilterMode.linear,
            compare=wgpu.CompareFunction.less_equal,
        )
        white_pixel = np.array([[[255, 255, 255, 255]]], dtype=np.uint8)
        self._white_tex, self._white_view = self.ctx.create_rgba_texture(
            white_pixel, srgb=True, label="hce_default_white"
        )
        self._white_linear_tex, self._white_linear_view = self.ctx.create_rgba_texture(
            white_pixel, srgb=False, label="hce_default_white_linear"
        )
        flat_normal_pixel = np.array([[[128, 128, 255, 255]]], dtype=np.uint8)
        self._flat_normal_tex, self._flat_normal_view = self.ctx.create_rgba_texture(
            flat_normal_pixel, srgb=False, label="hce_default_flat_normal"
        )

        # Shader modules
        self._shadow_shader = self._device.create_shader_module(
            label="hce_shadow_shader", code=SHADOW_WGSL
        )
        self._hull_shader = self._device.create_shader_module(
            label="hce_inverted_hull_shader", code=INVERTED_HULL_WGSL
        )
        self._main_shader = self._device.create_shader_module(
            label="hce_stylized_main_shader", code=STYLIZED_MAIN_WGSL
        )
        self._line_art_shader = self._device.create_shader_module(
            label="hce_line_art_shader", code=LINE_ART_WGSL
        )

        # Bind group layouts
        self._shadow_scene_bgl = self._device.create_bind_group_layout(
            entries=[
                {
                    "binding": 0,
                    "visibility": wgpu.ShaderStage.VERTEX,
                    "buffer": {"type": wgpu.BufferBindingType.uniform},
                }
            ]
        )
        self._shadow_obj_bgl = self._device.create_bind_group_layout(
            entries=[
                {
                    "binding": 0,
                    "visibility": wgpu.ShaderStage.VERTEX,
                    "buffer": {"type": wgpu.BufferBindingType.uniform},
                }
            ]
        )
        self._hull_scene_bgl = self._device.create_bind_group_layout(
            entries=[
                {
                    "binding": 0,
                    "visibility": wgpu.ShaderStage.VERTEX | wgpu.ShaderStage.FRAGMENT,
                    "buffer": {"type": wgpu.BufferBindingType.uniform},
                }
            ]
        )
        self._main_scene_bgl = self._device.create_bind_group_layout(
            entries=[
                {
                    "binding": 0,
                    "visibility": wgpu.ShaderStage.VERTEX | wgpu.ShaderStage.FRAGMENT,
                    "buffer": {"type": wgpu.BufferBindingType.uniform},
                },
                {
                    "binding": 1,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {
                        "sample_type": wgpu.TextureSampleType.depth,
                        "view_dimension": wgpu.TextureViewDimension.d2,
                    },
                },
                {
                    "binding": 2,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "sampler": {"type": wgpu.SamplerBindingType.comparison},
                },
            ]
        )
        self._main_obj_bgl = self._device.create_bind_group_layout(
            entries=[
                {
                    "binding": 0,
                    "visibility": wgpu.ShaderStage.VERTEX | wgpu.ShaderStage.FRAGMENT,
                    "buffer": {"type": wgpu.BufferBindingType.uniform},
                },
                {
                    "binding": 1,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {
                        "sample_type": wgpu.TextureSampleType.float,
                        "view_dimension": wgpu.TextureViewDimension.d2,
                    },
                },
                {
                    "binding": 2,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "sampler": {"type": wgpu.SamplerBindingType.filtering},
                },
                {
                    "binding": 3,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {
                        "sample_type": wgpu.TextureSampleType.float,
                        "view_dimension": wgpu.TextureViewDimension.d2,
                    },
                },
                {
                    "binding": 4,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {
                        "sample_type": wgpu.TextureSampleType.float,
                        "view_dimension": wgpu.TextureViewDimension.d2,
                    },
                },
            ]
        )
        self._line_art_bgl = self._device.create_bind_group_layout(
            entries=[
                {
                    "binding": 0,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "buffer": {"type": wgpu.BufferBindingType.uniform},
                },
                {
                    "binding": 1,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {
                        "sample_type": wgpu.TextureSampleType.float,
                        "view_dimension": wgpu.TextureViewDimension.d2,
                    },
                },
                {
                    "binding": 2,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {
                        "sample_type": wgpu.TextureSampleType.float,
                        "view_dimension": wgpu.TextureViewDimension.d2,
                    },
                },
                {
                    "binding": 3,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "sampler": {"type": wgpu.SamplerBindingType.filtering},
                },
            ]
        )

        self._vertex_buffers_layout: list[dict[str, Any]] = [
            {
                "array_stride": VERTEX_STRIDE_BYTES,
                "step_mode": wgpu.VertexStepMode.vertex,
                "attributes": [
                    {"format": wgpu.VertexFormat.float32x3, "offset": 0, "shader_location": 0},
                    {"format": wgpu.VertexFormat.float32x3, "offset": 12, "shader_location": 1},
                    {"format": wgpu.VertexFormat.float32x2, "offset": 24, "shader_location": 2},
                ],
            }
        ]

        # Pass 1: Shadow pipeline
        self._shadow_pipeline = self._device.create_render_pipeline(
            label="hce_shadow_pipeline",
            layout=self._device.create_pipeline_layout(
                bind_group_layouts=[self._shadow_scene_bgl, self._shadow_obj_bgl]
            ),
            vertex={
                "module": self._shadow_shader,
                "entry_point": "vs_shadow",
                "buffers": self._vertex_buffers_layout,
            },
            primitive={
                "topology": wgpu.PrimitiveTopology.triangle_list,
                "front_face": wgpu.FrontFace.ccw,
                "cull_mode": wgpu.CullMode.none,
            },
            depth_stencil={
                "format": wgpu.TextureFormat.depth32float,
                "depth_write_enabled": True,
                "depth_compare": wgpu.CompareFunction.less,
                "depth_bias": 2,
                "depth_bias_slope_scale": 2.0,
            },
            multisample={"count": 1},
        )

        # Pass 3: Fullscreen stylized line-art pipeline
        self._line_art_pipeline = self._device.create_render_pipeline(
            label="hce_line_art_pipeline",
            layout=self._device.create_pipeline_layout(bind_group_layouts=[self._line_art_bgl]),
            vertex={"module": self._line_art_shader, "entry_point": "vs_fullscreen"},
            fragment={
                "module": self._line_art_shader,
                "entry_point": "fs_line_art",
                "targets": [{"format": wgpu.TextureFormat.rgba8unorm_srgb}],
            },
            primitive={"topology": wgpu.PrimitiveTopology.triangle_list},
            multisample={"count": 1},
        )

        self._main_pipelines: dict[tuple[int, bool], wgpu.GPURenderPipeline] = {}
        self._hull_pipelines: dict[int, wgpu.GPURenderPipeline] = {}
        self._layer2d_cache: dict[tuple[str, int, int], NDArray[np.uint8]] = {}
        self._target_cache: dict[tuple[int, int, int], Any] = {}
        self._shadow_cache: dict[int, tuple[wgpu.GPUTexture, wgpu.GPUTextureView]] = {}
        self._tex_cache: dict[str, tuple[wgpu.GPUTexture, wgpu.GPUTextureView]] = {}

    def _get_hull_pipeline(self, *, sample_count: int) -> wgpu.GPURenderPipeline:
        if sample_count in self._hull_pipelines:
            return self._hull_pipelines[sample_count]

        pipeline = self._device.create_render_pipeline(
            label=f"hce_hull_pipeline_s{sample_count}",
            layout=self._device.create_pipeline_layout(
                bind_group_layouts=[self._hull_scene_bgl, self._shadow_obj_bgl]
            ),
            vertex={
                "module": self._hull_shader,
                "entry_point": "vs_hull",
                "buffers": self._vertex_buffers_layout,
            },
            fragment={
                "module": self._hull_shader,
                "entry_point": "fs_hull",
                "targets": [
                    {"format": wgpu.TextureFormat.rgba8unorm_srgb},
                    {"format": wgpu.TextureFormat.rgba16float, "write_mask": 0},
                ],
            },
            primitive={
                "topology": wgpu.PrimitiveTopology.triangle_list,
                "front_face": wgpu.FrontFace.ccw,
                "cull_mode": wgpu.CullMode.front,
            },
            depth_stencil={
                "format": wgpu.TextureFormat.depth24plus,
                "depth_write_enabled": True,
                "depth_compare": wgpu.CompareFunction.less,
            },
            multisample={"count": sample_count},
        )
        self._hull_pipelines[sample_count] = pipeline
        return pipeline

    def _get_main_pipeline(
        self, *, sample_count: int, transparent: bool
    ) -> wgpu.GPURenderPipeline:
        key = (sample_count, transparent)
        if key in self._main_pipelines:
            return self._main_pipelines[key]

        color_target: dict[str, Any] = {"format": wgpu.TextureFormat.rgba8unorm_srgb}
        gbuf_target: dict[str, Any] = {"format": wgpu.TextureFormat.rgba16float}
        if transparent:
            color_target["blend"] = {
                "color": {
                    "src_factor": wgpu.BlendFactor.src_alpha,
                    "dst_factor": wgpu.BlendFactor.one_minus_src_alpha,
                    "operation": wgpu.BlendOperation.add,
                },
                "alpha": {
                    "src_factor": wgpu.BlendFactor.one,
                    "dst_factor": wgpu.BlendFactor.one_minus_src_alpha,
                    "operation": wgpu.BlendOperation.add,
                },
            }
            gbuf_target["write_mask"] = 0

        pipeline = self._device.create_render_pipeline(
            label=f"hce_main_pipeline_s{sample_count}_{'alpha' if transparent else 'opaque'}",
            layout=self._device.create_pipeline_layout(
                bind_group_layouts=[self._main_scene_bgl, self._main_obj_bgl]
            ),
            vertex={
                "module": self._main_shader,
                "entry_point": "vs_main",
                "buffers": self._vertex_buffers_layout,
            },
            fragment={
                "module": self._main_shader,
                "entry_point": "fs_main",
                "targets": [color_target, gbuf_target],
            },
            primitive={
                "topology": wgpu.PrimitiveTopology.triangle_list,
                "front_face": wgpu.FrontFace.ccw,
                "cull_mode": wgpu.CullMode.none,
            },
            depth_stencil={
                "format": wgpu.TextureFormat.depth24plus,
                "depth_write_enabled": not transparent,
                "depth_compare": wgpu.CompareFunction.less,
            },
            multisample={"count": sample_count},
        )
        self._main_pipelines[key] = pipeline
        return pipeline

    def _load_material_texture(
        self,
        texture_path: str | None,
        base_dir: Path | None,
        cache: dict[str, tuple[wgpu.GPUTexture, wgpu.GPUTextureView]],
        *,
        srgb: bool = True,
        fallback_view: wgpu.GPUTextureView | None = None,
    ) -> tuple[wgpu.GPUTextureView, bool]:
        if not texture_path:
            return (fallback_view if fallback_view is not None else self._white_view), False

        path = Path(texture_path)
        if not path.is_absolute() and base_dir is not None:
            path = (base_dir / path).resolve()
        key = f"{'srgb' if srgb else 'lin'}::{path}"
        if key in cache:
            return cache[key][1], True

        if not path.exists():
            raise RenderError(
                f"Material texture file not found: '{path}'",
                details={"texture_path": texture_path, "resolved_path": str(path)},
            )
        try:
            with Image.open(path) as img:
                rgba = np.asarray(img.convert("RGBA"), dtype=np.uint8)
        except Exception as exc:
            raise RenderError(
                f"Failed to load texture image '{path}': {exc}",
                details={"texture_path": str(path)},
            ) from exc

        tex, view = self.ctx.create_rgba_texture(rgba, srgb=srgb, label=f"tex_{path.name}")
        cache[key] = (tex, view)
        return view, True

    def render(self, scene: Scene, config: RenderConfig | None = None) -> RenderResult:
        """Render a deterministic stylized 3D + Line-Art + Hybrid 2D/3D frame offscreen."""
        t0 = time_mod.perf_counter()
        cfg = config if config is not None else RenderConfig()
        spec = scene.to_spec()

        width = cfg.width if cfg.width is not None else spec.resolution[0]
        height = cfg.height if cfg.height is not None else spec.resolution[1]
        evaluated = scene.evaluate(time=cfg.time, base_dir=cfg.base_dir)
        active_shot, fade_black = resolve_active_shot(spec.shots, cfg.time)
        effective_cam_id = (
            cfg.camera_id
            if cfg.camera_id is not None
            else (active_shot.camera_id if active_shot is not None else None)
        )
        camera, cam_warning = _resolve_camera(
            evaluated.cameras, spec.active_camera_id, effective_cam_id
        )

        warnings: list[str] = []
        if cam_warning:
            warnings.append(cam_warning)

        _, _, view_proj = camera_matrices(camera, width, height)
        lighting = resolve_lighting(spec.lights)
        shadows_enabled = cfg.shadows and lighting.cast_shadows
        light_vp = compute_directional_shadow_vp(
            lighting.key_dir_to_light, evaluated.world_bounds
        )

        # Check active 2D layers (background vs foreground)
        bg_2d_specs = [
            ly
            for ly in spec.layers_2d
            if ly.visible and ly.opacity > 0.0 and ly.placement == "background"
        ]
        fg_2d_specs = [
            ly
            for ly in spec.layers_2d
            if ly.visible and ly.opacity > 0.0 and ly.placement == "foreground"
        ]
        has_bg_2d = len(bg_2d_specs) > 0

        target_key = (width, height, cfg.samples)
        target = self._target_cache.get(target_key)
        if target is None:
            target = self.ctx.create_offscreen_target(width, height, sample_count=cfg.samples)
            self._target_cache[target_key] = target

        shadow_pair = self._shadow_cache.get(cfg.shadow_map_size)
        if shadow_pair is None:
            shadow_pair = self.ctx.create_shadow_target(size=cfg.shadow_map_size)
            self._shadow_cache[cfg.shadow_map_size] = shadow_pair
        _shadow_tex, shadow_view = shadow_pair

        materials = {m.id: m for m in spec.materials}
        default_mat = MaterialSpec(
            id="_default_mat",
            style="toon",
            base_color=(0.78, 0.80, 0.86, 1.0),
            toon_steps=3,
        )

        tex_cache = self._tex_cache
        opaque_draws: list[tuple[GpuMesh, wgpu.GPUBindGroup, wgpu.GPUBindGroup, bool, bool]] = []
        transparent_draws: list[tuple[float, GpuMesh, wgpu.GPUBindGroup]] = []
        framing: list[FramingDiagnostic] = []

        cam_pos_arr = np.array(camera.position, dtype=np.float64)
        obj_index_counter = 0

        for oid in evaluated.order:
            eobj: EvaluatedObject = evaluated.objects[oid]
            if not eobj.visible or eobj.mesh is None:
                continue

            if eobj.world_bounds is not None:
                diag = analyze_bounds_framing(eobj.id, eobj.world_bounds, view_proj)
                framing.append(diag)
                if not diag.in_frustum:
                    warnings.append(f"Object '{eobj.id}' is outside the active camera frustum.")

            mat_spec = (
                materials[eobj.material_id]
                if eobj.material_id is not None and eobj.material_id in materials
                else default_mat
            )
            gpu_mesh = upload_mesh(self.ctx, eobj.mesh, label=eobj.id)
            tex_path = mat_spec.texture_path
            if tex_path is None and mat_spec.asset_id is not None:
                from hce.assets.registry import AssetRegistry

                if mat_spec.assets_root is not None:
                    a_root = Path(mat_spec.assets_root)
                    if not a_root.is_absolute() and cfg.base_dir is not None:
                        a_root = (cfg.base_dir / a_root).resolve()
                else:
                    a_root = (
                        (cfg.base_dir / "assets").resolve()
                        if cfg.base_dir is not None
                        else Path("assets").resolve()
                    )
                _meta, resolved_tex = AssetRegistry(a_root).resolve(mat_spec.asset_id)
                tex_path = str(resolved_tex)

            tex_view, has_tex = self._load_material_texture(
                tex_path, cfg.base_dir, tex_cache, srgb=True, fallback_view=self._white_view
            )
            normal_view, has_normal_map = self._load_material_texture(
                mat_spec.normal_map_path,
                cfg.base_dir,
                tex_cache,
                srgb=False,
                fallback_view=self._flat_normal_view,
            )
            roughness_view, _has_rough_map = self._load_material_texture(
                mat_spec.roughness_map_path,
                cfg.base_dir,
                tex_cache,
                srgb=False,
                fallback_view=self._white_linear_view,
            )
            albedo_sampler = (
                self._albedo_clamp_sampler
                if (mat_spec.texture_wrap == "clamp" or eobj.is_image_card)
                else self._albedo_sampler
            )

            draw_world_matrix = (
                billboard_world_matrix(
                    eobj.world_matrix, camera.position, mode=eobj.billboard_mode
                )
                if eobj.billboard_mode is not None
                else eobj.world_matrix
            )

            base_lin = srgb_to_linear_rgb(mat_spec.base_color)
            alpha = float(mat_spec.base_color[3]) * float(mat_spec.opacity)
            if mat_spec.secondary_color is not None:
                sec_lin = srgb_to_linear_rgb(mat_spec.secondary_color)
                rim_strength = 0.45
            else:
                sec_lin = (
                    min(1.0, base_lin[0] * 1.35 + 0.08),
                    min(1.0, base_lin[1] * 1.35 + 0.08),
                    min(1.0, base_lin[2] * 1.35 + 0.08),
                )
                rim_strength = 0.35

            grad_min_y = eobj.world_bounds.min_point[1] if eobj.world_bounds else 0.0
            grad_max_y = eobj.world_bounds.max_point[1] if eobj.world_bounds else 1.0

            obj_index_counter += 1
            obj_id_norm = (obj_index_counter / 64.0) if eobj.outline_enabled else 0.0

            model_bytes = mat4_to_wgsl_bytes(draw_world_matrix)
            normal_bytes = mat4_to_wgsl_bytes(_normal_matrix_mat4(draw_world_matrix))

            receive_fog = mat_spec.receive_fog and (
                spec.fog.affect_backdrops or not eobj.is_backdrop_plane
            )
            obj_uniform_bytes = (
                model_bytes
                + normal_bytes
                + _pack_vec4(base_lin[0], base_lin[1], base_lin[2], alpha)
                + _pack_vec4(sec_lin[0], sec_lin[1], sec_lin[2], rim_strength)
                + _pack_vec4(
                    _STYLE_TO_ID.get(mat_spec.style, 2.0),
                    float(mat_spec.toon_steps),
                    1.0 if has_tex else 0.0,
                    grad_min_y,
                )
                + _pack_vec4(grad_max_y, 0.75, 1.0, obj_id_norm)
                + _pack_vec4(
                    1.0 if has_normal_map else 0.0,
                    float(mat_spec.normal_strength),
                    float(mat_spec.roughness),
                    1.0 if receive_fog else 0.0,
                )
            )
            obj_ubuf = create_uniform_buffer(self.ctx, obj_uniform_bytes, label=f"{eobj.id}_u")
            main_obj_bg = self._device.create_bind_group(
                layout=self._main_obj_bgl,
                entries=[
                    {"binding": 0, "resource": {"buffer": obj_ubuf}},
                    {"binding": 1, "resource": tex_view},
                    {"binding": 2, "resource": albedo_sampler},
                    {"binding": 3, "resource": normal_view},
                    {"binding": 4, "resource": roughness_view},
                ],
            )

            if alpha < 0.999 or (has_tex and mat_spec.opacity < 1.0):
                dist_sq = float(
                    np.sum((np.array(eobj.world_position, dtype=np.float64) - cam_pos_arr) ** 2)
                )
                transparent_draws.append((dist_sq, gpu_mesh, main_obj_bg))
            else:
                shadow_ubuf = create_uniform_buffer(self.ctx, model_bytes, label=f"{eobj.id}_su")
                shadow_obj_bg = self._device.create_bind_group(
                    layout=self._shadow_obj_bgl,
                    entries=[{"binding": 0, "resource": {"buffer": shadow_ubuf}}],
                )
                cast_shadow = eobj.billboard_mode is None
                opaque_draws.append(
                    (gpu_mesh, main_obj_bg, shadow_obj_bg, eobj.outline_enabled, cast_shadow)
                )

        transparent_draws.sort(key=lambda item: item[0], reverse=True)

        # Scene uniforms
        shadow_scene_ubuf = create_uniform_buffer(
            self.ctx, mat4_to_wgsl_bytes(light_vp), label="shadow_scene_u"
        )
        shadow_scene_bg = self._device.create_bind_group(
            layout=self._shadow_scene_bgl,
            entries=[{"binding": 0, "resource": {"buffer": shadow_scene_ubuf}}],
        )

        scene_uniform_bytes = (
            mat4_to_wgsl_bytes(view_proj)
            + mat4_to_wgsl_bytes(light_vp)
            + _pack_vec4(
                camera.position[0],
                camera.position[1],
                camera.position[2],
                1.0 if shadows_enabled else 0.0,
            )
            + _pack_vec4(
                lighting.key_dir_to_light[0],
                lighting.key_dir_to_light[1],
                lighting.key_dir_to_light[2],
                lighting.key_intensity,
            )
            + _pack_vec4(
                lighting.key_color_linear[0],
                lighting.key_color_linear[1],
                lighting.key_color_linear[2],
                0.0025,
            )
            + _pack_vec4(
                lighting.ambient_color_linear[0],
                lighting.ambient_color_linear[1],
                lighting.ambient_color_linear[2],
                lighting.ambient_intensity,
            )
            + _pack_vec4(
                lighting.shadow_tint_linear[0],
                lighting.shadow_tint_linear[1],
                lighting.shadow_tint_linear[2],
                lighting.shadow_strength,
            )
            + _pack_vec4(
                lighting.point_position[0],
                lighting.point_position[1],
                lighting.point_position[2],
                lighting.point_intensity,
            )
            + _pack_vec4(
                lighting.point_color_linear[0],
                lighting.point_color_linear[1],
                lighting.point_color_linear[2],
                lighting.point_radius,
            )
            + _pack_vec4(
                lighting.spot_position[0],
                lighting.spot_position[1],
                lighting.spot_position[2],
                lighting.spot_intensity,
            )
            + _pack_vec4(
                lighting.spot_direction[0],
                lighting.spot_direction[1],
                lighting.spot_direction[2],
                lighting.spot_radius,
            )
            + _pack_vec4(
                lighting.spot_color_linear[0],
                lighting.spot_color_linear[1],
                lighting.spot_color_linear[2],
                lighting.spot_cos_inner,
            )
            + _pack_vec4(
                *srgb_to_linear_rgb(spec.fog.color),
                _FOG_MODE_TO_ID.get(spec.fog.mode, 1.0) if spec.fog.enabled else 0.0,
            )
            + _pack_vec4(
                float(spec.fog.start),
                float(spec.fog.end),
                float(spec.fog.density),
                float(spec.fog.height_falloff),
            )
            + _pack_vec4(
                lighting.spot_cos_outer,
                float(spec.fog.height_base),
                0.0,
                0.0,
            )
        )
        main_scene_ubuf = create_uniform_buffer(
            self.ctx, scene_uniform_bytes, label="main_scene_u"
        )
        main_scene_bg = self._device.create_bind_group(
            layout=self._main_scene_bgl,
            entries=[
                {"binding": 0, "resource": {"buffer": main_scene_ubuf}},
                {"binding": 1, "resource": shadow_view},
                {"binding": 2, "resource": self._shadow_sampler},
            ],
        )

        encoder = self._device.create_command_encoder(label="hce_frame_encoder")

        # Pass 1: Shadow Depth Pass
        shadow_pass = encoder.begin_render_pass(
            label="hce_shadow_pass",
            color_attachments=[],
            depth_stencil_attachment={
                "view": shadow_view,
                "depth_clear_value": 1.0,
                "depth_load_op": wgpu.LoadOp.clear,
                "depth_store_op": wgpu.StoreOp.store,
            },
        )
        if shadows_enabled and opaque_draws:
            shadow_pass.set_pipeline(self._shadow_pipeline)
            shadow_pass.set_bind_group(0, shadow_scene_bg)
            for gpu_mesh, _main_bg, shadow_obj_bg, _outline, cast_shadow in opaque_draws:
                if not cast_shadow:
                    continue
                shadow_pass.set_bind_group(1, shadow_obj_bg)
                shadow_pass.set_vertex_buffer(0, gpu_mesh.vertex_buffer)
                shadow_pass.set_index_buffer(gpu_mesh.index_buffer, wgpu.IndexFormat.uint32)
                shadow_pass.draw_indexed(gpu_mesh.index_count)
        shadow_pass.end()

        # Pass 2: Main Stylized 3D + G-buffer Pass
        if has_bg_2d:
            clear_rgba = (0.0, 0.0, 0.0, 0.0)
        else:
            bg_lin = srgb_to_linear_rgb(spec.background_color)
            clear_rgba = (bg_lin[0], bg_lin[1], bg_lin[2], float(spec.background_color[3]))

        color_att: dict[str, Any] = {
            "view": target.color_view,
            "clear_value": clear_rgba,
            "load_op": wgpu.LoadOp.clear,
            "store_op": wgpu.StoreOp.store,
        }
        gbuf_att: dict[str, Any] = {
            "view": target.gbuffer_color_view,
            "clear_value": (0.0, 0.0, 1.0, 0.0),
            "load_op": wgpu.LoadOp.clear,
            "store_op": wgpu.StoreOp.store,
        }
        if cfg.samples > 1:
            color_att["resolve_target"] = target.resolve_view
            gbuf_att["resolve_target"] = target.gbuffer_resolve_view

        main_pass = encoder.begin_render_pass(
            label="hce_main_3d_pass",
            color_attachments=[color_att, gbuf_att],
            depth_stencil_attachment={
                "view": target.depth_view,
                "depth_clear_value": 1.0,
                "depth_load_op": wgpu.LoadOp.clear,
                "depth_store_op": wgpu.StoreOp.store,
            },
        )

        # Optional inverted-hull pass for bold comic contours
        if spec.line_art.enabled and spec.line_art.use_inverted_hull and opaque_draws:
            ink_lin = srgb_to_linear_rgb(spec.line_art.color)
            hull_scene_bytes = (
                mat4_to_wgsl_bytes(view_proj)
                + _pack_vec4(ink_lin[0], ink_lin[1], ink_lin[2], float(spec.line_art.color[3]))
                + _pack_vec4(spec.line_art.hull_width, 0.0, 0.0, 0.0)
            )
            hull_scene_ubuf = create_uniform_buffer(self.ctx, hull_scene_bytes, label="hull_u")
            hull_scene_bg = self._device.create_bind_group(
                layout=self._hull_scene_bgl,
                entries=[{"binding": 0, "resource": {"buffer": hull_scene_ubuf}}],
            )
            main_pass.set_pipeline(self._get_hull_pipeline(sample_count=cfg.samples))
            main_pass.set_bind_group(0, hull_scene_bg)
            for gpu_mesh, _main_bg, shadow_obj_bg, outline_en, _cast_s in opaque_draws:
                if not outline_en:
                    continue
                main_pass.set_bind_group(1, shadow_obj_bg)
                main_pass.set_vertex_buffer(0, gpu_mesh.vertex_buffer)
                main_pass.set_index_buffer(gpu_mesh.index_buffer, wgpu.IndexFormat.uint32)
                main_pass.draw_indexed(gpu_mesh.index_count)

        if opaque_draws:
            opaque_pipe = self._get_main_pipeline(sample_count=cfg.samples, transparent=False)
            main_pass.set_pipeline(opaque_pipe)
            main_pass.set_bind_group(0, main_scene_bg)
            for gpu_mesh, main_obj_bg, _shadow_bg, _outline, _cast_s in opaque_draws:
                main_pass.set_bind_group(1, main_obj_bg)
                main_pass.set_vertex_buffer(0, gpu_mesh.vertex_buffer)
                main_pass.set_index_buffer(gpu_mesh.index_buffer, wgpu.IndexFormat.uint32)
                main_pass.draw_indexed(gpu_mesh.index_count)

        if transparent_draws:
            alpha_pipe = self._get_main_pipeline(sample_count=cfg.samples, transparent=True)
            main_pass.set_pipeline(alpha_pipe)
            main_pass.set_bind_group(0, main_scene_bg)
            for _dist_sq, gpu_mesh, main_obj_bg in transparent_draws:
                main_pass.set_bind_group(1, main_obj_bg)
                main_pass.set_vertex_buffer(0, gpu_mesh.vertex_buffer)
                main_pass.set_index_buffer(gpu_mesh.index_buffer, wgpu.IndexFormat.uint32)
                main_pass.draw_indexed(gpu_mesh.index_count)

        main_pass.end()

        # Pass 3: Stylized Screen-Space Line-Art Pass (optional)
        readback_tex = target.resolve_texture
        if spec.line_art.enabled:
            ink_lin = srgb_to_linear_rgb(spec.line_art.color)
            la_bytes = _pack_vec4(
                ink_lin[0], ink_lin[1], ink_lin[2], float(spec.line_art.color[3])
            ) + _pack_vec4(
                spec.line_art.thickness,
                spec.line_art.depth_threshold,
                spec.line_art.normal_threshold,
                0.0,
            )
            la_ubuf = create_uniform_buffer(self.ctx, la_bytes, label="line_art_u")
            la_bg = self._device.create_bind_group(
                layout=self._line_art_bgl,
                entries=[
                    {"binding": 0, "resource": {"buffer": la_ubuf}},
                    {"binding": 1, "resource": target.resolve_view},
                    {"binding": 2, "resource": target.gbuffer_resolve_view},
                    {"binding": 3, "resource": self._post_sampler},
                ],
            )
            la_pass = encoder.begin_render_pass(
                label="hce_line_art_pass",
                color_attachments=[
                    {
                        "view": target.post_view,
                        "clear_value": (0.0, 0.0, 0.0, 0.0),
                        "load_op": wgpu.LoadOp.clear,
                        "store_op": wgpu.StoreOp.store,
                    }
                ],
            )
            la_pass.set_pipeline(self._line_art_pipeline)
            la_pass.set_bind_group(0, la_bg)
            la_pass.draw(3)
            la_pass.end()
            readback_tex = target.post_texture

        self._device.queue.submit([encoder.finish()])
        rgba = self.ctx.read_rgba_texture(readback_tex, width, height)

        # Pass 4: Hybrid 2D/3D Composition (cached static pycairo layers) + Post-Processing
        if bg_2d_specs or fg_2d_specs:
            def _get_2d(ly: Any) -> NDArray[np.uint8]:
                cache_key = (ly.model_dump_json(), width, height)
                cached = self._layer2d_cache.get(cache_key)
                if cached is None:
                    cached = render_2d_layer(ly, width, height, base_dir=cfg.base_dir)
                    self._layer2d_cache[cache_key] = cached
                return cached

            bg_rasters = [_get_2d(ly) for ly in bg_2d_specs]
            fg_rasters = [_get_2d(ly) for ly in fg_2d_specs]
            rgba = composite_hybrid_layers(
                rgba,
                background_layers_premul=bg_rasters,
                foreground_layers_premul=fg_rasters,
                base_background_rgba=spec.background_color,
            )

        rgba = apply_post_process(rgba, spec.post_process, fade_black=fade_black)

        elapsed_ms = (time_mod.perf_counter() - t0) * 1000.0
        return RenderResult(
            image=rgba,
            width=width,
            height=height,
            time=cfg.time,
            camera_id=camera.id,
            gpu=self.ctx.info,
            render_ms=elapsed_ms,
            framing=framing,
            warnings=warnings,
        )
