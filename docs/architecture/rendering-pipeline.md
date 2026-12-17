# Rendering & Hybrid 2D/3D Pipeline Architecture

**Status:** Proposed (Phase 0 Deliverable)  
**Target Graphics Backend:** `wgpu-py` (`wgpu-native` → DirectX 12 primary, Vulkan 1.3 fallback)  
**Target Hardware:** Windows 11 — Intel UHD Graphics 730 & AMD Radeon GPUs  
**Performance Budget:** 5-second scene (150 frames @ 30fps or 300 frames @ 60fps) in **< 5 minutes**

---

## 1. Design Principles

1. **Zero GUI / True Offscreen Execution:** Every render target is an offscreen `GPUTexture`. No OS window, hidden `HWND`, swapchain, or event loop is ever created.
2. **Renderer Decoupling:** The renderer consumes an immutable `EvaluatedScene` snapshot produced by `hce.animation.evaluate(scene, t)`. It never mutates scene state or parses CLI/JSON directly.
3. **Stylized-First, Multi-Style Ready:** MVP prioritizes **Stylized 3D** (flat, gradient, toon shading, stylized shadows, crisp line-art) and **Hybrid 2D/3D**, while encapsulating shading models inside a pluggable `MaterialPipeline` registry so future styles (e.g., stylized sci-fi emissive/bloom or PBR) slot in cleanly.
4. **Cross-Vendor Determinism:** Standard WGSL shaders, explicit MSAA/resolve targets, and fixed floating-point uniforms ensure visually consistent output across Intel UHD and AMD Radeon GPUs.

---

## 2. Multi-Pass Headless Rendering Pipeline

```mermaid
flowchart LR
    Eval["EvaluatedScene(t)"] --> Shadow["Pass 1: Shadow Map<br/>(Depth32Float 1024-2048)"]
    Eval --> Layer2DBg["2D Background Layer<br/>(pycairo / Gradient)"]
    Shadow --> Main3D["Pass 2: Main 3D & World-2D Pass<br/>(Color RGBA16F/8 + Normal/ID MRT + Depth)"]
    Layer2DBg --> Main3D
    Main3D --> LineArt["Pass 3: Stylized Line-Art Pass<br/>(Inverted Hull + Depth/Normal Edge Detect)"]
    Eval --> Layer2DFg["2D Foreground / Overlay<br/>(pycairo RGBA Texture)"]
    LineArt --> Comp["Pass 4: Hybrid 2D/3D Compositor<br/>& Tone/Post Pass (sRGB RGBA8)"]
    Layer2DFg --> Comp
    Comp --> Readback["Staging Buffer Readback<br/>(256-byte Row Aligned -> NumPy)"]
    Readback --> Out["PNG / Contact Sheet / FFmpeg Pipe"]
```

### Pass-by-Pass Breakdown

#### Pass 1 — Shadow Map Pass (Phase 2)
- Renders shadow-casting 3D meshes from the primary directional light's orthographic frustum into a `depth32float` shadow texture (`1024×1024` default for previews, `2048×2048` for final renders).
- Uses slope-scaled depth bias + 3×3 PCF (or hard-stepped shadow threshold for cel/toon look) so shadows are crisp and stylized without shadow acne.

#### Pass 2 — Main 3D & World-Space 2D Pass (Phase 2 + Phase 4)
Renders into **Multiple Render Targets (MRT)** (with optional 4× MSAA resolved before edge detection):
- **Target 0 (`color`):** Shaded scene color (`rgba16float` internally for clean gradient/glow headroom, or `rgba8unorm_srgb` in fast preview mode).
- **Target 1 (`normal_id`):** View-space surface normal (`rgb`) + normalized `object_id` (`a`) — drives artifact-free screen-space line art in Pass 3.
- **Depth Buffer (`depth24plus`):** Shared depth buffer for both 3D geometry and world-space 2D elements.

Supported MVP Material Shaders (WGSL):
- **`flat`:** Pure unlit solid color or vertex/UV gradient (ideal for graphic/cartoon backgrounds and flat-design 3D).
- **`gradient`:** Height-, normal-, or view-space multi-stop color ramp (gives rich stylized depth without photoreal textures).
- **`toon`:** Stepped `N·L` diffuse bands (configurable 2–4 ramp steps), hard/soft stylized specular highlight, directional rim light, and shadowed tint color (shadows shift hue, e.g., warm light → cool violet shadow, rather than muddy gray).
- **`textured`:** Albedo texture mapping (for hand-painted textures, sprites, and image planes) combined with `flat` or `toon` lighting response.
- **`transparent`:** Depth-tested, back-to-front sorted alpha-blended pass rendered after opaque meshes.

World-Space 2D Elements inside Pass 2 (Phase 4):
- **Image Planes:** Textured quads placed anywhere in 3D space with full 3D transforms and occlusion.
- **2D Sprites / Billboards:** Camera-facing (spherical or cylindrical) textured quads with depth testing and transparency.
- **Grease Pencil-Inspired 3D Strokes:** Procedural 3D polylines expanded into camera-facing variable-width triangle ribbons with round caps/joins in vertex shader or CPU mesh builder, participating in 3D depth occlusion!

#### Pass 3 — Stylized Line-Art / Outline Pass (Phase 4)
To achieve clean anime, cartoon, and Grease Pencil aesthetics, HCE supports a **hybrid two-technique outline system**:
1. **Screen-Space Depth + Normal + Object-ID Edge Detection (Fullscreen WGSL Pass):**
   - Runs a Roberts Cross / Sobel kernel over the resolved `depth` and `normal_id` textures from Pass 2.
   - Detects silhouettes (`depth` discontinuity), hard creases (`normal` discontinuity), and intersections between adjacent objects (`object_id` discontinuity).
   - Configurable global/per-style line thickness, ink color, and distance attenuation.
