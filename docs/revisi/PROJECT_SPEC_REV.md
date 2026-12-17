# Hybrid Cinematic Engine (HCE)
## Project Specification

**Project:** Hybrid Cinematic Engine  
**Abbreviation:** HCE  
**Project Type:** Independent 3D Animation Engine  
**Primary Interface:** CLI and Programmatic API  
**Execution:** Headless  
**Primary User:** AI Agents  
**Platform Target:** Windows  
**Initial Project Directory:** `D:\Projects\hybrid-cinematic-engine`  
**Status:** Specification / Pre-Development

---

# 1. Vision

Hybrid Cinematic Engine (HCE) is an independent, AI-native cinematic animation engine designed to create, construct, animate, render, and export stylized 3D animation.

HCE is designed specifically for AI Agent workflows.

Unlike traditional 3D applications, HCE does not require a graphical user interface. All operations are performed through code, CLI commands, structured scene specifications, and programmatic APIs.

HCE must own its scene management, runtime, animation architecture, rendering pipeline, asset management, and production workflow.

External libraries and low-level graphics technologies are permitted when they support the project's objectives.

HCE must not depend on an external 3D application to execute its production pipeline.

# 2. Core Principles

1. AI-first architecture.
2. Headless execution.
3. CLI and API as primary interfaces.
4. Independent rendering and animation runtime.
5. Hybrid 2D and 3D composition.
6. Stylized cinematic visual production.
7. Asset-based and procedural construction.
8. Physics-informed animation.
9. Deterministic scene and animation evaluation.
10. Modular and extensible architecture.
11. Agent-agnostic integration.
12. Visual quality must be validated against references.

# 3. Product Definition

HCE consists of several integrated systems.

## 3.1 Engine Core

Responsible for:
- Runtime initialization.
- Scene lifecycle.
- Object management.
- Transform hierarchy.
- Geometry management.
- Resource management.
- Serialization.

## 3.2 Rendering Engine

Responsible for:
- Real-time rendering.
- Headless rendering.
- Camera management.
- Lighting.
- Materials.
- Shadows.
- Stylized rendering.
- 2D/3D composition.
- Render output.

## 3.3 Scene Intelligence System

Responsible for:
- Visual reference analysis.
- Scene decomposition.
- Object identification.
- Spatial planning.
- Scene construction planning.
- Asset selection.
- Procedural modeling instructions.
- Visual validation.
- Scene refinement.

Scene Intelligence may use external AI models and computer vision capabilities. It must not be tightly coupled to a particular AI provider.

## 3.4 Asset Pipeline

Responsible for:
- Asset discovery.
- Asset metadata.
- Asset validation.
- Asset import.
- Asset conversion.
- Asset organization.
- Procedural asset generation.
- Asset version compatibility.

## 3.5 Animation System

Responsible for:
- Timeline.
- Keyframes.
- Interpolation.
- Motion mathematics.
- Animation principles.
- Procedural motion.
- Animation sequencing.
- Deterministic evaluation.

## 3.6 Production Interface

Responsible for:
- CLI.
- Programmatic API.
- Structured scene specification.
- Project configuration.
- Rendering commands.
- Export commands.
- Machine-readable execution results.

# 4. Visual Direction

HCE targets stylized cinematic animation rather than photorealistic production.

Supported visual approaches must include:

- Stylized 3D.
- Low-poly and mid-poly geometry.
- Hybrid 2D and 3D composition.
- 3D objects with 2D line art.
- Toon shading.
- Hand-painted textures.
- Graphic and illustrative visual treatments.
- Grease Pencil-inspired aesthetics.
- Custom material and rendering styles.

Visual quality must be determined by the supplied visual references and approved benchmarks, not by polygon count or rendering complexity alone.

See `VISUAL_DIRECTION.md`.

# 5. Scene Construction Strategy

HCE must support hybrid construction.

Three construction approaches are required:

### A. Asset-Based Construction

Reuse existing assets when they satisfy the visual and functional requirements.

### B. Procedural Modeling

Generate new geometry through programmatic modeling techniques.

### C. AI-Assisted Asset Creation

Allow AI-assisted creation of new assets when neither the existing library nor procedural techniques can adequately satisfy the requirements.

The system must select the most appropriate construction strategy for each object.

Primitive geometry is allowed for blocking, prototypes, and genuinely simple objects.

Primitive-only construction must not be treated as an acceptable default for production-quality objects.

See `ASSET_PIPELINE.md`.

# 6. Scene Intelligence

Scene Intelligence must transform visual references and production instructions into structured scene plans.

The system must identify:

- Objects.
- Environment elements.
- Visual hierarchy.
- Relative scale.
- Spatial relationships.
- Materials.
- Colors.
- Lighting characteristics.
- Camera composition.
- Important visual details.

It must generate an actionable construction plan.

The plan must specify which objects should use existing assets, procedural geometry, or new asset creation.

