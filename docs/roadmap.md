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

## V2 Evolution Roadmap (Harmonized with Audit Specifications)

Following completion of the MVP (Phases 0–5) and the visual/architecture audit in `docs/revisi/`, the next generation of HCE is organized into three focused, acceptance-gated phases (**Phases 6–8**). Note that **audio remains explicitly out of scope** per `PROJECT_SPEC.md`.

---

## Phase 6 — Asset Pipeline & Procedural Modeling (Stage A)
**Status:** `DONE` (Verified: 51/51 pytest passing, `mypy --strict` 0 errors, `ruff` 0 errors, Phase 6 `.glb` + procedural modeling + defringed sprite diorama showcase visually verified at 1280×720 in 1.32s)  
**Design Docs:** [docs/specs/ASSET_PIPELINE.md](specs/ASSET_PIPELINE.md) · [docs/architecture/asset-pipeline.md](architecture/asset-pipeline.md) · [docs/api/phase6-asset-pipeline.md](api/phase6-asset-pipeline.md)

### Scope
- [x] **Asset Taxonomy & Schema (`hce.assets.schema`):** Versioned `asset.json` Pydantic model (`id`, `kind`, `category`, `style`, `source`, `pivot`, `units`, `dimensions`, `tags`, `alpha_mode`, `prompt_provenance`) and `assets/{library,generated,benchmarks,manifests}` scaffolding.
- [x] **Asset Registry & AI Discovery (`hce.assets.registry`):** Deterministic catalog scanner (`assets/manifests/catalog.json`) and multi-criteria search (`hce asset search --json`).
- [x] **3D Mesh Importer & Normalization (`hce.assets.importer`):** Zero-extra-dependency `.obj` and glTF 2.0 `.glb`/`.gltf` import with right-handed Y-up validation, triangulation, normal/UV repair, real-world meter scaling, `bottom_center`/`center`/`origin` pivot normalization, and mtime-keyed mesh caching into `MeshData`.
- [x] **Sprite Alpha-Cutout & Defringe Pipeline (`hce.assets.cutout`):** Scanline border flood-fill masking, soft edge feathering, multi-pass neighbor RGB defringing, and safe transparent padding (`hce asset cutout`); added `texture_wrap: "repeat" | "clamp"` in `MaterialSpec` and automatic `clamp-to-edge` sampling on `sprite` / `image_plane` geometry.
- [x] **Asset Validator (`hce.assets.validator`):** Automated bounds, triangle budget, white-fringe alpha halo detection, and metadata integrity checks.
- [x] **Procedural Modeling Operators (`hce.geometry.modeling`):** `extrude_polygon` (ear-clipping concave + bevels), `bevel_box`, `lathe_profile`, and `loft_profiles` (auto outward winding), exposed in `SceneSpec` (`schema_version: "1.1"`, backward-compatible with `"1.0"`) and `SceneBuilder`.
- [x] **CLI, Tests & Showcase:** `hce asset init/register/import/cutout/search/validate`, `tests/test_procedural_modeling.py`, `tests/test_asset_pipeline.py`, `docs/api/phase6-asset-pipeline.md`, and `examples/phase6_asset_showcase.py`.

### Acceptance Criteria
- An AI Agent can register, search, validate, and import `.glb`/`.obj` 3D assets and alpha-cutout 2D sprites via CLI or Python API, combine them with procedural `extrude`/`bevel`/`lathe`/`loft` meshes in a scene, and render cleanly with zero white-fringe seams or UV wrap artifacts.

---

## Phase 7 — Atmospheric, Material & Lighting Upgrade (Stage B)
**Status:** `DONE` (Verified: 55/55 pytest passing, `mypy --strict` 0 errors, `ruff` 0 errors, Phase 7 atmospheric morning-haze + normal/roughness maps + spotlight diorama visually verified at 1280×720 in 1.51s)  
**Design Docs:** [docs/specs/VISUAL_DIRECTION.md](specs/VISUAL_DIRECTION.md) · [docs/architecture/rendering-pipeline.md](architecture/rendering-pipeline.md) · [docs/api/phase7-atmosphere-and-materials.md](api/phase7-atmosphere-and-materials.md)

### Scope
- [x] **Distance Fog & Atmospheric Haze (WGSL):** Configurable `linear`/`exp`/`exp2` distance fog (`FogConfig`: color, start, end, density, vertical `height_falloff`/`height_base`, and `affect_backdrops=False` protection) smoothly blending 3D terrain and midground into 2D painted backdrops.
- [x] **Surface Material Depth (WGSL):** Screen-space tangent normal mapping (`normal_map_path`, `normal_strength`, zero extra vertex attributes) and roughness-modulated stylized toon specular & rim highlights (`roughness`, `roughness_map_path`) while preserving crisp Pass 3 geometric ink outlines.
- [x] **Spot Lights & Extended Lighting:** Added `spot` light type (`inner_cone_deg`, `outer_cone_deg`, smooth cone falloff, quadratic distance attenuation, toon diffuse + gloss-scaled specular) alongside existing `directional`, `ambient`, and `point` lights.
- [x] **SceneBuilder, CLI, Tests & Showcase:** Exposed `set_fog`, `add_light(light_type="spot")`, `add_material(normal_map_path/roughness/roughness_map_path/receive_fog)`, `hce style fog`, `hce light add --type spot`, `tests/test_phase7_atmosphere_and_materials.py`, `docs/api/phase7-atmosphere-and-materials.md`, and `examples/phase7_atmospheric_diorama.py`.

