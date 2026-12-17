"""Screen-space 2D vector layers (`pycairo`) and premultiplied hybrid 2D/3D compositing."""

from __future__ import annotations

import math
from pathlib import Path

import cairo
import numpy as np
from numpy.typing import NDArray
from PIL import Image

from hce.core.errors import RenderError
from hce.scene.schema import (
    Circle2DElement,
    Image2DElement,
    Layer2DSpec,
    Line2DElement,
    Rect2DElement,
    Text2DElement,
)

_LINE_CAPS: dict[str, cairo.LineCap] = {
    "butt": cairo.LINE_CAP_BUTT,
    "round": cairo.LINE_CAP_ROUND,
    "square": cairo.LINE_CAP_SQUARE,
}

_LINE_JOINS: dict[str, cairo.LineJoin] = {
    "miter": cairo.LINE_JOIN_MITER,
    "round": cairo.LINE_JOIN_ROUND,
    "bevel": cairo.LINE_JOIN_BEVEL,
}


def _rounded_rect_path(
    ctx: cairo.Context[cairo.ImageSurface],
    x: float,
    y: float,
    w: float,
    h: float,
    radius: float,
) -> None:
    r = max(0.0, min(radius, min(w, h) * 0.5))
    if r <= 1e-4:
        ctx.rectangle(x, y, w, h)
        return
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi * 0.5, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi * 0.5)
    ctx.arc(x + r, y + h - r, r, math.pi * 0.5, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, math.pi * 1.5)
    ctx.close_path()


def _cairo_surface_to_premul_rgba(surface: cairo.ImageSurface) -> NDArray[np.uint8]:
    """Convert little-endian Cairo FORMAT_ARGB32 (BGRA premul in memory) to RGBA premul."""
    w = surface.get_width()
    h = surface.get_height()
    buf = np.frombuffer(surface.get_data(), dtype=np.uint8).reshape((h, w, 4))
    rgba = np.empty_like(buf)
    rgba[:, :, 0] = buf[:, :, 2]  # R
    rgba[:, :, 1] = buf[:, :, 1]  # G
    rgba[:, :, 2] = buf[:, :, 0]  # B
    rgba[:, :, 3] = buf[:, :, 3]  # A (premultiplied)
    return rgba