See `SCENE_INTELLIGENCE.md`.

# 7. Animation Requirements

The engine must implement the foundational principles of animation.

Important capabilities include:

- Anticipation.
- Follow Through.
- Overlapping Action.
- Slow In and Slow Out.
- Timing.
- Spacing.
- Arcs.
- Secondary Action.
- Squash and Stretch.
- Staging.
- Pose-to-Pose Animation.
- Exaggeration.

Motion generation must support mathematical and physics-informed approaches.

See `ANIMATION_SYSTEM.md`.

# 8. MVP Functional Scope

The initial engine must support:

1. Project creation.
2. Scene creation.
3. Scene serialization.
4. Object hierarchy.
5. Primitive geometry.
6. Custom mesh creation.
7. Asset loading.
8. Procedural geometry.
9. Transform management.
10. Basic materials and textures.
11. Camera management.
12. Lighting.
13. Real-time rendering.
14. Headless rendering.
15. Keyframe animation.
16. Interpolation and easing.
17. Basic motion utilities.
18. Basic 2D composition.
19. Visual reference-based scene construction.
20. PNG image sequence export.
21. MP4 video export.

The MVP should prioritize reliable scene construction and visual quality over the number of available features.

# 9. Rendering Requirements

The rendering system must:

- Support real-time rendering.
- Support headless execution.
- Support configurable resolution.
- Support configurable frame rate.
- Support perspective and orthographic cameras.
- Support basic lighting and shadows.
- Support textures and materials.
- Support stylized rendering.
- Support 2D/3D composition.
- Support frame-by-frame rendering.
- Support deterministic rendering configuration.

Rendering technology must be selected during Phase 0 research.

Do not automatically select Three.js or another framework without comparative evaluation.

# 10. AI Agent Integration

HCE must be independent of AI Agent vendors.

Potential users include:

- Codex.
- Claude Code.
- Antigravity.
- Custom AI Agents.
- Other compatible orchestration systems.

The engine must expose structured interfaces that agents can discover and use.

CLI output must support machine-readable formats such as JSON.

Errors must be explicit and actionable.

The engine must not require agents to understand internal renderer implementation.

# 11. Technical Independence

HCE may use:

- GPU APIs.
- Rendering libraries.
- Mathematics libraries.
- Geometry libraries.
- Image processing libraries.
- Physics libraries.
- Video encoding tools.
- Asset format parsers.

However, HCE must own the orchestration, scene representation, animation runtime, rendering architecture, and production interfaces.

The engine must not use Blender, Unreal Engine, Godot, or Three.js as its primary runtime or rendering dependency.

# 12. Non-Goals

The initial development does not target:

- Full Blender replacement.
- Full Unreal Engine replacement.
- Game engine capabilities.
- Photorealistic rendering.
- GUI-based modeling.
- Advanced character rigging.
- Facial animation.
- Lip synchronization.
- Fluid simulation.
- Full video editing.
- AI model training.

These may be considered in future versions.

# 13. Quality Requirements

Every production capability must be evaluated through actual rendered output.

Code implementation alone does not constitute feature completion.

The project must maintain:

- Automated tests.
- Visual regression tests.
- Reference scene examples.
- Deterministic evaluation tests.
- Performance benchmarks.
- Documentation.
- Architecture Decision Records.

# 14. Development Rules

1. Research before major architectural decisions.
2. Document architectural decisions.
3. Avoid unnecessary dependencies.
4. Prefer modular implementations.
5. Do not prematurely optimize.
6. Do not introduce a GUI.
7. Do not rely on external 3D applications.
8. Do not silently replace the visual direction.
9. Do not mark features complete without acceptance tests.
10. Maintain backward compatibility for versioned scene specifications.

# 15. Initial Assignment

The first assignment is Phase 0: Technical Research and Architecture.

The AI Agent must:

1. Inspect the local Windows environment.
2. Inspect GPU and graphics capabilities.
3. Research rendering technologies.
4. Compare architecture alternatives.
5. Research headless rendering.
6. Research scene graph design.
7. Research hybrid 2D/3D rendering.
8. Research procedural modeling approaches.
9. Research animation mathematics.
10. Research asset pipeline architectures.
11. Define AI Agent interfaces.
12. Propose a minimum viable architecture.
13. Document technical risks.
14. Create initial ADRs.

Do not begin full engine implementation before the architecture proposal is documented and major technology decisions are justified.

# 16. Definition of Success

HCE is successful when an AI Agent can:

1. Receive a visual reference and production brief.
2. Decompose the reference into scene elements.
3. Plan the scene composition.
4. Select existing assets or create new geometry.
5. Construct a visually coherent 3D scene.
6. Apply materials, textures, and lighting.
7. Animate scene objects using believable motion.
8. Combine 2D and 3D elements.
9. Render the scene without an external 3D application.
10. Export a complete animation video.

The final objective is an independent AI-native cinematic production engine.