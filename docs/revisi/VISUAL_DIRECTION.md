# Visual Direction
## HCE Visual Standards and Reference Benchmark

# 1. Purpose

This document defines the visual standards of Hybrid Cinematic Engine.

Its purpose is to maintain visual consistency between:

- Approved visual references.
- Scene construction.
- Asset creation.
- Materials and textures.
- Lighting.
- Camera composition.
- Final rendered output.

The engine must not assume that stylized means visually simple.

Low-poly geometry is permitted, but the final result must still demonstrate intentional artistic direction.

# 2. Visual Philosophy

HCE targets stylized cinematic visuals.

The visual direction is reference-driven rather than restricted to one predefined art style.

The engine must support multiple visual styles without requiring changes to the core runtime.

Visual style must be represented through configurable parameters, materials, lighting, geometry, and composition.

# 3. Supported Visual Characteristics

## 3.1 Geometry

Support:

- Low-poly geometry.
- Mid-poly geometry.
- Stylized proportions.
- Exaggerated silhouettes.
- Rounded or angular forms.
- Handcrafted-looking shapes.
- Procedural geometry.
- Custom meshes.

Geometry complexity must be appropriate for the visual reference.

Do not simplify an object to primitive shapes when its distinctive silhouette or construction requires more detail.

## 3.2 Materials

Support:

- Flat colors.
- Stylized surface materials.
- Hand-painted textures.
- Gradient materials.
- Toon materials.
- Roughness variation.
- Transparency.
- Custom shaders where supported.

Material selection must follow the reference rather than defaulting every object to a generic material.

## 3.3 Texture

Texture systems should support:

- Base color.
- Normal maps where appropriate.
- Roughness.
- Opacity.
- Hand-painted textures.
- Procedural textures.
- Texture atlases where beneficial.

Textures should reinforce the desired art direction.

## 3.4 Lighting

Lighting must support artistic control.

Potential capabilities:

- Directional lighting.
- Point lighting.
- Spot lighting.
- Ambient illumination.
- Shadow casting.
- Soft shadows.
- Color temperature.
- Light intensity.
- Atmospheric effects.

Lighting must be treated as a major component of visual quality.

## 3.5 Composition

The engine must support:

- Camera framing.
- Subject placement.
- Depth composition.
- Foreground, midground, and background.
- Visual hierarchy.
- Negative space.
- Camera perspective.
- Cinematic camera movement.

# 4. Hybrid 2D and 3D Direction

HCE must support combinations of 2D and 3D.

Potential applications:

- 3D geometry with 2D outlines.
- Hand-drawn visual details.
- 2D sprites inside 3D environments.
- 2D foreground elements.
- Illustration overlays.
- Hybrid backgrounds.
- Graphic effects.

The 2D system should be integrated with the 3D scene and camera pipeline.

It must not be treated only as an unrelated post-production overlay.

# 5. Visual Reference Benchmark

Every production project may define one or more visual references.

A reference must be treated as a visual specification, not merely inspiration.

For each reference, the production system should identify:

- Main subject.
- Object silhouettes.
- Relative proportions.
- Color palette.
- Material characteristics.
- Texture characteristics.
- Lighting direction.
- Shadow characteristics.
- Camera angle.
- Composition.
- Environment details.
- Distinctive artistic features.

Reference analysis must distinguish essential characteristics from incidental details.

# 6. Visual Benchmark Library

The project must maintain a reusable benchmark library.

Suggested structure:

assets/
  benchmarks/
    style-01/
      reference.png
      description.md
      visual-characteristics.json
      evaluation-criteria.json
      approved-output.png

    style-02/
      reference.png
      description.md
      visual-characteristics.json
      evaluation-criteria.json
      approved-output.png

Each benchmark must have:

- Unique identifier.
- Reference image.
- Description.
- Visual characteristics.
- Expected output characteristics.
- Evaluation criteria.
- Approval status.

Do not invent benchmark images or claim that a style has been approved without user confirmation.

# 7. Visual Fidelity Requirements

The rendered result must be evaluated against its reference.

Evaluation dimensions:

1. Silhouette similarity.
2. Object proportions.
3. Scene composition.
4. Color distribution.
5. Material appearance.
6. Lighting characteristics.
7. Environmental detail.
8. Visual hierarchy.
9. Camera framing.
10. Overall artistic consistency.

Use a combination of:

- Automated image analysis.
- Image comparison.
- Geometric checks.
- Scene metadata validation.
- AI-assisted visual assessment.
- Human approval.

Pixel similarity alone must not determine visual quality.

Different rendering conditions can produce different pixels while maintaining the same artistic direction.

# 8. Production Quality Gate

Before a scene is approved for production, it must pass:

## Gate A: Structural Validation

- Required objects exist.
- Object dimensions are reasonable.
- Scene hierarchy is correct.
- Materials are assigned.
- Camera is configured.
- Lighting is configured.

## Gate B: Visual Validation

- Main silhouettes match the intended design.
- Composition follows the reference.
- Colors and materials are appropriate.
- Important visual details are present.
- No unnecessary primitive-only simplification.

## Gate C: Final Approval

The AI Agent presents the rendered preview and evaluation report.

The user retains final artistic approval.

# 9. Visual Regression

Maintain approved reference scenes and their outputs.

After significant renderer or material system changes:

- Render the benchmark scenes again.
- Compare the output with approved baselines.
- Detect unintended visual regressions.
- Report affected visual characteristics.

# 10. Quality Principle

Visual quality must not be measured by polygon count alone.

The target is intentional, coherent, and reference-consistent visual production.

A simple scene may be visually excellent.

A complex scene may still be visually poor.

The final artistic result is the priority.