2. **Optional Per-Object Inverted Hull:**
   - For hero objects requiring thicker or colored expressive outlines (e.g., thicker comic contour around one character/prop), renders back-facing extruded geometry in a dedicated ink color.

#### Pass 4 — Hybrid 2D Overlay Compositor & Post Pass (Phase 4 + Phase 5)
- **2D Composition Layers (`pycairo`):**
  - Renders crisp resolution-independent 2D vector shapes, Bezier line-art strokes, framing bars, HUD/motion-graphic overlays, and text into premultiplied RGBA buffers (`cairo.FORMAT_ARGB32` swizzled to RGBA).
  - Supports explicit layer stack:
    - `background_2d` (rendered behind 3D scene; cleared/composited before 3D alpha)
    - `world_3d` (Pass 2 + Pass 3)
    - `foreground_2d` (rendered over 3D scene with linear premultiplied alpha blending: `out = fg + bg * (1 - fg.a)`)
- **Basic Post-Processing (Phase 5):**
  - Configurable sRGB output encoding, optional stylized subtle bloom (for glowing accents), color tint/contrast adjustment, and vignette.

---

## 3. Offscreen GPU Readback Strategy

To render headlessly on Windows without stalling the GPU:
1. Create a persistent staging `GPUBuffer` with `COPY_DST | MAP_READ`, sized to `aligned_row_pitch * height` where `aligned_row_pitch = align_up(width * 4, 256)` (WebGPU mandates 256-byte row alignment).
2. After `Pass 4`, encode `copy_texture_to_buffer` from the final `rgba8unorm` output texture to the staging buffer and submit.
3. Map the staging buffer synchronously/via `wgpu` read helper, slice off row padding via zero-copy NumPy striding `frame[:, :width, :]`, and hand bytes directly to:
   - `Pillow` for PNG frames / contact sheets, OR
   - `FFmpeg` subprocess `stdin` (`-f rawvideo -pix_fmt rgba`) for streaming MP4 export without writing intermediate PNGs to disk.

---

## 4. Fast Preview & Contact-Sheet Pipeline (AI Feedback Loop)

AI Agents cannot "scrub a viewport." Instead, HCE provides a dedicated fast-inspection render mode:
- **Single-Frame Preview (`hce preview scene.yaml --time 1.5 --out preview.png`):** Renders one exact timestamp at configurable preview resolution (default `640×360` or `960×540`) in **< 0.5 seconds**.
- **Multi-Keyframe Contact Sheet (`hce preview scene.yaml --contact-sheet 6 --out sheet.png`):**
  - Evaluates and renders $N$ evenly spaced timestamps (e.g., `t = 0.0s, 1.0s, 2.0s, 3.0s, 4.0s, 5.0s`) at low preview resolution (`480×270` per tile).
  - Assembles a single labeled 2×3 or 3×2 grid PNG with timestamp & frame-number badges rendered cleanly on each tile.
  - Emits structured JSON diagnostics alongside the image: visible object count, objects outside camera frustum, screen-space bounding boxes, and render duration.
  - Allows any multimodal AI Agent to verify staging, composition, motion arcs, and silhouettes in **1–3 seconds** before running a full 1080p export.

---

## 5. Color Space & Alpha Correctness

- **3D Lighting & Compositing:** Performed in **linear space** (`rgba16float` or linear shader math), converting sRGB texture inputs on sample and encoding to sRGB once at the final output stage.
- **Premultiplied Alpha:** All `pycairo` 2D surfaces use premultiplied alpha natively; 2D textures uploaded to `wgpu` retain premultiplied alpha and composite with `(ONE, ONE_MINUS_SRC_ALPHA)` blend factors to completely eliminate dark fringe halos around thin 2D line art and anti-aliased sprites.

---

## 6. Performance Budget Analysis (5s Scene < 5 Minutes)

Target scenario: **5 seconds @ 30 fps (150 frames) or 60 fps (300 frames) at `1920×1080`** on **Intel UHD Graphics 730** (worst-case local target; AMD Radeon will be faster).

| Stage | Estimated Cost / Frame (1080p, Intel UHD 730) | 150 Frames (30 fps) | 300 Frames (60 fps) |
| :--- | :--- | :--- | :--- |
| Deterministic Scene & Motion Eval (Python/NumPy) | 1–3 ms | ~0.3 s | ~0.6 s |
| GPU Shadow + 3D + Line-Art + Compositor (`wgpu` DX12) | 10–35 ms | ~3–5 s | ~6–11 s |
| `pycairo` 2D Vector Layer (only re-rasterized if animated) | 5–20 ms | ~1–3 s | ~2–6 s |
| GPU → CPU Readback (8 MB/frame) | 5–15 ms | ~1–2 s | ~2–5 s |
| FFmpeg H.264 Encoding (piped, concurrent on 16-thread CPU) | Overlapped (~5–15 ms) | ~2 s | ~4 s |
| **Total Estimated Wall Time** | **~25–85 ms / frame** | **~8–15 seconds** | **~15–30 seconds** |

Even with a conservative **5× safety margin** for complex procedural scenes, high-vertex Grease Pencil strokes, or 4× MSAA on Intel UHD 730, total render time stays around **1–2 minutes**—comfortably inside the **< 5 minutes** requirement.

---

## 7. Future Render-Style Extensibility

Because materials resolve through a `StylePipelineRegistry`, adding future visual styles (such as **Sci-Fi PBR + HDR Bloom + ACES Tone Mapping**, **Sub-frame Temporal Motion Blur**, or **Hatching/Sketch Shaders**) requires only registering new WGSL shader pairs and optional post-passes—without altering the scene graph, animation runtime, CLI, or 2D/3D compositor.
