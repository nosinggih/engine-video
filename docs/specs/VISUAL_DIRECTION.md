# Visual Direction & Reference Benchmark Specification

*Harmonized from `docs/revisi/VISUAL_DIRECTION.md` · Core Stylized Engine Verified (Phases 2 & 4) · Renderer & Benchmark Upgrades: **Phases 7–8***

## 1. Visual Philosophy

HCE targets **reference-driven stylized cinematic animation** rather than photorealism. Stylized does *not* mean visually simplistic: geometry, hand-painted/stylized textures, lighting, atmospheric depth, ink line-art, and composition must demonstrate intentional artistic direction.

Visual styles are driven by configurable materials, lighting, line-art, post-processing, and hybrid 2D/3D layers—allowing multiple styles (toon illustration, Ghibli painterly hybrid, low-poly graphic, stylized sci-fi) without changing the core runtime.

## 2. Visual Capability Pillars

- **Geometry:** Low-poly, mid-poly, stylized silhouettes, procedural modeling (`extrude`, `bevel`, `lathe`, `loft`), Grease Pencil `Stroke3D`, and imported `.glb`/`.obj` assets. Do not collapse distinctive silhouettes into raw primitives.
- **Materials & Textures:**
  - *Verified (Phases 2 & 4):* `flat`, `gradient`, `toon` (stepped cel bands, stylized hue-shifted shadows, rim & specular), albedo textures, alpha cutouts, and back-to-front transparency.
  - *Phase 7 Upgrade:* **Normal maps**, **roughness variation**, **spot lights**, and **atmospheric distance fog / morning haze** (seamlessly blending 3D ground horizons into 2D painted backdrops).
- **Hybrid 2D/3D Integration:** World-space sprites (`billboard`), image planes, 3D strokes, Pass 3 ink line-art, and `pycairo` background/foreground layers integrated directly into the camera and depth pipeline.

## 3. Visual Benchmark Library (`assets/benchmarks/`)

Reusable approved visual style baselines:

```text
assets/benchmarks/
  <style-id>/
    reference.png              # Approved visual target (user-confirmed)
    description.md             # Style notes & artistic intent
    visual-characteristics.json # Palette, lighting dir, silhouette & material traits
    evaluation-criteria.json   # Gate B thresholds & checklist
    approved-output.png        # User-approved HCE render baseline for regression tests
```

Rule: Never fabricate approval status—`approved-output.png` is locked only after explicit user confirmation.

## 4. Production Quality Gates (A / B / C)

- **Gate A — Structural Validation (Automated):** Required objects exist, dimensions and hierarchy are valid, materials/textures resolve, camera & lighting are configured, animations are deterministic and discontinuity-free.
- **Gate B — Visual Validation (Automated + AI Assessment):** Evaluates silhouette clarity, framing coverage, dominant color distribution against reference, material/lighting consistency, and environmental completeness—emitting actionable JSON (`status`, `issues[]`, `recommended_actions[]`).
- **Gate C — Final Approval (Human):** AI Agent presents rendered preview / Contact Sheet and Gate A/B report; the user retains final artistic approval.

## 5. Visual Regression Testing (Phase 8)

After renderer, shader, or compositor changes, re-render benchmark scenes and compare against `approved-output.png` using structural/color/perceptual metrics (not brittle raw-pixel equality alone) to catch unintended visual regressions early.
