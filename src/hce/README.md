# Planned HCE Subsystems (Implemented Incrementally in Phases 1–5)

This directory will house the modular engine subsystems:

- `core/` — Runtime context, structured logging, deterministic math utilities, error types (Phase 1)
- `scene/` — Scene graph, transforms, versioned JSON/YAML serialization (Phase 1)
- `geometry/` — Primitives, beveled/stylized meshes, procedural generators (Phase 1)
- `material/` — Stylized materials (flat, gradient, toon, outline, modular style registry) (Phase 2)
- `graphics/` — Thin `wgpu` Graphics Abstraction Layer (DX12/Vulkan offscreen buffers & pipelines) (Phase 2)
- `renderer/` — Multi-pass stylized renderer, shadows, line-art pass, camera, preview/contact-sheet (Phase 2)
- `animation/` — Deterministic timeline, tracks, clips, keyframes, evaluator (Phase 3)
- `motion/` — Motion mathematics & 12 animation principle modifiers (Phase 3)
- `hybrid2d/` — 2D vector layers (`pycairo`), sprites, image planes, 2D/3D compositor (Phase 4)
- `export/` — PNG sequence writer & FFmpeg MP4 streaming exporter (Phase 2 / Phase 5)
- `api/` — High-level Python scripting SDK (Phase 1+)
- `cli/` — Agent-friendly CLI with structured JSON output (Phase 1+)
