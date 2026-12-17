# Hybrid Cinematic Engine (HCE) — Development Roadmap

**Project Directory:** `e:\APLIKASI\engine`  
**Development Model:** Incremental, Acceptance-Gated Phases  

Every phase below must satisfy all five Engineering Standards from `PROJECT_SPEC.md` Section 9 before being marked complete:
1. Implementation
2. Automated Tests (`pytest`, `mypy --strict`, `ruff`)
3. Documentation
4. Acceptance Criteria Verification
5. Roadmap Status Update

---

## Phase 0 — Technical Research and Architecture
**Status:** `DONE` (Approved — Alternative A selected; ADRs 0001–0006 accepted)

### Goals
- Inspect local Windows hardware, GPU capabilities, and installed toolchains.
- Research rendering technologies, graphics APIs, headless rendering, 2D/3D composition, and motion mathematics.
- Compare at least two viable architecture alternatives and document the recommended solution.
- Establish initial repository layout, architecture docs, roadmap, and ADRs.

### Deliverables
- [x] Local Windows environment & GPU audit (`Intel UHD Graphics 730`, Vulkan `1.3.286`, DX12, Python `3.13.15`/`3.14.7`, FFmpeg `9.1`)
- [x] Initial repository scaffolding (`README.md`, `.gitignore`, `pyproject.toml`, `src/hce/`, `tests/`, `examples/`)
- [x] `docs/architecture/overview.md`
- [x] `docs/architecture/technology-decisions.md`
- [x] `docs/architecture/rendering-pipeline.md`
- [x] `docs/architecture/animation-system.md`
- [x] `docs/roadmap.md`
- [x] Architecture Decision Records (`docs/adr/0001` – `0006`)

### Exit Gate
- User/stakeholder reviews and approves the Phase 0 technology decisions (Python 3.13+ + `wgpu-py` DX12/Vulkan + `pycairo` + FFmpeg) before Phase 1 coding begins.

---

## Phase 1 — Core Runtime & Scene System
**Status:** `DONE` (Verified: 16/16 pytest passing, `mypy --strict` 0 errors, `ruff` 0 errors, CLI & API acceptance verified)

### Scope
- [x] Isolated Python `3.13.15` `.venv` with all core and dev wheels (`numpy`, `pydantic`, `pyyaml`, `typer`, `wgpu`, `pillow`, `pycairo`, `pytest`, `mypy`, `ruff`).
- [x] `hce.core`: runtime config, structured JSON/text logging, typed error hierarchy, deterministic right-handed 3D math (`compose_trs`, Euler/Quaternion, AABB, normal transforms).
- [x] `hce.scene`: versioned `SceneSpec` (`schema_version: "1.0"`), object hierarchy, cycle detection, local/world transform resolution, deterministic JSON/YAML serialization & JSON Schema export.
- [x] `hce.geometry`: validated `MeshData`, mesh operations (`transform_mesh`, `merge_meshes`, `convert_to_flat_shaded`), primitives (`cube`, `sphere`, `plane`, `cylinder`, `cone`, `custom_mesh`, `procedural_surface`).
- [x] `hce.api` & `hce.cli`: `init_project`, `SceneBuilder`, and `hce` CLI (`info`, `init`, `schema export`, `scene create/validate/inspect`, `object add/update/remove/list`) with `--json` output.
- [x] Automated tests (`tests/`), API/CLI documentation (`docs/api/phase1-core-runtime.md`), and runnable examples (`examples/phase1_basic_scene.py`, `examples/phase1_basic_scene.yaml`).

### Acceptance Criteria
- An AI Agent can create a multi-object hierarchical 3D scene via CLI or Python API, save it to JSON/YAML, reload it deterministically, and validate all local/world transforms and geometry buffers with passing automated tests.

---

## Phase 2 — Headless Rendering Foundation
**Status:** `DONE` (Verified on Intel UHD Graphics 730 via both D3D12 & Vulkan: 24/24 pytest passing, `mypy --strict` 0 errors, `ruff` 0 errors, headless PNG showcase visually verified)

