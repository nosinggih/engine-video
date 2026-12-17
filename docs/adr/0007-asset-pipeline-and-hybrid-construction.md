# ADR-0007: Asset Pipeline, Procedural Modeling, and Hybrid Construction Strategy

- **Status:** Accepted
- **Date:** 2026-12-17
- **Decision Makers:** Lead Architect & Project Owner

## Context

HCE's Phases 0–5 MVP demonstrated fast headless stylized 3D and hybrid 2D/3D rendering on local Windows hardware (Intel UHD Graphics 730, DX12/Vulkan), including a validated hybrid morning-meadow showcase (`41.90s` for 5s 720p @ 30fps) combining a rigged procedural 3D tricycle with an AI-painted backdrop, ground texture, and 32 alpha-cutout painted foliage billboards.

An external project audit (`docs/revisi/`) and our own empirical showcase revealed two clear limitations in the MVP geometry workflow:
1. Relying exclusively on primitive assembly (cubes, spheres, cylinders) hits a visual ceiling for organic shapes, vehicles, props, and rich environments.
2. Assets—whether imported 3D meshes (`.glb`/`.gltf`/`.obj`), procedural parts, or AI-generated backdrops/textures/cutout sprites—currently lack a standardized metadata registry, deterministic normalization/validation pipeline, and reusable engine-level cutout/defringe utilities (e.g., `examples/prepare_hybrid_assets.py` is currently an ad-hoc script).

## Decision

Adopt a **Hybrid Construction Strategy** backed by two new first-class engine subsystems (targeted for Phase 6 / Stage A):

1. **Asset Pipeline (`hce.assets`):**
   - Standardize a local version-controllable folder taxonomy: `assets/library/` (curated production assets), `assets/generated/` (staging area for AI-assisted or procedural outputs), `assets/benchmarks/` (visual style reference packs), and `assets/manifests/catalog.json` (regeneratable index).
   - Require a versioned `asset.json` Pydantic metadata file per asset (`id`, `kind`, `category`, `style`, `source`, `pivot`, `units`, `dimensions`, `tags`, `alpha_mode`, optional `prompt_provenance`).
   - Support deterministic `.glb`/`.gltf`/`.obj` import with automatic right-handed Y-up enforcement, triangulation, normal/UV verification, real-world meter scaling, and `bottom_center` pivot normalization directly into `hce.geometry.MeshData`.
   - Promote sprite alpha-cutout processing (border flood-fill background masking, soft feathering, RGB color defringing to eliminate white halo bleed, and transparent padding paired with `clamp-to-edge` GPU sampling) into `hce.assets.cutout` and `hce asset cutout`.
   - Enforce automated `validate_asset` checks before assets are promoted into `assets/library/` or consumed by scenes.

2. **Procedural Modeling Operators (`hce.geometry.modeling`):**
   - Extend geometry generation beyond raw primitives with pure deterministic operators: `extrude_polygon`, `bevel_box`, `lathe_profile`, and `loft_profiles`, outputting standard validated `MeshData`.
   - Preserve primitives strictly for Pass-1 blocking/prototyping, simple motion graphics, and structural scaffolding rather than as the sole final visual building block.

3. **Approved Hybrid AI Workflow:**
   - Validate composition, blocking, and animation motion in HCE first (fast deterministic previews); once motion is approved, combine with curated `.glb`/`.obj` assets or AI-generated painted backdrops, textures, and alpha-cutout sprites registered through `hce.assets`.

## Alternatives Considered

1. **Primitive-Only Pure Procedural Engine:**
   - *Pros:* Zero external asset management or mesh importer dependencies.
   - *Cons:* Severe visual quality ceiling for organic subjects and environments; forces AI agents to write brittle hundreds-of-primitives code for simple props.
2. **External 3D Authoring App Integration (Blender/Maya/Unreal Bridge):**
   - *Pros:* Rich ecosystem of ready-made modeling tools.
   - *Cons:* Directly violates HCE's core mandate of being a standalone, headless, zero-GUI engine with no external 3D app dependencies.
3. **Heavy Binary Asset Database (SQLite/LFS Server):**
   - *Pros:* Scales to tens of thousands of studio assets.
   - *Cons:* Over-engineered for local AI-agent workflows; plain JSON manifests + directory layout are Git-friendly, human-inspectable, and trivially parseable by AI agents.

## Consequences

- **Positive:** Dramatically raises visual ceiling while preserving deterministic local rendering and `< 5 min` performance; eliminates ad-hoc sprite cleanup scripts and white-edge UV wrap bugs; enables AI agents to search and reuse verified assets (`hce asset search`) before generating new ones.
- **Negative:** Introduces one lightweight glTF/GLB parsing dependency (pure-Python wheel compatible with Python 3.13, no C++ compiler required) and adds `schema_version: "1.1"` fields to `GeometrySpec` (backward-compatible with `"1.0"`).
- **Mitigation:** Keep OBJ parsing dependency-free in NumPy, vet the glTF loader for zero native build requirements on Windows, and keep all `"1.0"` scene specs 100% loadable without modification.
