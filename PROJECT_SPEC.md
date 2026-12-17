# Hybrid Cinematic Engine (HCE)
## Project Specification & AI Agent Implementation Instructions

**Project type:** Standalone Software Project  
**Working name:** Hybrid Cinematic Engine (HCE)  
**Project directory:** `e:\APLIKASI\engine`  
**Environment:** Windows  
**Execution model:** Headless / CLI-first  
**Primary user:** AI Agents  
**Project status:** Initial specification

---

# 1. Project Vision

Build an independent, code-first 3D animation engine designed specifically for AI-driven cinematic production.

The engine must allow AI Agents to create, manipulate, animate, render, and export 3D scenes without relying on traditional 3D applications such as Blender, Unreal Engine, or Godot.

The engine must have its own architecture, runtime, scene management, animation system, and rendering pipeline.

External libraries and low-level graphics technologies are allowed when they serve the engine's objectives.

The goal is not to recreate Blender or Unreal Engine. The goal is to build a focused animation engine optimized for programmatic control.

## Core Philosophy

- AI-first, not GUI-first.
- Headless execution.
- CLI and API as primary interfaces.
- Hybrid 3D and 2D rendering capabilities.
- Real-time rendering.
- Stylized cinematic visuals.
- Physics-informed animation.
- Modular architecture.
- Agent-agnostic integration.
- Reproducible scene and animation generation.

# 2. Visual Direction

The engine primarily targets stylized 3D animation.

Photorealistic rendering is not a requirement.

Supported visual directions should include:

- Low-poly environments and objects.
- Stylized cartoon aesthetics.
- Flat and gradient color materials.
- Hand-painted textures.
- Toon shading.
- 3D geometry with 2D line art.
- Grease Pencil-inspired visual styles.
- Hybrid 2D and 3D compositions.

The engine should eventually support multiple rendering styles through configurable rendering and material systems.

# 3. Animation Philosophy

The engine must prioritize believable movement rather than mechanically smooth movement.

Animation should incorporate the fundamental principles of traditional animation.

Important principles include:

1. Squash and Stretch.
2. Anticipation.
3. Staging.
4. Straight Ahead Action and Pose to Pose.
5. Follow Through and Overlapping Action.
6. Slow In and Slow Out.
7. Arcs.
8. Secondary Action.
9. Timing.
10. Exaggeration.
11. Solid Drawing.
12. Appeal.

These principles should be implemented as capabilities within the animation system where applicable.

## Motion Mathematics

Use mathematical and physical models to generate convincing movement.

Potential techniques:

- Position, velocity, and acceleration.
- Kinematics and dynamics.
- Mass and momentum.
- Force-based movement.
- Interpolation and easing curves.
- Spring-damper systems.
- Procedural animation.
- Secondary motion.
- Motion blending.

Do not require every animation to be physically simulated.

The engine must allow artistic control over physically informed motion.

# 4. Initial Functional Scope (MVP)

The first version must focus on creating and animating 3D objects.

Character rigging and advanced character animation are not MVP requirements.

## 4.1 Scene System

Must support:

- Scene creation.
- Scene loading and saving.
- Object hierarchy.
- Object creation and deletion.
- Object transformations.
- Scene serialization.
- Deterministic scene evaluation.

## 4.2 Geometry System

Initial geometry support:

- Cube.
- Sphere.
- Plane.
- Cylinder.
- Cone.
- Custom mesh.
- Procedural geometry.

Support basic mesh operations where practical.

## 4.3 Transform System

Every scene object should support:

- Position.
- Rotation.
- Scale.
- Parent-child relationships.
- Local and world transformations.

## 4.4 Material System

Initial material capabilities:

- Base color.
- Texture mapping.
- Basic lighting response.
- Flat shading.
- Toon shading.
- Transparency.
- Material assignment.

## 4.5 Rendering System

Requirements:

- Real-time rendering.
- Headless rendering.
- Camera management.
- Perspective camera.
- Orthographic camera.
- Basic lighting.
- Shadow support.
- Configurable resolution.
- Configurable frame rate.
- Frame-by-frame rendering.
- Image sequence output.
- Fast preview rendering (single frame and multi-keyframe contact sheet) for AI Agent visual feedback loops.
- Cross-vendor GPU compatibility on Windows (must run reliably on Intel and AMD Radeon GPUs; no NVIDIA/CUDA-only dependencies).
- Local render performance target: a 5-second scene should render in under 5 minutes.

The rendering architecture must be independent from the CLI and scene authoring interfaces.

