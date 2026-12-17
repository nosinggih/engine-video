# Hybrid Cinematic Engine (HCE)
## Master Project Specification (Harmonized v2.0)

**Project:** Hybrid Cinematic Engine  
**Abbreviation:** HCE  
**Project Type:** Independent 3D & Hybrid 2D/3D Animation Engine  
**Primary Interface:** CLI (`hce`) and Programmatic Python API (`hce.api`)  
**Execution Model:** Headless / CLI-First (Zero GUI)  
**Primary User:** AI Agents (Agent-Agnostic)  
**Platform Target:** Windows 11 (Cross-Vendor GPUs: Intel UHD/Arc & AMD Radeon via DirectX 12 / Vulkan)  
**Project Directory:** `e:\APLIKASI\engine`  
**Status:** MVP Foundation Complete (Phases 0–5 Verified) · Advancing to V2 (Phases 6–8: Asset Pipeline, Renderer Visual Upgrade, Scene Intelligence)  

---

# 1. Vision

Hybrid Cinematic Engine (HCE) is an independent, AI-native cinematic animation engine designed to create, construct, animate, render, and export stylized 3D and hybrid 2D/3D animation without relying on traditional 3D applications such as Blender, Unreal Engine, Godot, or browser-bound Three.js.

Unlike GUI-first DCC tools, every operation in HCE is performed through code, CLI commands, versioned machine-readable scene specifications (JSON/YAML), and programmatic APIs.

HCE owns its scene management, runtime, animation architecture, rendering pipeline, asset management, scene intelligence planning, and production workflow. External low-level libraries (`wgpu`, `numpy`, `pycairo`, `pillow`, `FFmpeg`, mesh parsers) are permitted when they serve HCE's independence and quality goals.

---

# 2. Core Principles

1. **AI-first, not GUI-first:** Headless execution with structured CLI (`--json`), Python API, and fast Contact Sheet visual previews.
2. **Independent rendering & animation runtime:** Zero runtime dependency on Blender, Unreal, Godot, or Three.js.
3. **Hybrid 2D and 3D composition:** Native coexistence of 3D geometry, world-space sprites/image planes/3D strokes, ink line-art, and `pycairo` 2D layers.
4. **Stylized cinematic visual production:** Reference-driven stylized aesthetics (toon, flat, gradient, hand-painted textures, Grease Pencil line art) with modular extensibility.
5. **Hybrid scene construction:** Combines **Asset-Based Reuse**, **Procedural Modeling**, and **AI-Assisted Asset Creation** (primitives are allowed for blocking/simple shapes, not as the default for production-quality hero objects).
6. **Physics-informed, principle-based animation:** Implements the 12 traditional animation principles mathematically with artistic control.
7. **Deterministic evaluation:** Given the same scene, animation config, and timestamp `t`, evaluation and rendering are reproducible regardless of seek order.
8. **Cross-vendor local Windows performance:** Runs reliably on Intel and AMD Radeon GPUs (DX12 / Vulkan; no NVIDIA/CUDA lock-in) and renders a 5-second scene locally in **under 5 minutes**.
9. **Agent-agnostic integration:** Usable by Codex, Claude Code, Antigravity, and custom orchestrators without vendor lock-in.
10. **Visual quality validated against references:** Code completion alone is insufficient—production quality is verified via rendered outputs, Gates A/B/C, and visual regression benchmarks.

---

# 3. Integrated Subsystems

## 3.1 Engine Core (`hce.core`, `hce.scene`, `hce.geometry`) — *Verified (Phase 1)*
- Runtime configuration, structured logging, typed exceptions, deterministic right-handed 3D math.
- Versioned scene specifications (`schema_version`), object hierarchies, local/world transform resolution, cycle validation, JSON/YAML serialization, and JSON Schema export.
- Validated triangle mesh representation (`MeshData`), primitives, custom meshes, and procedural modeling utilities.

## 3.2 Rendering & Hybrid 2D/3D Engine (`hce.graphics`, `hce.renderer`, `hce.hybrid2d`) — *Verified (Phases 2 & 4) · Expanding in Phase 7*
- Thin `wgpu` Graphics Abstraction Layer targeting DirectX 12 and Vulkan headlessly (zero GUI window).
- Perspective and orthographic cameras, directional/ambient/point lights (expanding to spot lights), `depth32float` soft shadows, stylized shaders (`flat`, `gradient`, `toon`, textured, transparent; expanding to normal maps, roughness, and atmospheric fog/haze).
- Pass 3 stylized ink line-art (screen-space depth/normal/object-ID edge detection + optional inverted hull).
- World-space 2D (`image_plane`, `sprite` billboards, Grease Pencil `stroke_3d`) and screen-space `pycairo` 2D vector/image layers composited with premultiplied alpha.
- Fast single-frame and multi-keyframe Contact Sheet previews with AI framing diagnostics.

## 3.3 Animation System (`hce.animation`, `hce.motion`) — *Verified (Phase 3) · Validator in Phase 8*
- Deterministic timeline, clips, tracks, keyframes (`step`, `linear`, `bezier`, `arc`, `catmull_rom`, `slerp`), override/additive blending, object & camera animation.
- Reusable motion utilities implementing the 12 principles of animation: easing curves, acceleration/deceleration, anticipation, analytic & fixed-substep (`240 Hz`) spring-damper follow-through, overlapping action delay, volume-preserving squash & stretch, secondary oscillation, and posterize-time.
- See [docs/specs/ANIMATION_SYSTEM.md](docs/specs/ANIMATION_SYSTEM.md) and [docs/architecture/animation-system.md](docs/architecture/animation-system.md).

