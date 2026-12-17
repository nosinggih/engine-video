"""Fast single-frame and multi-keyframe contact-sheet previews for AI visual feedback."""

from __future__ import annotations

import math
import time as time_mod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw

from hce.core.config import GpuBackend
from hce.core.errors import RenderError
from hce.graphics import GpuInfo
from hce.renderer.engine import HeadlessRenderer, RenderConfig, RenderResult
from hce.scene.graph import Scene


@dataclass(frozen=True, slots=True)
class ContactSheetResult:
    """Labeled grid image summarizing key timestamps of an animated scene for AI inspection."""

    image: NDArray[np.uint8]
    width: int
    height: int
    tile_width: int
    tile_height: int
    cols: int
    rows: int
    timestamps: list[float]
    frame_indices: list[int]
    gpu: GpuInfo
    render_ms: float
    warnings: list[str]

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "tile_width": self.tile_width,
            "tile_height": self.tile_height,
            "cols": self.cols,
            "rows": self.rows,
            "tile_count": len(self.timestamps),
            "timestamps": [round(t, 4) for t in self.timestamps],
            "frame_indices": list(self.frame_indices),
            "render_ms": round(self.render_ms, 2),
            "gpu": self.gpu.to_dict(),
            "warnings": list(self.warnings),
        }


def render_preview(
    scene: Scene,
    *,
    time: float = 0.0,
    width: int = 640,
    height: int = 360,
    camera_id: str | None = None,
    shadows: bool = True,
    samples: int = 4,
    backend: GpuBackend = "auto",
    base_dir: Path | None = None,
    renderer: HeadlessRenderer | None = None,
) -> RenderResult:
    """Render a fast preview frame with AI framing diagnostics."""
    active_renderer = renderer if renderer is not None else HeadlessRenderer(backend=backend)
    cfg = RenderConfig(
        width=width,
        height=height,
        samples=samples,
        shadows=shadows,
        shadow_map_size=1024,
        camera_id=camera_id,
        time=time,
        base_dir=base_dir,
    )
    return active_renderer.render(scene, cfg)


def render_contact_sheet(
    scene: Scene,
    *,
    count: int = 6,
    start_time: float = 0.0,
    end_time: float | None = None,
    tile_width: int = 480,
    tile_height: int = 270,
    cols: int = 3,
    camera_id: str | None = None,
    shadows: bool = True,
    samples: int = 4,
    backend: GpuBackend = "auto",
    base_dir: Path | None = None,
    renderer: HeadlessRenderer | None = None,
) -> ContactSheetResult:
    """Render `count` evenly spaced keyframes into a labeled grid image for AI Agent review."""
    if count < 1:
        raise RenderError("Contact sheet count must be >= 1")
    if cols < 1:
        raise RenderError("Contact sheet cols must be >= 1")

    t0 = time_mod.perf_counter()
    spec = scene.to_spec()
    t_end = spec.duration if end_time is None else float(end_time)
    if t_end < start_time:
        raise RenderError("Contact sheet end_time must be >= start_time")

    if count == 1:
        timestamps = [float(start_time)]
    else:
        timestamps = [
            float(start_time + (t_end - start_time) * (i / float(count - 1)))
            for i in range(count)
        ]

    active_renderer = renderer if renderer is not None else HeadlessRenderer(backend=backend)
    actual_cols = min(cols, count)
    rows = math.ceil(count / actual_cols)
    border = 4

    sheet_w = actual_cols * tile_width + (actual_cols + 1) * border
    sheet_h = rows * tile_height + (rows + 1) * border
    canvas = Image.new("RGBA", (sheet_w, sheet_h), (16, 18, 24, 255))
    draw = ImageDraw.Draw(canvas)

    frame_indices: list[int] = []
    warnings: list[str] = []

    for idx, ts in enumerate(timestamps):
        res = active_renderer.render(
            scene,
            RenderConfig(
                width=tile_width,
                height=tile_height,
                samples=samples,
                shadows=shadows,
                shadow_map_size=1024,
                camera_id=camera_id,
                time=ts,
                base_dir=base_dir,
            ),
        )
        frame_idx = round(ts * spec.fps)
        frame_indices.append(frame_idx)
        for w in res.warnings:
            tagged = f"[t={ts:.2f}s] {w}"
            if tagged not in warnings:
                warnings.append(tagged)

        col = idx % actual_cols
        row = idx // actual_cols
        ox = border + col * (tile_width + border)
        oy = border + row * (tile_height + border)

        tile_img = Image.fromarray(res.image, mode="RGBA")
        canvas.paste(tile_img, (ox, oy))

        # Crisp top-left timestamp & frame badge
        label = f" t={ts:.2f}s | f{frame_idx:03d} "
        badge_w = min(tile_width - 8, max(120, len(label) * 7 + 8))
        draw.rectangle(
            [(ox + 6, oy + 6), (ox + 6 + badge_w, oy + 24)],
            fill=(12, 14, 20, 210),
        )
        draw.text((ox + 10, oy + 10), label, fill=(240, 244, 255, 255))

    elapsed_ms = (time_mod.perf_counter() - t0) * 1000.0
    return ContactSheetResult(
        image=np.asarray(canvas, dtype=np.uint8),
        width=sheet_w,
        height=sheet_h,
        tile_width=tile_width,
        tile_height=tile_height,
        cols=actual_cols,
        rows=rows,
        timestamps=timestamps,
        frame_indices=frame_indices,
        gpu=active_renderer.ctx.info,
        render_ms=elapsed_ms,
        warnings=warnings,
    )
