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
**Status:** `IN PROGRESS` (Deliverables authored; awaiting stakeholder review & approval to begin Phase 1)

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
**Status:** `PENDING`

### Scope
- Set up isolated Python 3.13 `.venv` and install Phase 1 dependencies (`numpy`, `pydantic`, `pyyaml`, `typer`, `pytest`, `mypy`, `ruff`).
- Implement `hce.core`: runtime config, structured JSON logging, typed exceptions, deterministic 3D math (vectors, quaternions, 4×4 TRS matrices).
- Implement `hce.scene`: versioned `Scene` schema (`schema_version: "1.0"`), object hierarchy (parent-child), local & world transform resolution, JSON/YAML serialization & JSON Schema export.
- Implement `hce.geometry`: procedural mesh representation (`MeshData`: positions, normals, uvs, indices) and primitive builders (`cube`, `sphere`, `plane`, `cylinder`, `cone`, `custom_mesh`, plus optional beveled edges).
- Implement initial `hce.api` and `hce.cli` (`init`, `scene create/inspect/validate`, `object add/update/delete`, `schema export`) with `--json` structured output.

### Acceptance Criteria
- An AI Agent can create a multi-object hierarchical 3D scene via CLI or Python API, save it to JSON/YAML, reload it deterministically, and validate all local/world transforms and geometry buffers with passing automated tests.

---

## Phase 2 — Headless Rendering Foundation
**Status:** `PENDING`

### Scope
- Install `wgpu` and `pillow`; verify headless offscreen adapter/device creation on the local **Intel UHD Graphics 730** (D3D12 & Vulkan).
- Implement `hce.graphics`: thin `wgpu` Graphics Abstraction Layer (adapter selection, `HCE_GPU_BACKEND` override, offscreen `GPUTexture` targets, MSAA resolve, aligned staging buffer readback).
- Implement `hce.material`: `flat`, `gradient`, `toon` (stepped diffuse + rim + specular), `textured`, and `transparent` materials via pluggable WGSL shader pipelines.
- Implement `hce.renderer`: `PerspectiveCamera` and `OrthographicCamera`, directional/ambient/point lighting, Pass 1 shadow map, Pass 2 MRT main 3D pass, configurable resolution.
- Implement `hce.renderer.preview`: single-frame fast preview & framing/visibility diagnostics JSON.
- Implement `hce.export.png`: PNG frame writer.
- Extend CLI (`material`, `camera`, `preview`, `render-frame`).

### Acceptance Criteria
- HCE headlessly renders a multi-object 3D scene (with toon/flat/gradient materials, lighting, and shadows) to valid PNG images on Windows without opening any window or calling any external 3D application, verified via automated render tests.

---

## Phase 3 — Deterministic Animation & Motion Mathematics
**Status:** `PENDING`

### Scope
- Implement `hce.animation`: `Timeline`, `AnimationClip`, `PropertyTrack`, `Keyframe`, interpolation (`step`, `linear`, `bezier`, `catmull_rom`, `slerp`), clip sequencing/blending, and pure `evaluate(scene, t) -> EvaluatedScene`.
- Implement `hce.motion`: reusable motion utilities & modifiers covering the traditional animation principles:
  - Ease In / Ease Out & acceleration/deceleration profiles
  - Arc-based 3D movement
  - Anticipation & overshoot
  - Analytic & fixed-substep Spring-Damper follow-through
  - Overlapping action (hierarchical parent-child delay)
  - Volume-preserving Squash & Stretch
  - Procedural oscillation & secondary motion
  - Timing / posterize-time ("on 2s")
- Implement multi-keyframe **Contact Sheet Preview** (`hce preview --contact-sheet`) for AI Agent visual inspection.
- Implement deterministic PNG image-sequence rendering (`hce render`).

### Acceptance Criteria
- An AI Agent can author an animated scene using keyframes and motion modifiers, generate a contact sheet preview, and render a deterministic PNG image sequence where re-evaluating arbitrary timestamps yields bit-identical states and frames.

---

## Phase 4 — Hybrid 2D/3D Composition & Stylized Line-Art
**Status:** `PENDING`

### Scope
- Install `pycairo` and verify Windows wheel operation.
- Implement Pass 3 **Stylized Line-Art**: screen-space depth/normal/object-ID edge detection WGSL pass + optional per-object inverted-hull outlines.
- Implement world-space 2D in `hce.hybrid2d`: 2D sprites/billboards, 3D image planes, and Grease Pencil-inspired 3D vector strokes rendered as camera-facing depth-tested ribbons.
- Implement screen-space 2D composition layers (`background_2d`, `foreground_2d`) via `pycairo` (vector paths, strokes, shapes, overlays, typography) with linear premultiplied alpha compositing in Pass 4.
- Extend schema, Python API, and CLI for 2D layers, sprites, and line-art controls.

### Acceptance Criteria
- A single headlessly rendered scene combines stylized 3D objects with crisp ink outlines, depth-tested world-space 2D sprites/strokes, and anti-aliased 2D vector overlays without alpha fringing.

---

## Phase 5 — Cinematic Output & Video Export
**Status:** `PENDING`

### Scope
- Implement cinematic camera choreography: camera rail/arc paths, damped look-at targets, FOV animation, staging framing helpers, and multi-shot scene sequencing.
- Implement Pass 4 basic post-processing: sRGB/color grading controls, optional stylized bloom/glow accent pass, vignette.
- Implement `hce.export.video`: streaming raw RGBA frames directly to `FFmpeg` `stdin` to export H.264 `.mp4` (plus configurable codec/CRF/resolution/FPS), alongside optional PNG sequence retention.
- Benchmark a full 5-second hybrid 2D/3D animated scene (1080p @ 30fps and 60fps) on local **Intel UHD Graphics 730** (and document AMD Radeon verification steps) to confirm completion well under the **< 5 minutes** target.
- Author end-to-end AI Agent documentation, JSON Schema reference, and complete runnable example projects in `examples/`.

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