## 3.4 Asset Pipeline (`hce.assets`, `hce.geometry.modeling`) — *Target: Phase 6*
- Structured asset library (`assets/library/`, `assets/generated/`, `assets/benchmarks/`) with versioned metadata (`asset.json`: identity, category, style tags, dimensions, pivot/origin, license, version).
- Multi-criteria asset discovery (`hce asset search`), validation, dependency tracking, and caching.
- Hybrid construction workflow:
  1. **Asset-Based Construction:** Import and reuse `.glb`/`.gltf`/`.obj` meshes, textures, sprites, and backdrops with automatic scale/pivot normalization.
  2. **Procedural Modeling:** Beyond primitives—reusable `extrude`, `bevel`, `lathe/revolve`, `loft`, and parametric generators.
  3. **AI-Assisted Asset Creation:** Provider-agnostic intake pipeline for AI-generated textures, backdrops, alpha-cutout sprites, and 3D meshes, strictly validated before scene use.
- See [docs/specs/ASSET_PIPELINE.md](docs/specs/ASSET_PIPELINE.md) and [docs/architecture/asset-pipeline.md](docs/architecture/asset-pipeline.md).

## 3.5 Scene Intelligence & Visual Validation (`hce.intelligence`) — *Target: Phase 8*
- Translates visual references and production briefs into structured, versioned **`ScenePlan`** specifications (object breakdown, relative dimensions, per-object construction strategy, material/lighting/camera plan).
- Enforces **Progressive Construction** (Pass 1 Blocking → Pass 2 Silhouette → Pass 3 Visual Detail → Pass 4 Lighting & Composition → Pass 5 Final Validation).
- Maintains a **Visual Benchmark Library** (`assets/benchmarks/<style-id>/`) and executes automated **Quality Gates**:
  - **Gate A (Structural Validation):** Scene completeness, hierarchy, dimensions, camera/lighting/material presence, animation sanity.
  - **Gate B (Visual Validation):** Color palette, silhouette/edge metrics, framing coverage, and structured refinement reports (`issues[]`, `recommended_actions[]`) enabling targeted fixes without rebuilding the whole scene.
  - **Gate C (Final Approval):** Rendered preview + report reviewed by user.
- Visual regression test suite comparing rendered benchmarks against approved baselines.
- See [docs/specs/SCENE_INTELLIGENCE.md](docs/specs/SCENE_INTELLIGENCE.md), [docs/specs/VISUAL_DIRECTION.md](docs/specs/VISUAL_DIRECTION.md), and [docs/architecture/scene-intelligence.md](docs/architecture/scene-intelligence.md).

## 3.6 Production Interface & Export (`hce.api`, `hce.cli`, `hce.export`) — *Verified (Phases 1–5)*
- High-level Python SDK (`SceneBuilder`, `init_project`) and `hce` CLI with consistent `--json` envelopes and actionable typed errors.
- Cinematic camera choreography (`orbit`, `dolly`, framing helpers), multi-shot `ShotSpec` sequencing (`cut`, `fade_black`), and stylized post-processing (bloom, color grading, vignette).
- Deterministic PNG image sequences and zero-temp-file streaming `FFmpeg` MP4 export (`libx264`, `yuv420p`, `+faststart`) verified via `ffprobe`.

---

# 4. Non-Goals (Current Scope)

The following remain explicitly outside current scope:
- Full Blender or Unreal Engine GUI replacement / interactive viewport editor.
- Photorealistic path-traced rendering.
- Game engine / real-time multiplayer runtime.
- Audio synthesis, voiceover, or full video editing NLE (audio remains excluded from HCE core).
- Advanced skeletal character rigging, facial animation, and lip synchronization.
- Fluid simulation and full stateful rigid-body physics engines.
- AI model training.

---

# 5. Quality & Engineering Standards

Every phase must pass all gates before being marked `DONE`:
1. Modular, strictly typed implementation (`mypy --strict`, `ruff` clean).
2. Automated unit, integration, determinism, and render verification tests (`pytest`).
3. Visual verification of actual rendered images/contact sheets/videos.
4. Up-to-date documentation, runnable examples, and Architecture Decision Records (`docs/adr/`).
5. Updated [docs/roadmap.md](docs/roadmap.md).

---

# 6. Definition of Success (End-to-End Production Workflow)

HCE reaches full V2 production readiness when an AI Agent can autonomously:
1. Receive a visual reference and production brief.
2. Produce a structured `ScenePlan` decomposing subjects, environment, proportions, lighting, and per-object construction strategies.
3. Discover/reuse library assets, generate procedural geometry (`extrude`/`bevel`/`lathe`), or intake validated AI-assisted assets (backdrops, textures, alpha-cutout sprites, `.glb` meshes).
4. Assemble a visually coherent hybrid 2D/3D scene with atmospheric depth, stylized materials, and ink line-art.
5. Animate objects and multi-shot cameras deterministically using physics-informed 12-principles motion.
6. Validate visual quality via Contact Sheet previews and Gate A/B reports, refining targeted elements iteratively.
7. Export a final high-quality MP4 video headlessly on local Windows Intel or AMD Radeon hardware in **under 5 minutes** for a 5-second scene.
