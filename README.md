# Hybrid Cinematic Engine (HCE)

An independent, AI-first, headless 3D and hybrid 2D/3D animation engine designed for programmatic cinematic production on Windows without relying on Blender, Unreal Engine, Godot, or Three.js.

## Project Status

**Current Phase:** **MVP Complete (Phases 0–5 All Verified)** — 42/42 tests passing, `mypy --strict` 0 errors, `ruff` 0 errors, 5s 1080p @ 30fps Hybrid 2D/3D MP4 benchmarked at **116.58s** on Intel UHD Graphics 730 (D3D12)

## Core Capabilities (Planned MVP)

- **Headless & CLI-First:** True offscreen GPU rendering (DirectX 12 / Vulkan via `wgpu`) with zero GUI dependencies.
- **Stylized Cinematic Visuals:** Low-poly, flat/gradient shading, toon shading, stylized shadows, and Grease Pencil-inspired line art, built on a modular render-style architecture.
- **Hybrid 2D/3D Composition:** Native coexistence of 3D geometry, 3D-space sprites/image planes/strokes, and crisp 2D vector overlays (`pycairo`).
- **Physics-Informed Animation:** Deterministic timestamp-based timeline with reusable motion modifiers implementing the 12 principles of traditional animation (squash & stretch, anticipation, follow-through, spring-damper, arcs, secondary motion).
- **AI-Agent Native Interface:** Versioned JSON/YAML scene specification, high-level CLI with structured JSON output, Python programmatic API, and fast preview / contact-sheet rendering for visual feedback loops.
- **Cross-Vendor Windows GPU Support:** Targets Intel and AMD Radeon GPUs (DX12 / Vulkan) with a local performance target of rendering a 5-second scene in under 5 minutes.

## Repository Layout

```text
e:\APLIKASI\engine\
├── PROJECT_SPEC.md              # Master specification & engineering rules
├── README.md                    # Project overview
├── pyproject.toml               # Python project configuration & tooling metadata
├── .gitignore
├── docs/
│   ├── roadmap.md               # Phased delivery roadmap & acceptance criteria
│   ├── architecture/
│   │   ├── overview.md          # System architecture & Phase 0 proposal
│   │   ├── technology-decisions.md # Environment audit, stack evaluation & trade-offs
│   │   ├── rendering-pipeline.md   # Headless GPU PBR/stylized & hybrid 2D/3D pipeline
│   │   └── animation-system.md     # Deterministic timeline & 12-principles motion math
│   └── adr/                     # Architecture Decision Records (ADRs)
├── src/
│   └── hce/                     # Engine package (implemented incrementally in Phases 1–5)
├── tests/                       # Automated unit, integration & render verification tests
└── examples/                    # Sample scene specifications & procedural scripts
```

## Documentation Index

- [Project Specification](PROJECT_SPEC.md)
- [AI Agent Quickstart Guide](docs/ai-agent-quickstart.md)
- [Architecture Overview](docs/architecture/overview.md)
- [Technology Decisions & Alternatives](docs/architecture/technology-decisions.md)
- [Rendering & Hybrid 2D/3D Pipeline](docs/architecture/rendering-pipeline.md)
- [Animation & Motion Mathematics](docs/architecture/animation-system.md)
- [Development Roadmap](docs/roadmap.md)
- [Architecture Decision Records (ADRs)](docs/adr/README.md)
- Phase API & CLI Guides: [Phase 1](docs/api/phase1-core-runtime.md) · [Phase 2](docs/api/phase2-rendering.md) · [Phase 3](docs/api/phase3-animation.md) · [Phase 4](docs/api/phase4-hybrid2d.md) · [Phase 5](docs/api/phase5-cinematic-export.md)
