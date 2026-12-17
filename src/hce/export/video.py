"""Streaming FFmpeg MP4 video exporter piping raw GPU frames over stdin (ADR-0006)."""

from __future__ import annotations

import json
import shutil
import subprocess
import time as time_mod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hce.core.config import GpuBackend, RuntimeConfig
from hce.core.errors import ExportError
from hce.export.png import save_png
from hce.graphics import GpuInfo
from hce.renderer.engine import HeadlessRenderer, RenderConfig
from hce.scene.graph import Scene


def resolve_ffmpeg_path(configured_path: str | None = None) -> str:
    """Locate the external `ffmpeg` executable with actionable error diagnostics."""
    candidate = configured_path or RuntimeConfig.from_env().ffmpeg_path
    if candidate:
        p = Path(candidate)
        if p.exists():
            return str(p)
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
        raise ExportError(
            f"Configured FFmpeg executable not found: '{candidate}'",
            details={"configured_path": candidate},
        )

    found = shutil.which("ffmpeg")
    if not found:
        raise ExportError(
            "FFmpeg executable not found on PATH. Install FFmpeg "
            "(e.g. `winget install Gyan.FFmpeg`) or set HCE_FFMPEG_PATH.",
            code="FFMPEG_NOT_FOUND",
        )
    return found


def probe_video_metadata(video_path: str | Path) -> dict[str, Any] | None:
    """Inspect an exported video file with `ffprobe` if available."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name,width,height,pix_fmt,nb_frames,r_frame_rate:format=duration,size",
            "-of",
            "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    try:
        parsed: dict[str, Any] = json.loads(proc.stdout)
        return parsed
    except json.JSONDecodeError:
        return None


@dataclass(frozen=True, slots=True)
class VideoExportResult:
    """Summary of an exported MP4 video."""

    output_path: Path
    frame_count: int
    fps: int
    width: int
    height: int
    duration_sec: float
    codec: str
    crf: int
    file_size_bytes: int
    render_ms: float
    gpu: GpuInfo
    ffmpeg_path: str
    frames_dir: Path | None = None
    ffprobe: dict[str, Any] | None = None

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "output_path": str(self.output_path),
            "frame_count": self.frame_count,
            "fps": self.fps,
            "width": self.width,
            "height": self.height,
            "duration_sec": round(self.duration_sec, 4),
            "codec": self.codec,
            "crf": self.crf,
            "file_size_bytes": self.file_size_bytes,
            "render_ms": round(self.render_ms, 2),
            "render_sec": round(self.render_ms / 1000.0, 2),
            "ms_per_frame": round(self.render_ms / max(self.frame_count, 1), 2),
            "gpu": self.gpu.to_dict(),
            "ffmpeg_path": self.ffmpeg_path,
            "frames_dir": str(self.frames_dir) if self.frames_dir else None,
            "ffprobe": self.ffprobe,
        }


def export_video(
    scene: Scene,
    out_path: str | Path,
    *,
    fps: int | None = None,
    width: int | None = None,
    height: int | None = None,
    start_frame: int = 0,
    end_frame: int | None = None,
    codec: str = "libx264",
    crf: int = 18,
    preset: str = "medium",
    samples: int = 4,
    shadows: bool = True,
    shadow_map_size: int = 1024,
    camera_id: str | None = None,
    backend: GpuBackend = "auto",
    base_dir: Path | None = None,
    keep_frames_dir: str | Path | None = None,
    ffmpeg_path: str | None = None,
    renderer: HeadlessRenderer | None = None,
) -> VideoExportResult:
    """Render an animated scene headlessly and pipe raw RGBA frames directly to FFmpeg MP4."""
    t0 = time_mod.perf_counter()
    ffmpeg_bin = resolve_ffmpeg_path(ffmpeg_path)
    spec = scene.to_spec()

    active_fps = fps if fps is not None else spec.fps
    if active_fps < 1:
        raise ExportError("Export FPS must be >= 1")

    w = width if width is not None else spec.resolution[0]
    h = height if height is not None else spec.resolution[1]
    if w % 2 != 0 or h % 2 != 0:
        raise ExportError(
            f"Video resolution must have even width and height for yuv420p MP4 export, got {w}x{h}",
            details={"width": w, "height": h},
        )

    total_frames = max(1, round(spec.duration * active_fps))
    last_frame = (total_frames - 1) if end_frame is None else int(end_frame)
    if start_frame < 0 or last_frame < start_frame:
        raise ExportError(
            f"Invalid export frame range [{start_frame}, {last_frame}]",
            details={"start_frame": start_frame, "end_frame": last_frame},
        )

    target_video = Path(out_path)
    target_video.parent.mkdir(parents=True, exist_ok=True)

    frames_out: Path | None = None
    if keep_frames_dir is not None:
        frames_out = Path(keep_frames_dir)
        frames_out.mkdir(parents=True, exist_ok=True)

    active_renderer = renderer if renderer is not None else HeadlessRenderer(backend=backend)

    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-s",
        f"{w}x{h}",
        "-r",
        str(active_fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        codec,
        "-pix_fmt",
        "yuv420p",
        "-crf",
        str(crf),
        "-preset",
        preset,
        "-movflags",
        "+faststart",
        str(target_video),
    ]

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    frame_count = 0
    try:
        assert proc.stdin is not None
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
            if frames_out is not None:
                save_png(res.image, frames_out / f"frame_{frame_idx:06d}.png")
            proc.stdin.write(res.image.tobytes())
            frame_count += 1

        proc.stdin.close()
        stderr_bytes = proc.stderr.read() if proc.stderr is not None else b""
        ret = proc.wait()
        if ret != 0:
            err_msg = stderr_bytes.decode("utf-8", errors="replace").strip()
            raise ExportError(
                f"FFmpeg exited with code {ret}: {err_msg or 'unknown error'}",
                details={"returncode": ret, "stderr": err_msg},
            )
    except ExportError:
        raise
    except OSError as exc:
        proc.kill()
        proc.wait()
        raise ExportError(
            f"FFmpeg pipe I/O failed while exporting '{target_video}': {exc}",
            details={"output_path": str(target_video)},
        ) from exc

    elapsed_ms = (time_mod.perf_counter() - t0) * 1000.0
    file_size = target_video.stat().st_size if target_video.exists() else 0
    probe = probe_video_metadata(target_video)

    return VideoExportResult(
        output_path=target_video,
        frame_count=frame_count,
        fps=active_fps,
        width=w,
        height=h,
        duration_sec=float(frame_count) / float(active_fps),
        codec=codec,
        crf=crf,
        file_size_bytes=file_size,
        render_ms=elapsed_ms,
        gpu=active_renderer.ctx.info,
        ffmpeg_path=ffmpeg_bin,
        frames_dir=frames_out,
        ffprobe=probe,
    )
