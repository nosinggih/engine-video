"""Stylized headless rendering system (cameras, lighting, shadows, and preview)."""

from hce.renderer.camera import (
    FramingDiagnostic,
    analyze_bounds_framing,
    camera_matrices,
    look_at_matrix,
    mat4_to_wgsl_bytes,
    orthographic_matrix,
    perspective_matrix,
)
from hce.renderer.choreography import (
    compute_framing_camera,
    create_dolly_camera_clip,
    create_orbit_camera_clip,
    resolve_active_shot,
)
from hce.renderer.engine import HeadlessRenderer, RenderConfig, RenderResult
from hce.renderer.lights import (
    ResolvedLighting,
    compute_directional_shadow_vp,
    resolve_lighting,
    srgb_to_linear_rgb,
)
from hce.renderer.postprocess import apply_post_process
from hce.renderer.preview import ContactSheetResult, render_contact_sheet, render_preview

__all__ = [
    "ContactSheetResult",
    "FramingDiagnostic",
    "HeadlessRenderer",
    "RenderConfig",
    "RenderResult",
    "ResolvedLighting",
    "analyze_bounds_framing",
    "apply_post_process",
    "camera_matrices",
    "compute_directional_shadow_vp",
    "compute_framing_camera",
    "create_dolly_camera_clip",
    "create_orbit_camera_clip",
    "look_at_matrix",
    "mat4_to_wgsl_bytes",
    "orthographic_matrix",
    "perspective_matrix",
    "render_contact_sheet",
    "render_preview",
    "resolve_active_shot",
    "resolve_lighting",
    "srgb_to_linear_rgb",
]
