"""Deterministic stylized post-processing: bloom/glow, color grading, vignette, and fades."""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageFilter

from hce.scene.schema import PostProcessConfig


@lru_cache(maxsize=16)
def _cached_vignette_mask(
    height: int, width: int, strength: float, softness: float
) -> NDArray[np.float32]:
    """Compute and cache radial vignette multiplier mask `(H, W, 1)`."""
    ys = np.linspace(-1.0, 1.0, height, dtype=np.float32)[:, None]
    xs = np.linspace(-1.0, 1.0, width, dtype=np.float32)[None, :]
    dist = np.sqrt(xs * xs + ys * ys)
    inner = max(0.05, 1.0 - softness)
    t = np.clip((dist - inner) / max(1.42 - inner, 1e-4), 0.0, 1.0)
    smooth = t * t * (3.0 - 2.0 * t)
    mask: NDArray[np.float32] = (1.0 - smooth * np.float32(strength))[:, :, None].astype(np.float32)
    return mask


def apply_post_process(
    rgba: NDArray[np.uint8],
    config: PostProcessConfig,
    *,
    fade_black: float = 0.0,
) -> NDArray[np.uint8]:
    """Apply stylized bloom, color grading, cached cinematic vignette, and fade-to-black."""
    fade = max(0.0, min(1.0, float(fade_black)))
    if not config.enabled and fade <= 1e-6:
        return rgba

    # Fast path when only fade-to-black is active
    if not config.enabled and fade > 1e-6:
        scale_u16 = round((1.0 - fade) * 256.0)
        out = rgba.copy()
        out[:, :, :3] = ((rgba[:, :, :3].astype(np.uint16) * scale_u16) >> 8).astype(np.uint8)
        return out

    h, w, _ = rgba.shape
    rgb = rgba[:, :, :3].astype(np.float32) * (1.0 / 255.0)

    # 1. Stylized soft bloom (quarter-res extraction + Gaussian blur for speed & smooth glow)
    if config.bloom_strength > 1e-4:
        small_w = max(16, w // 4)
        small_h = max(16, h // 4)
        down_rgb = np.asarray(
            Image.fromarray(rgba[:, :, :3], mode="RGB").resize(
                (small_w, small_h), Image.Resampling.BILINEAR
            ),
            dtype=np.float32,
        ) * (1.0 / 255.0)
        luma = down_rgb[:, :, 0] * 0.2126 + down_rgb[:, :, 1] * 0.7152 + down_rgb[:, :, 2] * 0.0722
        thresh = float(config.bloom_threshold)
        mask = np.clip((luma - thresh) / max(1.0 - thresh, 1e-4), 0.0, 1.0)
        bright_u8 = np.clip(down_rgb * mask[:, :, None] * 255.0, 0.0, 255.0).astype(np.uint8)
        blur_radius = max(2.0, min(small_w, small_h) * 0.03)
        glow_img = (
            Image.fromarray(bright_u8, mode="RGB")
            .filter(ImageFilter.GaussianBlur(radius=blur_radius))
            .resize((w, h), Image.Resampling.BILINEAR)
        )
        rgb += np.asarray(glow_img, dtype=np.float32) * (float(config.bloom_strength) / 255.0)

    # 2. Fused exposure & RGB tint in-place
    exp = float(config.exposure)
    tint = config.tint
    if abs(exp - 1.0) > 1e-5 or tint != (1.0, 1.0, 1.0):
        rgb *= np.array([exp * tint[0], exp * tint[1], exp * tint[2]], dtype=np.float32)

    # 3. Saturation in-place
    sat = float(config.saturation)
    if abs(sat - 1.0) > 1e-5:
        gray = rgb[:, :, 0:1] * 0.2126 + rgb[:, :, 1:2] * 0.7152 + rgb[:, :, 2:3] * 0.0722
        rgb *= sat
        rgb += gray * (1.0 - sat)

    # 4. Contrast in-place
    contrast = float(config.contrast)
    if abs(contrast - 1.0) > 1e-5:
        rgb -= 0.5
        rgb *= contrast
        rgb += 0.5

    # 5. Cached cinematic vignette + shot fade-to-black in-place
    if config.vignette_strength > 1e-4:
        vig = _cached_vignette_mask(
            h,
            w,
            round(float(config.vignette_strength), 4),
            round(float(config.vignette_softness), 4),
        )
        rgb *= vig

    if fade > 1e-6:
        rgb *= 1.0 - fade

    np.clip(rgb, 0.0, 1.0, out=rgb)
    rgb *= 255.0
    out = np.empty_like(rgba)
    out[:, :, :3] = rgb.astype(np.uint8)
    out[:, :, 3] = rgba[:, :, 3]
    return out
