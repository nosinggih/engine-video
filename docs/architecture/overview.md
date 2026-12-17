# Hybrid Cinematic Engine (HCE) — Architecture Overview

**Status:** Proposed (Phase 0 Deliverable)  
**Target Environment:** Windows 11 (x64), Cross-Vendor GPUs (Intel UHD/Arc & AMD Radeon)  
**Execution Model:** Headless / CLI-First, AI-Agent Native  

---

## 1. Executive Summary

Hybrid Cinematic Engine (HCE) is a standalone, code-first 3D and hybrid 2D/3D animation engine built specifically for AI Agents to author, preview, animate, and render stylized cinematic video without external DCC tools (Blender, Unreal Engine, Godot) or browser-bound frameworks (Three.js).

HCE adopts a **clean two-tier architecture**:
1. **Engine Runtime, Scene, Motion & AI Layer (Python 3.13+ / NumPy / Pydantic / Typer):** Owns the scene graph, procedural geometry, deterministic animation runtime, physics-informed motion mathematics (12 animation principles), versioned scene specification, CLI, and Python scripting SDK.
2. **Native Headless GPU & Composition Layer (`wgpu-py` / `wgpu-native` on DX12 & Vulkan + WGSL + `pycairo` + FFmpeg):** Executes true offscreen GPU rendering (no window/GUI), stylized shading and line-art passes, 2D vector overlay composition, fast AI preview contact sheets, and streaming MP4 export.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    subgraph AI["AI Agents & Users (Codex, Claude Code, Antigravity, Custom)"]
        Spec["Scene Spec (.json / .yaml)"]
        Script["Python Procedural Script (.py)"]
        CLICmd["CLI Commands (hce ...)"]
    end

    subgraph Interface["Interface Layer (Agent-Agnostic)"]
        CLI["hce.cli (Typer + Structured JSON Output)"]
        API["hce.api (High-Level Python SDK)"]
        Schema["hce.scene.schema (Versioned Pydantic + JSON Schema)"]
    end

    subgraph Core["Engine Core Runtime"]
        SceneGraph["hce.scene (Hierarchy, Transforms, Serialization)"]
        Geometry["hce.geometry (Primitives, Bevels, Procedural Meshes)"]
        Material["hce.material (Flat, Gradient, Toon, Outline, Pluggable Styles)"]
        Anim["hce.animation (Deterministic Timeline, Tracks, Clips, Keyframes)"]
        Motion["hce.motion (12 Principles: Spring-Damper, Arcs, Anticipation, S&S)"]
        Camera["hce.renderer.camera (Perspective, Ortho, Cinematic Framing)"]
    end

    subgraph Render["Headless Rendering & Hybrid 2D/3D Layer"]
        GAL["hce.graphics (Thin wgpu GAL: DX12 / Vulkan Offscreen)"]
        Renderer3D["hce.renderer (3D Stylized Pass, Shadows, Line-Art Pass)"]
        Hybrid2D["hce.hybrid2d (Sprites, Image Planes, 3D Strokes, pycairo Overlays)"]
        Preview["hce.renderer.preview (Fast Single Frame & Contact Sheet)"]
    end

    subgraph Export["Output & Export Pipeline"]
        PNG["PNG Sequence Writer (Pillow)"]
        Video["FFmpeg Raw-Frame Pipe (MP4 / H.264)"]
    end

    Spec --> Schema
    Script --> API
    CLICmd --> CLI
    CLI --> API
    Schema --> SceneGraph
    API --> SceneGraph
    API --> Anim

    SceneGraph --> Geometry
    SceneGraph --> Material
    SceneGraph --> Camera
    Anim --> Motion
    Anim -->|"evaluate(scene, t) -> EvaluatedScene"| Renderer3D
    Anim -->|"evaluate(scene, t)"| Hybrid2D

    Renderer3D --> GAL
    Hybrid2D --> GAL
    GAL --> Preview
    GAL --> PNG
    GAL --> Video
