# Scene Intelligence System Specification
## Reference-Driven Scene Planning, Progressive Construction & Validation

*Harmonized from `docs/revisi/SCENE_INTELLIGENCE.md` · Framing Diagnostics & Contact Sheet Verified (Phases 2–3) · Full System Target: **Phase 8***

## 1. Purpose

Scene Intelligence (`hce.intelligence`) bridges visual references / production briefs and constructible HCE scenes. It is **provider-agnostic**—designed to be driven by any multimodal AI Agent (Codex, Claude Code, Antigravity, or custom orchestrators) via structured JSON/YAML contracts and deterministic verification tools.

## 2. Structured `ScenePlan` Workflow

Before assembling a complex production scene, an AI Agent produces a versioned **`ScenePlan`** (`plan.yaml`/`plan.json`):
1. **Reference & Brief Decomposition:** Main subjects, secondary subjects, environment, props, background elements, dominant color palette, lighting direction/mood, camera framing.
2. **Spatial & Scale Plan:** Consistent world coordinates, relative dimensions, parent-child hierarchy.
3. **Per-Object Construction Strategy:** Explicitly selects and justifies `asset` (with `asset_query`), `procedural` (modeling operator), or `ai_assisted` (painted backdrop/sprite/texture/mesh intake) for every object.
4. **Material, Lighting & Composition Plan:** Cohesive palette, shading styles, atmospheric depth, foreground/midground/background staging.

## 3. Five-Pass Progressive Construction

To prevent brittle one-shot scene generation, complex scenes progress through verifiable passes:
- **Pass 1 — Blocking:** Major object proportions, spatial placement, camera framing, Contact Sheet check.
- **Pass 2 — Silhouette:** Replace blocking primitives with library assets, procedural modeling (`lathe`/`extrude`/`bevel`), or hero rigs.
- **Pass 3 — Visual Detail:** Hand-painted/stylized textures, foliage/prop sprites, secondary props, 2D layers.
- **Pass 4 — Lighting & Atmosphere:** Directional/fill/spot lights, shadows, distance fog/haze, ink line-art, post-processing.
- **Pass 5 — Final Validation:** Execute Gate A + Gate B checks, refine only affected objects, save versioned snapshot, and present to user for Gate C approval.

## 4. Visual Validation & Iterative Refinement (`hce validate visual`)

Compares rendered frames against reference images and `ScenePlan` expectations across:
- **Gate A (Structural):** All planned object IDs present, valid dimensions/hierarchy, materials/lights/camera assigned, zero frustum clipping of hero subjects, animation sanity.
- **Gate B (Visual Analysis):** Color-palette earth-mover/histogram alignment, luminance/contrast balance, edge/silhouette density, and framing coverage—returning a structured JSON report:
  ```json
  {
    "status": "pass | needs_refinement",
    "gate_a": { "passed": true, "checks": [] },
    "gate_b": { "passed": false, "metrics": {} },
    "issues": [
      { "category": "composition", "object": "hero_tricycle", "problem": "...", "severity": "medium" }
    ],
    "recommended_actions": ["..."]
  }
  ```
- Agents refine **only** the flagged elements and re-validate without rebuilding the entire scene.