### Acceptance Criteria
- A stylized hybrid 2D/3D outdoor scene renders seamlessly into a painted backdrop via atmospheric fog, with normal-mapped surfaces and spot-lit hero accents passing automated D3D12/Vulkan GPU tests within the `< 5 min` 5-second scene budget.

---

## Phase 8 — Scene Intelligence, Visual Validation & Regression (Stage C)
**Status:** `NEXT` ([ADR-0008](adr/0008-scene-intelligence-and-visual-validation.md) accepted)  
**Design Docs:** [docs/specs/SCENE_INTELLIGENCE.md](specs/SCENE_INTELLIGENCE.md) · [docs/specs/ANIMATION_SYSTEM.md](specs/ANIMATION_SYSTEM.md) · [docs/architecture/scene-intelligence.md](architecture/scene-intelligence.md)

### Scope
- [ ] **Versioned `ScenePlan` & 5-Pass Workflow (`hce.intelligence.plan`):** Structured pre-build schema (brief, benchmark style, `scale_reference`, palette, per-object `asset | procedural | ai_assisted` strategy, lighting/camera plan) and `hce plan init/validate`.
- [ ] **Visual Benchmark Library (`hce.intelligence.benchmark`):** Starter style packs under `assets/benchmarks/` (`stylized_morning_meadow`, `scifi_tech_motion`, `flat_editorial_toon`) with palette/contrast/lighting target bands.
- [ ] **Gate A & Gate B Automated Validator (`hce.intelligence.validator`):** Pure local NumPy + Pillow diagnostics (`< 200 ms/frame`) computing exposure/contrast, palette distance, Sobel silhouette edge contrast, hero frustum coverage, and depth separation; outputs structured JSON (`status`, `overall_score`, `metrics`, `issues[]`, `recommended_actions[]`) via `hce validate visual`.
- [ ] **Animation Plausibility Validator & Secondary Motion (`hce.intelligence.anim_validator` + `hce.motion`):** `hce animate validate` detecting ground penetration, velocity/acceleration spikes, and linear robotic motion; add deterministic `pendulum` and `impact_recoil` motion modifiers.
- [ ] **Cross-Vendor Visual Regression Suite (`tests/test_visual_regression.py`):** Automated golden-metric / PSNR-MAE visual regression tests protecting core stylized, hybrid, fog, and line-art renders across Intel and AMD Radeon GPUs.

### Acceptance Criteria
- An AI Agent can author a `ScenePlan`, execute the 5-pass workflow, run `hce plan validate`, `hce validate visual`, and `hce animate validate` to receive actionable machine-readable JSON diagnostics, and pass the automated visual regression suite offline.

---

## Audit Traceability Matrix (`docs/revisi/ROADMAP.md` → Unified Roadmap)

The user's external audit archive in `docs/revisi/` is preserved intact for reference. Every item from `docs/revisi/ROADMAP.md` maps to our unified roadmap as follows:

| Audit Roadmap Item (`docs/revisi/ROADMAP.md`) | Unified HCE Roadmap Mapping | Current Status |
| :--- | :--- | :--- |
| Phase 0 — Core Engine Stabilization & Foundation | Phases 0–2 (Runtime, `SceneSpec`, `wgpu` DX12/Vulkan, `pytest`/`mypy`/`ruff`) | `DONE` |
| Phase 1 — Asset Pipeline & Library System | **Phase 6 (Stage A)** — `hce.assets` (`asset.json`, registry, `.glb`/`.obj`, cutout, validator) | `DONE` |
| Phase 2 — Procedural Modeling Foundation | **Phase 6 (Stage A)** — `hce.geometry.modeling` (`extrude`, `bevel`, `lathe`, `loft`) | `DONE` |
| Phase 3 — Visual Direction & Lighting System | Phases 2 & 4 (`DONE`: toon/flat/gradient/line-art/shadows) + **Phase 7 (Stage B)** (fog, normal/roughness maps, spot lights) | `DONE` |
| Phase 4 — Scene Intelligence & Progressive Construction | **Phase 8 (Stage C)** — `ScenePlan`, 5-pass workflow, Benchmark Library | `PLANNED` |
| Phase 5 — Hybrid 2D/3D Integration | Phase 4 (`DONE`: sprites, image planes, 3D strokes, `pycairo`) + **Phase 6** (official cutout & `clamp-to-edge`) | `DONE` |
| Phase 6 — Motion & Animation System | Phase 3 (`DONE`: 22 easings, Bezier, arcs, spring, squash/stretch, anticipation) + **Phase 8** (`pendulum`, `impact_recoil`, validator) | `DONE (core) + Phase 8` |
| Phase 7 — Camera, Composition & Video Export | Phase 5 (`DONE`: orbit/dolly/framing, multi-shot, postprocess, FFmpeg MP4, 116.58s 1080p) | `DONE` |
| Phase 8 — Visual Validation, Testing & QA | **Phase 8 (Stage C)** — Gate A/B/C JSON validation + visual regression suite | `PLANNED` |
| *(Out of Scope)* Audio Sync Foundation | Explicitly excluded per `PROJECT_SPEC.md` Section 2.1 | `OUT OF SCOPE` |

---

## Long-Term Post-V2 Backlog
- Additional pluggable render styles: Stylized Sci-Fi Emissive/HDR Bloom + ACES, PBR metallic/roughness + IBL, hatching/sketch shaders.
- Sub-frame temporal motion blur accumulation.
- GPU instancing / MoGraph-style cloners & effectors for large procedural motion graphics.
- Isolated C++/Rust native acceleration if CPU geometry generation ever profiles as a bottleneck.