def render_2d_layer(
    layer: Layer2DSpec,
    width: int,
    height: int,
    *,
    base_dir: Path | None = None,
) -> NDArray[np.uint8]:
    """Rasterize a Layer2DSpec via `pycairo` into a premultiplied (H, W, 4) uint8 RGBA array."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    if not layer.visible or layer.opacity <= 0.0 or not layer.elements:
        return _cairo_surface_to_premul_rgba(surface)

    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    min_dim = float(min(width, height))
    layer_alpha = float(layer.opacity)

    for elem in layer.elements:
        ctx.save()
        if isinstance(elem, Rect2DElement):
            x = elem.x * width
            y = elem.y * height
            w = elem.width * width
            h = elem.height * height
            r = elem.corner_radius * min_dim
            _rounded_rect_path(ctx, x, y, w, h, r)
            if elem.fill_color is not None:
                c = elem.fill_color
                ctx.set_source_rgba(c[0], c[1], c[2], c[3] * layer_alpha)
                if elem.stroke_color is not None and elem.stroke_width > 0.0:
                    ctx.fill_preserve()
                else:
                    ctx.fill()
            if elem.stroke_color is not None and elem.stroke_width > 0.0:
                sc = elem.stroke_color
                ctx.set_source_rgba(sc[0], sc[1], sc[2], sc[3] * layer_alpha)
                ctx.set_line_width(elem.stroke_width * min_dim)
                ctx.stroke()

        elif isinstance(elem, Circle2DElement):
            cx = elem.cx * width
            cy = elem.cy * height
            rad = elem.radius * min_dim
            ctx.arc(cx, cy, rad, 0.0, 2.0 * math.pi)
            if elem.fill_color is not None:
                c = elem.fill_color
                ctx.set_source_rgba(c[0], c[1], c[2], c[3] * layer_alpha)
                if elem.stroke_color is not None and elem.stroke_width > 0.0:
                    ctx.fill_preserve()
                else:
                    ctx.fill()
            if elem.stroke_color is not None and elem.stroke_width > 0.0:
                sc = elem.stroke_color
                ctx.set_source_rgba(sc[0], sc[1], sc[2], sc[3] * layer_alpha)
                ctx.set_line_width(elem.stroke_width * min_dim)
                ctx.stroke()

        elif isinstance(elem, Line2DElement):
            if len(elem.points) >= 2:
                ctx.move_to(elem.points[0][0] * width, elem.points[0][1] * height)
                for px, py in elem.points[1:]:
                    ctx.line_to(px * width, py * height)
                if elem.closed:
                    ctx.close_path()
                if elem.fill_color is not None and elem.closed:
                    fc = elem.fill_color
                    ctx.set_source_rgba(fc[0], fc[1], fc[2], fc[3] * layer_alpha)
                    ctx.fill_preserve()
                c = elem.color
                ctx.set_source_rgba(c[0], c[1], c[2], c[3] * layer_alpha)
                ctx.set_line_width(max(1.0, elem.stroke_width * min_dim))
                ctx.set_line_cap(_LINE_CAPS.get(elem.line_cap, cairo.LINE_CAP_ROUND))
                ctx.set_line_join(_LINE_JOINS.get(elem.line_join, cairo.LINE_JOIN_ROUND))
                if elem.dash:
                    ctx.set_dash([d * min_dim for d in elem.dash])
                ctx.stroke()

        elif isinstance(elem, Text2DElement):
            weight = cairo.FONT_WEIGHT_BOLD if elem.bold else cairo.FONT_WEIGHT_NORMAL
            ctx.select_font_face(elem.font_family, cairo.FONT_SLANT_NORMAL, weight)
            font_px = max(8.0, elem.font_size * height)
            ctx.set_font_size(font_px)
            ext = ctx.text_extents(elem.text)

            tx = elem.x * width
            ty = elem.y * height
            if elem.align == "center":
                tx -= ext.width * 0.5 + ext.x_bearing
            elif elem.align == "right":
                tx -= ext.width + ext.x_bearing

            if elem.shadow_color is not None:
                sc = elem.shadow_color
                ctx.set_source_rgba(sc[0], sc[1], sc[2], sc[3] * layer_alpha)
                ctx.move_to(tx + max(1.5, font_px * 0.06), ty + max(1.5, font_px * 0.06))
                ctx.show_text(elem.text)

            c = elem.color
            ctx.set_source_rgba(c[0], c[1], c[2], c[3] * layer_alpha)
            ctx.move_to(tx, ty)
            ctx.show_text(elem.text)

        elif isinstance(elem, Image2DElement):
            img_path = Path(elem.path)
            if not img_path.is_absolute() and base_dir is not None:
                img_path = (base_dir / img_path).resolve()
            if not img_path.exists():
                raise RenderError(
                    f"2D overlay image not found: '{img_path}'",
                    details={"layer_id": layer.id, "path": str(img_path)},
                )
            with Image.open(img_path) as im:
                tw = max(1, round(elem.width * width))
                th = max(1, round(elem.height * height))
                resized = np.asarray(
                    im.convert("RGBA").resize((tw, th), Image.Resampling.LANCZOS), dtype=np.uint8
                )
            # Convert straight RGBA -> premultiplied BGRA for Cairo ImageSurface
            alpha_f = resized[:, :, 3:4].astype(np.float32) / 255.0
            bgra = np.empty_like(resized)
            bgra[:, :, 0] = np.clip(resized[:, :, 2] * alpha_f[:, :, 0], 0, 255).astype(np.uint8)
            bgra[:, :, 1] = np.clip(resized[:, :, 1] * alpha_f[:, :, 0], 0, 255).astype(np.uint8)
            bgra[:, :, 2] = np.clip(resized[:, :, 0] * alpha_f[:, :, 0], 0, 255).astype(np.uint8)
            bgra[:, :, 3] = resized[:, :, 3]
            img_surf = cairo.ImageSurface.create_for_data(
                memoryview(np.ascontiguousarray(bgra)), cairo.FORMAT_ARGB32, tw, th, tw * 4
            )
            ctx.set_source_surface(img_surf, elem.x * width, elem.y * height)
            ctx.paint_with_alpha(float(elem.opacity) * layer_alpha)

        ctx.restore()

    surface.flush()
    return _cairo_surface_to_premul_rgba(surface)


def _over_premul_u8(
    fg_premul: NDArray[np.uint8],
    bg_premul: NDArray[np.uint8],
) -> NDArray[np.uint8]:
    """Fast exact uint16 Porter-Duff source-over on premultiplied RGBA uint8 arrays."""
    inv_a = (255 - fg_premul[:, :, 3:4]).astype(np.uint16)
    out = fg_premul.astype(np.uint16) + ((bg_premul.astype(np.uint16) * inv_a + 127) // 255)
    clipped: NDArray[np.uint8] = np.minimum(out, 255).astype(np.uint8)
    return clipped


def composite_hybrid_layers(
    scene3d_rgba: NDArray[np.uint8],
    *,
    background_layers_premul: list[NDArray[np.uint8]] | None = None,
    foreground_layers_premul: list[NDArray[np.uint8]] | None = None,
    base_background_rgba: tuple[float, float, float, float] = (0.08, 0.09, 0.12, 1.0),
) -> NDArray[np.uint8]:
    """Composite background 2D -> 3D scene -> foreground 2D using premultiplied alpha.

    Uses exact uint16 integer arithmetic for high throughput at 1080p with zero alpha fringes.
    """
    h, w, _ = scene3d_rgba.shape

    if background_layers_premul:
        base_a = max(0.0, min(1.0, float(base_background_rgba[3])))
        base_u8 = np.array(
            [
                round(max(0.0, min(1.0, base_background_rgba[0])) * base_a * 255.0),
                round(max(0.0, min(1.0, base_background_rgba[1])) * base_a * 255.0),
                round(max(0.0, min(1.0, base_background_rgba[2])) * base_a * 255.0),
                round(base_a * 255.0),
            ],
            dtype=np.uint8,
        )
        accum = np.broadcast_to(base_u8, (h, w, 4)).copy()
        for layer_u8 in background_layers_premul:
            accum = _over_premul_u8(layer_u8, accum)

        # Straight 3D RGBA over premultiplied background: rgb = s3d_rgb * a + bg * (1 - a)
        s3d_a = scene3d_rgba[:, :, 3:4].astype(np.uint16)
        inv_s3d_a = 255 - s3d_a
        out_rgb = (
            scene3d_rgba[:, :, :3].astype(np.uint16) * s3d_a
            + accum[:, :, :3].astype(np.uint16) * inv_s3d_a
            + 127
        ) // 255
        out_a = s3d_a + ((accum[:, :, 3:4].astype(np.uint16) * inv_s3d_a + 127) // 255)
        accum = np.empty((h, w, 4), dtype=np.uint8)
        accum[:, :, :3] = np.minimum(out_rgb, 255).astype(np.uint8)
        accum[:, :, 3] = np.minimum(out_a[:, :, 0], 255).astype(np.uint8)
    else:
        # 3D scene already has opaque background_color cleared on GPU
        accum = scene3d_rgba.copy()

    if foreground_layers_premul:
        for layer_u8 in foreground_layers_premul:
            accum = _over_premul_u8(layer_u8, accum)

    return accum
