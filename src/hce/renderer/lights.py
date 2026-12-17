"""Lighting resolution and directional shadow-frustum fitting."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from hce.core.math3d import AABB, Mat4Array, as_vec3, normalize
from hce.renderer.camera import look_at_matrix, orthographic_matrix
from hce.scene.schema import ColorRGBA, LightSpec


def srgb_to_linear_channel(c: float) -> float:
    """Convert a single sRGB channel [0, 1] into linear RGB."""
    v = max(0.0, min(1.0, float(c)))
    if v <= 0.04045:
        return v / 12.92
    return float(((v + 0.055) / 1.055) ** 2.4)


def srgb_to_linear_rgb(color: ColorRGBA) -> tuple[float, float, float]:
    """Convert an RGBA sRGB tuple into linear RGB."""
    return (
        srgb_to_linear_channel(color[0]),
        srgb_to_linear_channel(color[1]),
        srgb_to_linear_channel(color[2]),
    )


@dataclass(frozen=True, slots=True)
class ResolvedLighting:
    """Flattened light uniforms ready for WGSL shader binding."""

    # Normalized direction pointing FROM surface TOWARD key directional light
    key_dir_to_light: tuple[float, float, float]
    key_color_linear: tuple[float, float, float]
    key_intensity: float
    cast_shadows: bool

    ambient_color_linear: tuple[float, float, float]
    ambient_intensity: float

    # Stylized cool shadow hue shift (prevents muddy gray toon shadows)
    shadow_tint_linear: tuple[float, float, float]
    shadow_strength: float

    point_position: tuple[float, float, float]
    point_color_linear: tuple[float, float, float]
    point_intensity: float
    point_radius: float

    spot_position: tuple[float, float, float]
    spot_direction: tuple[float, float, float]
    spot_color_linear: tuple[float, float, float]
    spot_intensity: float
    spot_radius: float
    spot_cos_inner: float
    spot_cos_outer: float


def resolve_lighting(lights: Sequence[LightSpec]) -> ResolvedLighting:
    """Extract directional, ambient, optional point, and optional spot light."""
    key_light: LightSpec | None = None
    ambient_light: LightSpec | None = None
    point_light: LightSpec | None = None
    spot_light: LightSpec | None = None

    for light in lights:
        if light.type == "directional" and key_light is None:
            key_light = light
        elif light.type == "ambient" and ambient_light is None:
            ambient_light = light
        elif light.type == "point" and point_light is None:
            point_light = light
        elif light.type == "spot" and spot_light is None:
            spot_light = light

    if key_light is None:
        key_light = LightSpec(
            id="_default_key",
            type="directional",
            color=(1.0, 0.97, 0.92, 1.0),
            intensity=1.05,
            direction=(-0.55, -1.0, -0.45),
            cast_shadows=True,
        )

    if ambient_light is None:
        ambient_light = LightSpec(
            id="_default_ambient",
            type="ambient",
            color=(0.70, 0.78, 0.92, 1.0),
            intensity=0.35,
            cast_shadows=False,
        )

    # LightSpec.direction is ray travel direction; shader expects vector toward light (-dir)
    ray_dir = normalize(as_vec3(key_light.direction))
    if float(np.linalg.norm(ray_dir)) < 1e-9:
        ray_dir = normalize(as_vec3((-0.5, -1.0, -0.4)))
    to_light = -ray_dir

    if point_light is not None:
        pt_pos = point_light.position
        pt_col = srgb_to_linear_rgb(point_light.color)
        pt_int = point_light.intensity
        pt_rad = point_light.radius
    else:
        pt_pos = (0.0, 0.0, 0.0)
        pt_col = (0.0, 0.0, 0.0)
        pt_int = 0.0
        pt_rad = 1.0

    if spot_light is not None:
        sp_pos = spot_light.position
        sp_dir_arr = normalize(as_vec3(spot_light.direction))
        if float(np.linalg.norm(sp_dir_arr)) < 1e-9:
            sp_dir_arr = normalize(as_vec3((0.0, -1.0, 0.0)))
        sp_dir = (float(sp_dir_arr[0]), float(sp_dir_arr[1]), float(sp_dir_arr[2]))
        sp_col = srgb_to_linear_rgb(spot_light.color)
        sp_int = spot_light.intensity
        sp_rad = spot_light.radius
        sp_cos_in = math.cos(math.radians(spot_light.inner_cone_deg))
        sp_cos_out = math.cos(math.radians(spot_light.outer_cone_deg))
    else:
        sp_pos = (0.0, 0.0, 0.0)
        sp_dir = (0.0, -1.0, 0.0)
        sp_col = (0.0, 0.0, 0.0)
        sp_int = 0.0
        sp_rad = 1.0
        sp_cos_in = math.cos(math.radians(18.0))
        sp_cos_out = math.cos(math.radians(32.0))

    return ResolvedLighting(
        key_dir_to_light=(float(to_light[0]), float(to_light[1]), float(to_light[2])),
        key_color_linear=srgb_to_linear_rgb(key_light.color),
        key_intensity=key_light.intensity,
        cast_shadows=key_light.cast_shadows,
        ambient_color_linear=srgb_to_linear_rgb(ambient_light.color),
        ambient_intensity=ambient_light.intensity,
        shadow_tint_linear=srgb_to_linear_rgb((0.28, 0.30, 0.45, 1.0)),
        shadow_strength=0.65,
        point_position=pt_pos,
        point_color_linear=pt_col,
        point_intensity=pt_int,
        point_radius=pt_rad,
        spot_position=sp_pos,
        spot_direction=sp_dir,
        spot_color_linear=sp_col,
        spot_intensity=sp_int,
        spot_radius=sp_rad,
        spot_cos_inner=sp_cos_in,
        spot_cos_outer=sp_cos_out,
    )


def compute_directional_shadow_vp(
    dir_to_light: tuple[float, float, float],
    scene_bounds: AABB | None,
) -> Mat4Array:
    """Compute a tight orthographic light view-projection matrix framing `scene_bounds`."""
    if scene_bounds is not None:
        center = np.array(scene_bounds.center, dtype=np.float64)
        half_ext = np.array(scene_bounds.size, dtype=np.float64) * 0.5
        radius = max(float(np.linalg.norm(half_ext)), 2.5) * 1.25
    else:
        center = np.array([0.0, 0.0, 0.0], dtype=np.float64)
        radius = 8.0

    light_dir = normalize(as_vec3(dir_to_light))
    light_pos = center + light_dir * (radius * 2.0)

    view = look_at_matrix(light_pos, center, (0.0, 1.0, 0.0))
    proj = orthographic_matrix(-radius, radius, -radius, radius, 0.1, radius * 5.0)
    vp: Mat4Array = proj @ view
    return vp