```

---

## 3. Direct Answers to Phase 0 Architecture Questions

Per `PROJECT_SPEC.md` Section 11, this proposal answers all eight core architectural questions:

### 3.1 Which programming language is most appropriate?
**Python 3.13+ (strictly typed with `mypy --strict`, `pydantic` v2, and vectorized `numpy`) for the engine core, CLI, and API, paired with WGSL for GPU shaders.**
- **Why:** Our local environment inspection confirmed Python `3.13.15` and `3.14.7` are installed while no C++ compiler (MSVC/GCC/Clang/CMake) or Rust toolchain exists on the development machine. Heavy pixel/vertex/outline computation runs natively on the GPU via `wgpu-native` (Rust binary wheels), heavy array math runs in C via `numpy`, 2D vector drawing runs in C via `pycairo`, and video encoding runs in C via `FFmpeg`. Python acts as a crisp, high-velocity, AI-friendly orchestration and scene/animation runtime without sacrificing GPU rendering speed. See [ADR-0001](../adr/0001-primary-language-and-runtime.md).

### 3.2 Which rendering technology provides the best balance between independence and development effort?
**`wgpu-py` (`wgpu-native` targeting DirectX 12 and Vulkan) behind HCE's own thin Graphics Abstraction Layer (`hce.graphics`).**
- **Why:** Unlike Three.js, Godot, or Blender, `wgpu` imposes zero scene-graph or editor opinions—HCE owns 100% of its scene graph, shading styles, line-art algorithms, and 2D/3D compositor. Unlike raw Vulkan/DX12 in C++, `wgpu` eliminates thousands of lines of synchronization boilerplate and ships prebuilt Windows wheels that run reliably across both **Intel UHD 730** and **AMD Radeon** GPUs via DX12/Vulkan. See [ADR-0002](../adr/0002-graphics-api-and-headless-rendering.md).

### 3.3 How can the engine render without a GUI?
**True offscreen GPU rendering to `GPUTexture` render targets with staging `GPUBuffer` readback.**
- `wgpu` separates GPU compute/rendering from window surfaces completely. HCE requests a `GPUAdapter` and `GPUDevice` with no window handle (`HWND`), renders each frame into offscreen color + MSAA + depth + normal/ID textures, resolves to an RGBA buffer, maps it into a NumPy array, and writes directly to PNG or pipes raw bytes to `FFmpeg` over `stdin`. See [Rendering Pipeline](rendering-pipeline.md).

### 3.4 How should 3D and 2D rendering coexist?
**A unified Layered Hybrid Composition Pipeline separating world-space 2D elements from screen-space 2D vector layers:**
1. **World-space 2D in 3D** (sprites, billboards, image planes, and Grease Pencil-inspired 3D vector strokes rendered as camera-facing triangle ribbons) render inside the 3D pass with true depth testing and occlusion against 3D meshes.
2. **Stylized Line-Art** renders via GPU inverted-hull + screen-space normal/depth edge detection so 3D geometry acquires crisp hand-inked contours.
3. **Screen-space 2D Layers & Overlays** (vector illustrations, annotations, HUD/motion graphics, frame borders, typography) render cleanly with `pycairo` and composite in explicit z-order (`background_2d` → `3d_world + line_art` → `foreground_2d`) using linear premultiplied alpha. See [ADR-0004](../adr/0004-hybrid-2d-3d-composition-strategy.md).

### 3.5 How should animation and motion mathematics be represented?
**Pure, deterministic timestamp evaluation: `evaluate(scene, t) -> EvaluatedScene`.**
- Animations are organized as `Timeline` → `Clip` → `Track` → `Keyframe` with composable **Motion Modifiers** that encode the 12 traditional animation principles mathematically (cubic-bezier easing, arc paths, anticipation counter-curves, analytic / fixed-substep spring-damper follow-through, velocity-driven volume-preserving squash & stretch, and layered secondary oscillations).
- Because evaluation depends strictly on `(scene_spec, t)` rather than wall-clock frame delta, seeking directly to any frame `f` produces bit-identical transforms on Intel and Radeon GPUs. See [Animation System](animation-system.md) and [ADR-0005](../adr/0005-deterministic-animation-and-motion-math.md).

### 3.6 How should AI Agents communicate with the engine?
**Four complementary, vendor-agnostic surfaces:**
1. **Versioned Machine-Readable Scene Spec (`schema_version: "1.0"`):** JSON or YAML validated by Pydantic with exportable JSON Schema (`hce schema export`) so any agent can validate scenes statically before rendering.
2. **High-Level CLI (`hce`):** Declarative and imperative commands (`init`, `scene`, `object`, `material`, `camera`, `animate`, `eval`, `preview`, `render`, `export`) supporting `--json` structured output (status, output paths, timings, camera-visibility diagnostics, actionable errors).
3. **Python Programmatic API (`hce.api`):** Fluent Python builder for complex procedural geometry, looping patterns, and scripted motion.
4. **Visual Feedback Loop (`hce preview --contact-sheet`):** Rapidly renders a labeled multi-keyframe grid (e.g., 2×3 keyframes across a 5-second scene in ~1–3 seconds) so multimodal AI Agents can inspect staging, framing, silhouette, and lighting before full video export. See [ADR-0003](../adr/0003-scene-specification-and-ai-interface.md).

### 3.7 What is the minimum viable architecture?
**Twelve focused, loosely coupled modules inside `src/hce/`**, built strictly across Phases 1–5 with zero speculative abstractions:

| Subsystem | Package Path | Responsibility | Introduced |
| :--- | :--- | :--- | :--- |
| Core Runtime | `hce.core` | Config, structured logging, math helpers, typed exceptions | Phase 1 |
| Scene Graph | `hce.scene` | Hierarchy, local/world transforms, versioned JSON/YAML I/O | Phase 1 |
| Geometry | `hce.geometry` | Primitives, beveled/stylized meshes, custom & procedural mesh builder | Phase 1 |
| Public API & CLI | `hce.api`, `hce.cli` | Agent-friendly Python SDK and `hce` CLI (`--json`) | Phase 1+ |
| Graphics Layer | `hce.graphics` | Thin `wgpu` DX12/Vulkan device, offscreen textures, readback | Phase 2 |
| Material System | `hce.material` | Flat, gradient, toon, transparency, outline & pluggable style registry | Phase 2 |
| Renderer & Camera | `hce.renderer` | Perspective/ortho cameras, lighting, shadows, line-art, fast preview | Phase 2 |
| Animation Runtime | `hce.animation` | Deterministic timeline, clips, keyframes, evaluator | Phase 3 |
| Motion Math | `hce.motion` | 12-principle motion modifiers, springs, arcs, easing | Phase 3 |
| Hybrid 2D System | `hce.hybrid2d` | Sprites, image planes, 3D strokes, `pycairo` overlays & compositor | Phase 4 |
| Export Pipeline | `hce.export` | PNG sequences, contact sheets, FFmpeg MP4 streaming pipe | Phase 2 / 5 |

### 3.8 What are the major technical risks and mitigations?

| Risk | Severity | Impact | Mitigation |
| :--- | :--- | :--- | :--- |
| **Cross-vendor Windows GPU quirks** (Intel UHD 730 iGPU vs AMD Radeon discrete) | High | Shader compile failures, MSAA resolve artifacts, or readback stalls | Default to `D3D12` backend on Windows with `Vulkan` override (`HCE_GPU_BACKEND`), validate WGSL strictly via `wgpu`/Naga, keep render passes lean, and run headless render smoke tests on both Intel and Radeon hardware. |
| **Python 3.14 wheel availability lag** | Medium | Missing binary wheels for `pycairo` or native deps on Python 3.14 | Standardize development virtualenv on **Python 3.13** (already installed locally as `3.13.15`) while keeping syntax/typing `>=3.13` compatible. |
| **Non-deterministic physics/spring state** | High | Different render output when seeking frame-by-frame vs sequential export | Ban mutable wall-clock simulation state; use analytic closed-form springs or deterministic fixed-dt integration (`dt = 1/240s`) evaluated purely from clip start `t0`. |
| **2D/3D color space & alpha fringing** | Medium | Dark halos around transparent sprites, line-art, or 2D overlays | Enforce explicit premultiplied alpha blending and clear sRGB-to-linear conversion boundaries between `wgpu` (`rgba8unorm_srgb` / `rgba16float`) and `pycairo` surfaces. |
| **Scope creep into Blender/PBR clone** | High | Stalled MVP delivery | Enforce strict Phase 1–5 acceptance gates, keep photorealistic PBR out of MVP while preserving pluggable shader/material hooks for future styles. |
| **Readback bottleneck on integrated GPU** | Medium | Slow frame exports exceeding the 5-second-under-5-minute target | Reuse persistent staging buffers, align row pitch to 256 bytes, pipe raw RGB/RGBA directly to FFmpeg stdin without intermediate disk I/O unless PNG sequence is explicitly requested. |

---

## 4. Architectural Invariants

All implementation phases must preserve these invariants:
1. **Renderer Independence:** `hce.scene`, `hce.geometry`, `hce.animation`, and `hce.motion` must never import `wgpu`, `pycairo`, or `cli` modules.
2. **Deterministic Evaluation:** `evaluate(scene, t)` is a pure function with zero hidden global state.
3. **Headless by Design:** Zero GUI toolkit dependencies (`tkinter`, `PyQt`, `glfw`, `pygame`, `pyglet`) anywhere in the core runtime.
4. **Schema-First AI Ergonomics:** Every scene mutation and render configuration is representable as versioned JSON/YAML and verifiable before GPU execution.
5. **Cross-Vendor Portability:** Zero NVIDIA-only APIs (CUDA/OptiX) and zero platform-locked hacks that break between Intel UHD and AMD Radeon Windows GPUs.