## 4.6 Animation System

Support:

- Timeline.
- Keyframes.
- Position animation.
- Rotation animation.
- Scale animation.
- Interpolation.
- Easing.
- Animation clips.
- Animation sequencing.
- Animation evaluation at arbitrary timestamps.

The animation system must support deterministic evaluation.

Given the same scene, animation parameters, and timestamp, the engine should produce the same evaluated state.

## 4.7 Motion System

Implement reusable motion utilities.

Initial targets:

- Ease In / Ease Out.
- Acceleration and deceleration.
- Anticipation.
- Follow-through.
- Overlapping motion.
- Spring motion.
- Procedural oscillation.
- Arc-based movement.

These should be reusable through code and scene specifications.

## 4.8 Hybrid 2D System

The architecture must allow 2D elements to coexist with 3D scenes.

Initial targets:

- 2D sprites.
- Image planes.
- 2D overlays.
- Basic line-art rendering.
- 2D composition layers.

Do not implement a complete 2D drawing application in the MVP.

## 4.9 Camera System

Support:

- Perspective camera.
- Orthographic camera.
- Camera animation.
- Camera positioning.
- Camera rotation.
- Field of view.
- Depth and framing controls.

Prepare the architecture for cinematic camera movements.

## 4.10 Export System

Initial output:

- PNG image sequences.
- Configurable render resolution.
- Configurable frame rate.
- MP4 video export.
- Configurable output directory.

Use an appropriate external video encoder when needed. Video encoding does not need to be implemented from scratch.

# 5. AI Agent Interface

The engine must be designed for AI Agent consumption.

Primary interfaces:

1. CLI.
2. Programmatic API.
3. Machine-readable scene specification.
4. Structured execution results.
5. Documentation and examples.

The CLI must support operations such as:

- Create project.
- Create scene.
- Add objects.
- Modify object properties.
- Create materials.
- Create cameras.
- Create animations.
- Evaluate animations.
- Render fast previews / contact sheets.
- Render frames.
- Export video.

Exact command syntax must be determined during architecture design.

## Agent Compatibility

The engine must not depend on a specific AI Agent or vendor.

It should be usable by:

- Codex.
- Claude Code.
- Antigravity.
- Other coding agents.
- Custom AI orchestration systems.

The agent should not need to understand low-level rendering implementation.

Provide high-level commands and machine-readable specifications.

# 6. Technical Architecture Requirements

The following are architectural responsibilities, not mandatory implementation choices.

The agent must research and propose suitable technologies for each subsystem.

Potential subsystems:

1. Core Runtime.
2. Graphics Abstraction Layer.
3. Rendering Engine.
4. Scene Graph.
5. Geometry Processing.
6. Material System.
7. Animation Runtime.
8. Motion Mathematics.
9. Camera System.
10. Lighting System.
11. 2D Composition.
12. Asset Management.
13. CLI.
14. API.
15. Video Export Pipeline.

## Technology Selection Rules

Do not automatically choose Three.js as the core rendering solution.

Investigate appropriate alternatives, including lower-level GPU technologies and native rendering frameworks.

Evaluate candidates based on:

- Rendering capability.
- Windows compatibility.
- Headless execution.
- GPU support (cross-vendor Windows support for Intel and AMD Radeon; avoid NVIDIA-only lock-in).
- Performance (target: < 5 minutes to render a 5-second scene locally).
- Development complexity.
- Ecosystem maturity.
- Long-term maintainability.
- Integration with AI Agent workflows.

Do not select a technology simply because it is popular.

Do not implement every subsystem from scratch when mature libraries can solve the problem without compromising engine independence.

The engine must own its architecture and runtime responsibilities.

# 7. Non-Goals

The following are explicitly outside the initial scope:

- Full Blender replacement.
- Full Unreal Engine replacement.
- Photorealistic rendering.
- Game development.
- Real-time multiplayer.
- Full video editing application.
- GUI-based scene editor.
- Advanced character rigging.
- Advanced facial animation.
- Fluid simulation.
- Full physics simulation.
- AI model training.

These may be considered in future versions.

# 8. Development Roadmap

Implement the project incrementally.

## Phase 0 — Technical Research and Architecture

Before implementing the engine:

1. Research rendering technologies.
2. Compare graphics APIs and rendering frameworks.
3. Evaluate headless rendering options.
4. Evaluate scene graph architectures.
5. Evaluate animation and interpolation approaches.
6. Evaluate physics and mathematical libraries.
7. Evaluate 2D/3D composition strategies.
8. Design the engine architecture.
9. Document technology decisions.
10. Define MVP milestones.

