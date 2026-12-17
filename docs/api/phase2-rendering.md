# Phase 2 — Headless Rendering Foundation API & CLI Reference

Phase 2 introduces HCE's independent offscreen GPU rendering foundation powered by `wgpu` (DirectX 12 and Vulkan on Windows), requiring zero GUI windows and zero external 3D applications.

## 1. Architecture Summary

- **`hce.graphics`**: Thin `wgpu` Graphics Abstraction Layer (`GpuContext`, `GpuInfo`, `OffscreenTarget`, `GpuMesh`). Defaults to `D3D12` on Windows with `Vulkan` override via `HCE_GPU_BACKEND=vulkan|d3d12` or CLI `--backend`.
- **`hce.renderer`**:
  - `PerspectiveCamera` & `OrthographicCamera` projection matrices tailored for WebGPU `[0, 1]` NDC depth.
  - Lighting & Shadows: Directional key light with automatic tight-fit orthographic `depth32float` shadow map (3×3 PCF), stylized cool shadow tinting, ambient fill, and optional point light.
  - Stylized Shading Models (WGSL): `flat`, `gradient` (height-ramped), `toon` (stepped cel shading + Fresnel rim + crisp specular), albedo texture mapping (`texture_path`), and back-to-front sorted transparency (`opacity < 1.0`).
  - Anti-Aliasing: 4× MSAA offscreen resolve by default (`samples=4`).
  - AI Visual Diagnostics: Per-object frustum visibility and screen-space coverage ratios returned in structured JSON metadata.
- **`hce.export`**: Deterministic RGBA8 PNG frame writer (`save_png`).

## 2. New CLI Commands

```powershell
# Add stylized materials, cameras, and lights
hce material add scene.yaml --id coral --style toon --color 0.95,0.42,0.3,1.0 --toon-steps 3 --json
hce camera add scene.yaml --id main --projection perspective --pos 4,3,6 --target 0,1,0 --fov 45 --json
hce light add scene.yaml --id sun --type directional --dir -0.6,-1.0,-0.4 --intensity 1.2 --json

# Fast headless preview with AI framing diagnostics
hce preview scene.yaml --out previews/shot.png --width 640 --height 360 --json

# Full-resolution headless frame render
hce render-frame scene.yaml --out renders/frame_0001.png --width 1280 --height 720 --samples 4 --shadow-size 2048 --json
```

## 3. Python API Usage

```python
from hce.api import create_scene
from hce.export import save_png
from hce.renderer import HeadlessRenderer, RenderConfig

scene = (
    create_scene("demo")
    .add_material("coral", style="toon", base_color=(0.95, 0.42, 0.30, 1.0))
    .add_camera("cam", position=(3.0, 2.5, 5.0), target=(0.0, 0.7, 0.0))
    .add_plane("floor", width=10.0, depth=10.0)
    .add_cube("box", position=(0.0, 0.5, 0.0), material_id="coral")
    .scene
)

renderer = HeadlessRenderer(backend="auto")
result = renderer.render(scene, RenderConfig(width=960, height=540, samples=4, shadows=True))
save_png(result.image, "renders/demo.png")
print(result.to_metadata_dict())
```
