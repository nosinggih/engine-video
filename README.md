# Hybrid Cinematic Engine (HCE)

An independent, AI-first, headless 3D and hybrid 2D/3D animation engine designed for programmatic cinematic production on Windows without relying on Blender, Unreal Engine, Godot, or Three.js.

## Project Status

**Current Phase:** **Phases 0–7 Complete & Verified (MVP + V2 Stage A Asset Pipeline + Stage B Atmosphere & Material Depth)**  
- 55/55 tests passing (`pytest`), `mypy --strict` 0 errors, `ruff` 0 errors.
- Benchmarks on Intel UHD Graphics 730 (D3D12): 5s `1920×1080 @ 30fps` Hybrid 2D/3D MP4 in **116.58s**; 5s `1280×720 @ 30fps` Hybrid AI-backdrop + 3D tricycle MP4 in **41.90s**; Phase 7 atmospheric fog + normal/roughness maps + spotlight diorama (`1280×720`) in **1.51s**.
- Next milestone: **Phase 8 (Stage C) — Scene Intelligence, Visual Validation & Regression** ([ADR-0008](docs/adr/0008-scene-intelligence-and-visual-validation.md)).

## Core Capabilities

- **Headless & CLI-First:** True offscreen GPU rendering (DirectX 12 / Vulkan via `wgpu`) with zero GUI dependencies.
- **Stylized Cinematic Visuals:** Low/mid-poly, flat/gradient shading, toon shading, stylized shadows, and Grease Pencil-inspired line art, built on a modular render-style architecture (with distance fog, normal/roughness variation, and spot lights planned in Phase 7).
- **Hybrid 2D/3D Composition:** Native coexistence of 3D geometry, 3D-space sprites/image planes/strokes, AI-painted backdrops/cutouts, and crisp 2D vector overlays (`pycairo`).
- **Physics-Informed Animation:** Deterministic timestamp-based timeline with reusable motion modifiers implementing the 12 principles of traditional animation (squash & stretch, anticipation, follow-through, spring-damper, arcs, secondary motion).
- **AI-Agent Native Interface:** Versioned JSON/YAML scene specification, high-level CLI with structured JSON output, Python programmatic API, and fast preview / contact-sheet rendering for visual feedback loops (expanding with `hce.assets` in Phase 6 and `hce.intelligence` visual validation in Phase 8).
- **Cross-Vendor Windows GPU Support:** Targets Intel and AMD Radeon GPUs (DX12 / Vulkan) with a local performance target of rendering a 5-second scene in under 5 minutes (audio explicitly out of scope).

## Repository Layout

```text
e:\APLIKASI\engine\
├── PROJECT_SPEC.md              # Master harmonized specification (v2.0) & engineering rules
├── README.md                    # Project overview
├── pyproject.toml               # Python project configuration & tooling metadata
├── .gitignore
├── docs/
│   ├── roadmap.md               # Unified phased roadmap (Phases 0–5 DONE, Phases 6–8 V2)
│   ├── ai-agent-quickstart.md   # Practical guide for AI agents driving HCE
│   ├── specs/                   # Canonical V2 companion specifications
│   │   ├── ASSET_PIPELINE.md
│   │   ├── VISUAL_DIRECTION.md
│   │   ├── ANIMATION_SYSTEM.md
│   │   └── SCENE_INTELLIGENCE.md
│   ├── architecture/
│   │   ├── overview.md          # System architecture & Phase 0 proposal
│   │   ├── technology-decisions.md # Environment audit, stack evaluation & trade-offs
│   │   ├── rendering-pipeline.md   # Headless GPU stylized & hybrid 2D/3D pipeline
│   │   ├── animation-system.md     # Deterministic timeline & 12-principles motion math
│   │   ├── asset-pipeline.md       # V2 hce.assets & procedural modeling design (Phase 6)
│   │   └── scene-intelligence.md   # V2 ScenePlan, validation & regression design (Phase 8)
│   ├── api/                     # Phase-by-phase API & CLI reference docs
│   ├── adr/                     # Architecture Decision Records (ADR-0001 to ADR-0008)
│   └── revisi/                  # Original external audit archive (merged into canonical docs)
├── src/
│   └── hce/                     # Engine package (MVP Phases 1–5 implemented; V2 Phases 6–8 next)
├── tests/                       # Automated unit, integration & render verification tests
└── examples/                    # Sample scene specifications, procedural scripts & hybrid demos
```

## Documentation Index

- [Project Specification (v2.0)](PROJECT_SPEC.md)
- [AI Agent Quickstart Guide](docs/ai-agent-quickstart.md)
- [Development Roadmap & Audit Traceability](docs/roadmap.md)
- Companion Specifications: [Asset Pipeline](docs/specs/ASSET_PIPELINE.md) · [Visual Direction](docs/specs/VISUAL_DIRECTION.md) · [Animation System](docs/specs/ANIMATION_SYSTEM.md) · [Scene Intelligence](docs/specs/SCENE_INTELLIGENCE.md)
- Architecture Docs: [Overview](docs/architecture/overview.md) · [Technology Decisions](docs/architecture/technology-decisions.md) · [Rendering Pipeline](docs/architecture/rendering-pipeline.md) · [Animation System](docs/architecture/animation-system.md) · [Asset Pipeline (V2)](docs/architecture/asset-pipeline.md) · [Scene Intelligence (V2)](docs/architecture/scene-intelligence.md)
- [Architecture Decision Records (ADRs)](docs/adr/README.md)
- Phase API & CLI Guides: [Phase 1](docs/api/phase1-core-runtime.md) · [Phase 2](docs/api/phase2-rendering.md) · [Phase 3](docs/api/phase3-animation.md) · [Phase 4](docs/api/phase4-hybrid2d.md) · [Phase 5](docs/api/phase5-cinematic-export.md) · [Phase 6](docs/api/phase6-asset-pipeline.md) · [Phase 7](docs/api/phase7-atmosphere-and-materials.md)