Deliverables:

- `docs/architecture/overview.md`
- `docs/architecture/technology-decisions.md`
- `docs/architecture/rendering-pipeline.md`
- `docs/architecture/animation-system.md`
- `docs/roadmap.md`
- ADR documents for important architectural decisions.

Do not begin large-scale implementation before architecture decisions are documented.

## Phase 1 — Core Runtime

Implement:

- Runtime initialization.
- Project structure.
- Scene management.
- Scene serialization.
- Object management.
- Transform system.
- Basic geometry.

Acceptance criteria:

An AI Agent can create a scene containing multiple 3D objects through CLI or API and save it.

## Phase 2 — Rendering Foundation

Implement:

- Graphics abstraction.
- Real-time renderer.
- Camera system.
- Basic materials.
- Lighting.
- Headless rendering.

Acceptance criteria:

The engine can render a scene containing multiple objects and produce valid image output without requiring an external 3D application.

## Phase 3 — Animation Foundation

Implement:

- Timeline.
- Keyframes.
- Interpolation.
- Animation evaluation.
- Motion utilities.
- Acceleration and deceleration.
- Anticipation.
- Follow-through.

Acceptance criteria:

An AI Agent can create an animated scene and render a deterministic image sequence.

## Phase 4 — Hybrid 2D/3D

Implement:

- Sprite support.
- 2D layers.
- 2D overlays.
- Basic line-art capabilities.
- Hybrid composition.

Acceptance criteria:

A rendered scene can combine 3D objects and 2D elements.

## Phase 5 — Cinematic Output

Implement:

- Camera animation.
- Scene sequencing.
- Render configuration.
- Video export.
- Basic post-processing.

Acceptance criteria:

An AI Agent can produce a complete short animated video from a programmatic scene specification.

# 9. Engineering Standards

Follow these principles:

- Modular architecture.
- Clear separation of responsibilities.
- Strong typing where supported.
- Automated testing.
- Deterministic animation evaluation.
- Reproducible rendering configuration.
- Structured logging.
- Meaningful error messages.
- Versioned scene specifications.
- Documentation for public APIs.
- No unnecessary abstractions.
- No premature optimization.

Every completed phase must include:

1. Implementation.
2. Tests.
3. Documentation.
4. Acceptance verification.
5. Updated roadmap.

Do not mark a feature complete merely because its code exists.

It must pass its acceptance criteria.

# 10. AI Agent Operating Instructions

You are the lead software architect and implementation engineer for this project.

Your responsibility is to build the Hybrid Cinematic Engine as an independent software product.

Follow these rules:

1. Read this specification before starting.
2. Inspect the local development environment.
3. Check available GPU and graphics capabilities.
4. Research relevant technologies before selecting the stack.
5. Present architecture decisions with trade-offs.
6. Document important decisions using ADRs.
7. Prefer the smallest architecture that can satisfy the requirements.
8. Avoid unnecessary dependencies.
9. Do not introduce a GUI.
10. Do not use Blender, Unreal Engine, or Godot as runtime dependencies.
11. Do not use Three.js as the primary rendering engine.
12. Do not implement the entire roadmap in one step.
13. Build incrementally and verify each phase.
14. Keep the project independently buildable and testable.
15. Maintain documentation as the architecture evolves.

## Decision Authority

You may make routine implementation decisions independently.

For major architectural decisions, present the alternatives and explain their trade-offs before committing.

Major decisions include:

- Primary programming language.
- Graphics API.
- Rendering architecture.
- Scene specification format.
- Animation architecture.
- Major external dependencies.

Do not silently replace the project vision with a generic 3D framework.

# 11. First Assignment

Your first task is NOT to build the complete engine.

Start with Phase 0.

Perform technical research and create an architecture proposal.

The proposal must answer:

1. Which programming language is most appropriate?
2. Which rendering technology provides the best balance between independence and development effort?
3. How can the engine render without a GUI?
4. How should 3D and 2D rendering coexist?
5. How should animation and motion mathematics be represented?
6. How should AI Agents communicate with the engine?
7. What is the minimum viable architecture?
8. What are the major technical risks?

Provide at least two viable architecture alternatives and a recommended solution.

Create the initial repository structure and documentation.

Do not begin full engine implementation until the architecture proposal is documented and the major technology decisions are justified.

The ultimate objective is a working engine that can create a stylized animated 3D scene, animate it using physics-informed motion, combine it with 2D elements, render it headlessly, and export the result as a video.