### Scope
- [x] Verified `wgpu 0.33.0` headless adapter/device creation on **Intel(R) UHD Graphics 730** across both `D3D12` and `Vulkan`.
- [x] `hce.graphics`: thin `wgpu` Graphics Abstraction Layer (`GpuContext`, `GpuInfo`, `OffscreenTarget`, `GpuMesh`, cross-vendor adapter ranking & `HCE_GPU_BACKEND` override).
- [x] `hce.renderer`: `PerspectiveCamera` & `OrthographicCamera` (WebGPU `[0, 1]` NDC), directional/ambient/point lighting, `depth32float` shadow map (3×3 PCF), stylized WGSL shaders (`flat`, `gradient`, `toon`, `textured`, back-to-front `transparent`), 4× MSAA resolve, and AI framing diagnostics.
- [x] `hce.export.png`: deterministic RGBA8 PNG frame writer (`save_png`).
- [x] Extended `SceneSpec`/`Scene`/`SceneBuilder` (`LightSpec`, `add_light`) and `hce` CLI (`material add`, `camera add`, `light add`, `preview`, `render-frame`).
- [x] Automated GPU integration tests (`tests/test_camera_and_lights.py`, `tests/test_headless_renderer.py`), docs (`docs/api/phase2-rendering.md`), and showcase (`examples/phase2_stylized_scene.py`).

### Acceptance Criteria
- HCE headlessly renders a multi-object 3D scene (with toon/flat/gradient materials, lighting, and shadows) to valid PNG images on Windows without opening any window or calling any external 3D application, verified via automated render tests.

---

## Phase 3 — Deterministic Animation & Motion Mathematics
**Status:** `DONE` (Verified: 33/33 pytest passing, `mypy --strict` 0 errors, `ruff` 0 errors, 6-frame contact sheet visually verified, deterministic PNG sequence verified at ~37.7 ms/frame on Intel UHD 730)

### Scope
- [x] `hce.motion`: 22 named easing curves, exact `cubic_bezier`, `accel_decel_profile`, 3D `arc` & `catmull_rom` paths, quaternion `slerp`, `anticipation`, closed-form & fixed-substep (`240 Hz`) `spring_damper`, volume-preserving `squash_stretch`, `oscillation`, `overlap_delay`, and `posterize_time`.
- [x] `hce.animation` & `hce.scene`: versioned animation schema (`AnimationClipSpec`, `PropertyTrackSpec`, `KeyframeSpec`, 6 `MotionModifierSpec`s), pure deterministic `evaluate_scene_animations(spec, time)` supporting object & camera tracks, clip sequencing, looping, and `override`/`additive` blending.
- [x] `hce.renderer.preview.render_contact_sheet`: multi-keyframe labeled grid preview for AI Agent visual feedback loops.
- [x] `hce.export.sequence.render_image_sequence`: deterministic zero-padded PNG sequence exporter reusing a single GPU context.
- [x] Extended `SceneBuilder` (`animate_object`, `animate_camera`, `add_animation_clip`) and `hce` CLI (`animate add/list`, `eval`, `preview --contact-sheet`, `render`).
- [x] Automated tests (`tests/test_motion_math.py`, `tests/test_animation_system.py`), docs (`docs/api/phase3-animation.md`), and showcase (`examples/phase3_bouncing_totem.py`).

### Acceptance Criteria
- An AI Agent can author an animated scene using keyframes and motion modifiers, generate a contact sheet preview, and render a deterministic PNG image sequence where re-evaluating arbitrary timestamps yields bit-identical states and frames.

---

## Phase 4 — Hybrid 2D/3D Composition & Stylized Line-Art
**Status:** `DONE` (Verified across D3D12 & Vulkan on Intel UHD 730: 38/38 pytest passing, `mypy --strict` 0 errors, `ruff` 0 errors, full hybrid 2D/3D + Grease Pencil + ink line-art showcase visually verified)

