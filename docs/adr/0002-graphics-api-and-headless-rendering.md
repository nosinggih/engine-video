# ADR-0002: Graphics Abstraction Layer (`wgpu`) and Headless Offscreen Rendering

- **Status:** Proposed
- **Date:** 2026-12-17
- **Decision Makers:** Lead Architect & Project Owner

## Context

HCE must render real-time stylized 3D scenes and hybrid 2D/3D compositions headlessly on Windows without relying on Blender, Unreal Engine, Godot, or Three.js. It must run reliably on both **Intel UHD Graphics 730** (verified locally with Vulkan `1.3.286` and DX12 `d3d12.dll`) and **AMD Radeon** Windows GPUs without NVIDIA-only dependencies.

## Decision

Build HCE's thin Graphics Abstraction Layer (`hce.graphics`) on top of **`wgpu-py`** (wrapping precompiled `wgpu-native`), defaulting to the **DirectX 12 (`D3D12`)** backend on Windows with a configurable **`Vulkan`** override (`HCE_GPU_BACKEND=vulkan|d3d12`), using **WGSL** shaders and pure offscreen `GPUTexture` render targets with 256-byte-aligned staging `GPUBuffer` readback.

## Alternatives Considered

1. **`ModernGL` (OpenGL 3.3+/4.3 + GLSL):**
   - *Pros:* Minimal boilerplate, simple `standalone=True` headless context.
   - *Cons:* Relies on Windows OpenGL ICD drivers—Intel integrated GPU Windows OpenGL drivers are historically prone to core-profile and compute-shader quirks; poor multi-GPU adapter selection; OpenGL is a legacy frozen API.
2. **Google Filament / `bgfx` (C++):**
   - *Pros:* High rendering performance; Filament includes rich built-in PBR.
   - *Cons:* Heavy C++ build dependencies; Filament is tuned for photorealistic PBR with external `matc` compilation rather than custom stylized toon/line-art + 2D hybrid passes.
3. **High-Level Python Scene Frameworks (`pygfx`, Panda3D, Open3D):**
   - *Pros:* Built-in scene graphs and cameras.
   - *Cons:* Impose external scene/material/animation semantics, conflicting with `PROJECT_SPEC.md`'s mandate that HCE own its architecture and runtime independently.

## Consequences

- **Positive:** True zero-window headless execution; first-class DX12 & Vulkan support across both Intel UHD 730 and AMD Radeon; strict WGSL validation via Naga; MRT and compute shaders available out-of-the-box for stylized line-art and future render styles.
- **Negative:** Slightly more explicit pipeline/bind-group setup code than OpenGL/ModernGL.
- **Mitigation:** Encapsulate all `wgpu` resource creation, buffer alignment, and readback mechanics strictly inside `hce.graphics`, exposing a clean internal API to `hce.renderer`.
