# Scene Intelligence System
## Visual Understanding and Scene Construction

# 1. Purpose

Scene Intelligence is the system responsible for translating visual references and production instructions into actionable 3D scene specifications.

Its primary objective is to reduce the gap between an intended visual result and the actual scene constructed by the engine.

It is not merely an image recognition system.

It must understand the structural requirements necessary to recreate a visual composition using 3D assets, procedural geometry, materials, cameras, and lighting.

# 2. Core Responsibilities

1. Visual reference analysis.
2. Object decomposition.
3. Scene hierarchy planning.
4. Spatial relationship analysis.
5. Object dimension estimation.
6. Asset discovery.
7. Procedural modeling planning.
8. Material and texture planning.
9. Camera and composition planning.
10. Scene assembly instructions.
11. Visual validation.
12. Iterative refinement.

# 3. Processing Pipeline

## Stage 1: Reference Understanding

Analyze supplied images and production descriptions.

Identify:

- Main subjects.
- Secondary subjects.
- Environment.
- Props.
- Background elements.
- Dominant colors.
- Visual style.
- Lighting.
- Camera perspective.
- Composition.

Identify which elements are visually important.

Do not attempt to reproduce every incidental image detail if it does not contribute to the intended scene.

## Stage 2: Scene Decomposition

Break the reference into independently constructible elements.

Example:

Reference: A stylized character standing in a small forest.

Scene breakdown:

Environment:
- Ground.
- Terrain.
- Trees.
- Rocks.
- Background vegetation.

Main subject:
- Character body.
- Head.
- Arms.
- Legs.
- Clothing or accessories.

Props:
- Small objects near the character.

Lighting:
- Key light.
- Fill light.
- Environment illumination.

Camera:
- Main camera.
- Framing.
- Perspective.

Each object must have an identity and a defined purpose.

## Stage 3: Spatial Planning

Determine approximate:

- Object dimensions.
- Position.
- Rotation.
- Scale.
- Distance.
- Orientation.
- Parent-child relationships.

Use relative measurements when exact dimensions are unavailable.

Maintain a consistent scene coordinate system.

Do not independently estimate every object's scale without considering relationships to other objects.

## Stage 4: Construction Strategy

Choose one of three construction methods for each object.

### Asset-Based

Use when an appropriate existing asset is available.

### Procedural

Use when the object can be efficiently generated through geometry operations or parametric modeling.

### AI-Assisted Asset Creation

Use when a distinctive object cannot be adequately represented through existing assets or procedural modeling alone.

The system must explain the selected strategy.

## Stage 5: Geometry Planning

For each object, specify:

- Object identity.
- Shape.
- Silhouette.
- Geometry complexity.
- Dimensions.
- Important details.
- Construction method.
- Required materials.
- Required textures.

Avoid primitive-only simplification when it destroys the distinctive silhouette.

## Stage 6: Material Planning

Define:

- Base color.
- Surface characteristics.
- Texture requirements.
- Roughness.
- Transparency.
- Shading model.

Materials should be planned consistently across the scene.

## Stage 7: Composition Planning

Define:

- Camera position.
- Camera rotation.
- Field of view.
- Projection type.
- Subject placement.
- Foreground.
- Midground.
- Background.
- Lighting arrangement.

Composition must be planned before final scene assembly.

# 4. Structured Scene Specification

Scene Intelligence must produce a structured and versioned scene specification.

The following is an illustrative conceptual example, not a mandatory final schema:

```json
{
  "scene": {
    "name": "forest_character_scene",
    "coordinate_system": "engine_default"
  },
  "visual_direction": {
    "benchmark": "style-01",
    "description": "stylized cinematic"
  },
  "objects": [
    {
      "id": "main_tree",
      "category": "environment",
      "construction": "asset",
      "asset_query": "stylized large tree",
      "importance": "high",
      "transform": {
        "position": [0, 0, 0],
        "rotation": [0, 0, 0],
        "scale": [1, 1, 1]
      }
    },
    {
      "id": "custom_rock",
      "category": "environment",
      "construction": "procedural",
      "geometry": {
        "type": "custom_mesh"
      },
      "importance": "medium"
    }
  ],
  "camera": {
    "type": "perspective",
    "framing": "medium_wide"
  }
}
```

The actual schema must be versioned and formally defined during architecture design.

# 5. Scene Assembly

Once the scene plan is approved:

1. Resolve asset references.
2. Generate required procedural geometry.
3. Create required materials.
4. Instantiate scene objects.
5. Apply transforms.
6. Build object hierarchy.
7. Configure lighting.
8. Configure cameras.
9. Validate scene structure.
10. Render preview.

# 6. Progressive Construction

Do not build the entire scene at full detail immediately.

Use progressive construction.

### Pass 1: Blocking

Establish:

- Major objects.
- Spatial relationships.
- Camera.
- Composition.

### Pass 2: Silhouette

Improve:

- Object shapes.
- Proportions.
- Main subject appearance.

### Pass 3: Visual Detail

Add:

- Materials.
- Textures.
- Secondary geometry.
- Props.
- Environment details.

### Pass 4: Lighting and Composition

Refine:

- Lighting.
- Shadows.
- Color balance.
- Camera framing.

### Pass 5: Final Validation

Render and evaluate the completed scene.

# 7. Visual Validation

Compare actual output against the visual reference.

Evaluate:

- Silhouette.
- Proportions.
- Composition.
- Colors.
- Materials.
- Lighting.
- Scene completeness.
- Important details.

Produce a structured evaluation report.

Example:

```json
{
  "status": "needs_refinement",
  "issues": [
    {
      "category": "geometry",
      "object": "main_tree",
      "problem": "silhouette differs from reference",
      "severity": "high"
    },
    {
      "category": "composition",
      "problem": "main subject is incorrectly positioned",
      "severity": "medium"
    }
  ],
  "recommended_actions": [
    "rebuild main_tree geometry",
    "adjust main subject position"
  ]
}
```

# 8. Iterative Refinement

When validation fails:

1. Identify the largest visual discrepancies.
2. Determine which scene elements cause them.
3. Prioritize corrections.
4. Modify only the affected elements when possible.
5. Render again.
6. Reevaluate.

Avoid rebuilding the entire scene for every correction.

Maintain versioned scene states so previous successful states can be restored.

# 9. Quality and Reliability

Scene Intelligence must:

- Avoid unsupported assumptions.
- Record uncertain measurements.
- Maintain object identities.
- Maintain consistent scale.
- Use reusable construction plans.
- Produce traceable scene modifications.
- Respect asset licensing.
- Preserve approved visual characteristics.

# 10. User Approval

The AI Agent may recommend construction decisions.

The user retains final authority over:

- Visual references.
- Art direction.
- Important asset choices.
- Scene composition.
- Final visual approval.

# 11. Future Capabilities

Potential extensions:

- Multi-view reconstruction.
- Image-to-3D asset generation.
- Reference-guided procedural modeling.
- Automated object segmentation.
- Depth estimation.
- 3D spatial reasoning.
- AI-assisted geometry refinement.

These capabilities must be introduced incrementally.

# 12. Success Criteria

Scene Intelligence is successful when it can transform a visual reference into a structured, constructible scene whose rendered result preserves the important visual characteristics of the reference.

The system must optimize for actual scene quality, not merely successful object creation.