### Scope
- [x] Verified `pycairo 1.29.2` static Windows wheel and `rgba16float` MSAA 4× MRT G-buffer support.
- [x] Pass 3 **Stylized Line-Art (WGSL)**: fullscreen screen-space depth/normal/object-ID edge detection + optional per-object inverted-hull contours (`LineArtConfig`, per-object `outline_enabled`).
- [x] World-space 2D in `hce.hybrid2d`: `ImagePlaneGeometry`, camera-facing `SpriteGeometry` (`spherical`/`cylindrical` billboards with alpha cutout), and Grease Pencil-inspired `Stroke3DGeometry` (parallel-transport depth-tested 3D vector strokes).
- [x] Screen-space 2D composition layers (`Layer2DSpec` / `pycairo`): `background` and `foreground` vector layers (`line`, `rect`, `circle`, `text`, `image`) composited with exact premultiplied Porter-Duff `source-over` blending.
- [x] Extended `SceneBuilder` (`add_image_plane`, `add_sprite`, `add_stroke_3d`, `set_line_art`, `add_2d_layer`) and `hce` CLI (`object add --type image_plane|sprite|stroke_3d`, `style line-art`, `layer2d add/list`).
- [x] Automated tests (`tests/test_hybrid2d.py`), docs (`docs/api/phase4-hybrid2d.md`), and showcase (`examples/phase4_hybrid_scene.py`).

### Acceptance Criteria
- A single headlessly rendered scene combines stylized 3D objects with crisp ink outlines, depth-tested world-space 2D sprites/strokes, and anti-aliased 2D vector overlays without alpha fringing.

---

## Phase 5 — Cinematic Output & Video Export
**Status:** `DONE` (Verified: 42/42 pytest passing, `mypy --strict` 0 errors, `ruff` 0 errors; full 5-second 1920×1080 @ 30fps multi-shot Hybrid 2D/3D MP4 exported in **116.58s** on Intel UHD 730 D3D12 — well under the < 5 minutes target!)

### Scope
- [x] `hce.renderer.choreography`: cinematic camera choreography (`create_orbit_camera_clip`, `create_dolly_camera_clip`, `compute_framing_camera`) and multi-shot sequencing (`ShotSpec`, `resolve_active_shot` with `cut` and `fade_black` transitions).
- [x] `hce.renderer.postprocess`: deterministic stylized post-processing (`PostProcessConfig`: quarter-res bloom/glow, exposure, contrast, saturation, RGB tint, cached radial vignette, fade-to-black).
- [x] `hce.export.video`: zero-temp-file streaming `FFmpeg` MP4 exporter (`libx264`, `yuv420p`, `+faststart`, optional `--keep-frames`, `ffprobe` metadata verification).
- [x] Performance optimizations: GPU offscreen/shadow/texture target reuse, cached static `pycairo` 2D layers, exact `uint16` premultiplied compositor, and cached vignette mask (slashing 1080p 5s export from 204s down to **116.58s** on Intel UHD 730).
- [x] Extended `SceneBuilder` (`orbit_camera`, `dolly_camera`, `add_shot`, `set_post_process`) and `hce` CLI (`shot add/list`, `style post-process`, `export`).
- [x] End-to-end tests (`tests/test_cinematic_export.py`), AI Agent Quickstart (`docs/ai-agent-quickstart.md`), Phase 5 docs (`docs/api/phase5-cinematic-export.md`), and complete 5-second 1080p showcase (`examples/phase5_cinematic_short.py`).

### Acceptance Criteria
- An AI Agent can author a complete multi-shot 5-second stylized hybrid 2D/3D animation from a programmatic spec or Python script, inspect it via contact-sheet preview, and export a final `.mp4` video headlessly in under 5 minutes.

---

## Post-MVP Roadmap (Future Versions)
*(Explicitly deferred until Phases 1–5 pass all acceptance gates)*
- Additional pluggable render styles: Stylized Sci-Fi Emissive/HDR Bloom + ACES, PBR metallic/roughness + IBL, hatching/sketch shaders.
- Sub-frame temporal motion blur accumulation.
- External mesh import (`.glb`/`.gltf`) plugging directly into `MeshData`.
- GPU instancing / MoGraph-style cloners & effectors for large procedural motion graphics.
- Isolated C++/Rust native acceleration if CPU geometry generation ever profiles as a bottleneck.
