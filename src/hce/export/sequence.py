"""Deterministic PNG image-sequence renderer reusing a single GPU context."""

from __future__ import annotations

import time as time_mod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hce.core.config import GpuBackend
from hce.core.errors import RenderError
from hce.export.png import save_png
from hce.graphics import GpuInfo
from hce.renderer.engine import HeadlessRenderer, RenderConfig
from hce.scene.graph import Scene


@dataclass(frozen=True, slots=True)
class SequenceExportResult:
    """Summary of a deterministic PNG image sequence render."""

    out_dir: Path
    frame_paths: list[Path]
    start_frame: int
    end_frame: int
    fps: int
    width: int
    height: int
    gpu: GpuInfo
    render_ms: float

    @property
    def frame_count(self) -> int:
        return len(self.frame_paths)

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "out_dir": str(self.out_dir),
            "frame_count": self.frame_count,
            "start_frame": self.start_frame,
            "end_frame": self.end_frame,
            "fps": self.fps,
            "width": self.width,
            "height": self.height,
            "render_ms": round(self.render_ms, 2),
            "ms_per_frame": round(self.render_ms / max(self.frame_count, 1), 2),
            "gpu": self.gpu.to_dict(),
            "first_frame": str(self.frame_paths[0]) if self.frame_paths else None,
            "last_frame": str(self.frame_paths[-1]) if self.frame_paths else None,
        }


def render_image_sequence(
    scene: Scene,
    out_dir: str | Path,
    *,
    start_frame: int = 0,
    end_frame: int | None = None,
    fps: int | None = None,
    width: int | None = None,
    height: int | None = None,
    samples: int = 4,
    shadows: bool = True,
    shadow_map_size: int = 1024,
    camera_id: str | None = None,
    backend: GpuBackend = "auto",
    base_dir: Path | None = None,
    prefix: str = "frame_",
    renderer: HeadlessRenderer | None = None,
) -> SequenceExportResult:
    """Render an animated scene into a deterministic zero-padded PNG image sequence."""
    t0 = time_mod.perf_counter()
    spec = scene.to_spec()
    active_fps = fps if fps is not None else spec.fps
    if active_fps < 1:
        raise RenderError("FPS must be >= 1")

    total_frames = max(1, round(spec.duration * active_fps))
    last_frame = (total_frames - 1) if end_frame is None else int(end_frame)
    if start_frame < 0 or last_frame < start_frame:
        raise RenderError(
            f"Invalid frame range [{start_frame}, {last_frame}]",
            details={"start_frame": start_frame, "end_frame": last_frame},
        )

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    active_renderer = renderer if renderer is not None else HeadlessRenderer(backend=backend)

    w = width if width is not None else spec.resolution[0]
    h = height if height is not None else spec.resolution[1]
    frame_paths: list[Path] = []

    for frame_idx in range(start_frame, last_frame + 1):
        ts = float(frame_idx) / float(active_fps)
        res = active_renderer.render(
            scene,
            RenderConfig(
                width=w,
                height=h,
                samples=samples,
                shadows=shadows,
                shadow_map_size=shadow_map_size,
                camera_id=camera_id,
                time=ts,
                base_dir=base_dir,
            ),
        )
        frame_file = out_path / f"{prefix}{frame_idx:06d}.png"
        save_png(res.image, frame_file)
        frame_paths.append(frame_file)

    elapsed_ms = (time_mod.perf_counter() - t0) * 1000.0
    return SequenceExportResult(
        out_dir=out_path,
        frame_paths=frame_paths,
        start_frame=start_frame,
        end_frame=last_frame,
        fps=active_fps,
        width=w,
        height=h,
        gpu=active_renderer.ctx.info,
        render_ms=elapsed_ms,
    )
