# ADR-0006: Video Export Pipeline (PNG Sequences + FFmpeg Raw-Frame Pipe)

- **Status:** Proposed
- **Date:** 2026-12-17
- **Decision Makers:** Lead Architect & Project Owner

## Context

HCE must export both **PNG image sequences** and **MP4 video** at configurable resolution and frame rate (`PROJECT_SPEC.md` Section 4.10), without implementing a video codec from scratch, while meeting the local performance target of rendering a 5-second scene in under 5 minutes. Local environment inspection verified **FFmpeg 9.1** (`Gyan.FFmpeg` full build) and `ffprobe` are already installed on Windows `PATH`.

## Decision

Implement `hce.export` with two clean output backends sharing the same frame-rendering iterator:
1. **PNG Sequence Exporter (`hce.export.png`):** Uses `Pillow` to write deterministic zero-padded frames (`frame_000001.png`, etc.) to a configurable output directory, plus fast single-frame previews and labeled multi-keyframe contact sheets.
2. **MP4 Video Exporter (`hce.export.video`):** Launches external `ffmpeg` via `subprocess.Popen` (with explicit argument list, no shell interpolation) and streams raw `RGBA` frame bytes directly over `stdin` (`-f rawvideo -pix_fmt rgba -s WxH -r FPS -i - -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart`), eliminating intermediate disk I/O unless the caller explicitly requests keeping the PNG sequence as well.

## Alternatives Considered

1. **Always Write PNG Sequence to Disk, Then Invoke FFmpeg:**
   - *Pros:* Simple two-step pipeline, easy resume on crash.
   - *Cons:* Adds unnecessary disk write/read overhead and leaves hundreds of temporary files when only MP4 is desired. (Still supported as an explicit `--keep-frames` option!)
2. **In-Process Python Video Bindings (`PyAV` / `opencv-python`):**
   - *Pros:* No subprocess management.
   - *Cons:* Large binary wheels (~50–100 MB), codec licensing/ABI headaches across Python 3.13/3.14, and duplicates FFmpeg which is already installed and verified on the system.

## Consequences

- **Positive:** Zero extra heavy video dependencies; concurrent CPU video encoding overlapped with GPU frame rendering; crisp, broadly compatible H.264 `yuv420p` MP4 output with `+faststart`; optional `--keep-frames` preserves PNG sequences for inspection or external compositing.
- **Negative:** Requires `ffmpeg` to be available on `PATH` (or configured via `HCE_FFMPEG_PATH`).
- **Mitigation:** Perform an explicit pre-flight check (`shutil.which("ffmpeg")`) with a clear, actionable error message (including install instructions) before starting an MP4 export.
