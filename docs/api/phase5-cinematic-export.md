# Phase 5 — Cinematic Output & Video Export Reference

Phase 5 completes the MVP with cinematic camera choreography, multi-shot sequencing, stylized post-processing, and zero-temp-file streaming MP4 export via `FFmpeg`.

## 1. Camera Choreography & Multi-Shot Sequencing

- **Choreography Helpers (`hce.renderer.choreography` / `SceneBuilder`):**
  - `orbit_camera(...)` / `create_orbit_camera_clip(...)`: smooth 3D orbital camera motion around a target center.
  - `dolly_camera(...)` / `create_dolly_camera_clip(...)`: linear or arced push-in/pull-out with optional synchronized FOV dolly-zoom.
  - `compute_framing_camera(bounds, ...)`: computes `(position, target)` automatically framing any 3D bounding box.
- **Multi-Shot Sequencing (`ShotSpec`):**
  - Define non-overlapping time windows (`start_time`, `end_time`) referencing any camera in `scene.cameras`, with `transition: "cut" | "fade_black"` and `transition_duration`.

## 2. Stylized Post-Processing (`PostProcessConfig`)

- `bloom_strength` & `bloom_threshold`: soft highlight glow on bright stylized accents.
- `exposure`, `contrast`, `saturation`, `tint`: stylized color grading.
- `vignette_strength` & `vignette_softness`: subtle cinematic frame focus.

## 3. Streaming FFmpeg MP4 Export (`hce.export.video`)

- Streams rendered `RGBA8` frames directly into `ffmpeg -f rawvideo -pix_fmt rgba ... -c:v libx264 -pix_fmt yuv420p -movflags +faststart` over `stdin`.
- Optionally preserves raw PNG frames simultaneously via `--keep-frames <dir>`.
- Verifies output metadata via `ffprobe` when available.

## 4. CLI Commands

```powershell
# Sequence multi-camera shots
hce shot add scene.yaml --id opening --camera cam_wide --start 0.0 --end 2.5 --transition fade_black --transition-duration 0.25 --json
hce shot list scene.yaml --json

# Enable stylized post-processing
hce style post-process scene.yaml --enable --bloom 0.28 --vignette 0.22 --contrast 1.06 --saturation 1.08 --json

# Export final MP4 directly via FFmpeg
hce export scene.yaml --out renders/final.mp4 --fps 30 --width 1920 --height 1080 --crf 18 --json
```
