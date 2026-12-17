# Asset Pipeline Specification
## Hybrid Asset-Based, Procedural, and AI-Assisted Construction

*Harmonized from `docs/revisi/ASSET_PIPELINE.md` · Target Implementation: **Phase 6***

## 1. Purpose & Hybrid Construction Philosophy

The HCE Asset Pipeline (`hce.assets` + `hce.geometry.modeling`) manages all external, procedural, and AI-assisted assets with uniform discovery, validation, normalization, caching, and reuse.

Every scene object chooses the best of three construction strategies:
1. **Asset-Based Reuse:** Reuse validated meshes (`.glb`/`.gltf`/`.obj`), textures, sprites, backdrops, or materials from the library when visually and geometrically compatible.
2. **Procedural Modeling:** Generate parametric geometry via `hce.geometry.modeling` (`extrude`, `bevel`, `lathe/revolve`, `loft`, curve ribbons, procedural surfaces) when geometry is clean to compute programmatically.
3. **AI-Assisted Asset Creation:** Provider-agnostic intake for externally generated textures, painted backdrops, alpha-cutout foliage/prop sprites, or AI 3D meshes—always validated, normalized, and metadata-tagged before entering a scene.

Primitive shapes remain valid for **blocking**, prototypes, and genuinely simple forms—not as the default for production-quality hero subjects.

## 2. Asset Categories & Library Layout

```text
assets/
├── library/
│   ├── geometry/        # Normalized .glb / .obj static meshes (environment, props, architecture, organic)
│   ├── materials/       # Reusable stylized MaterialSpec presets (.yaml/.json)
│   ├── textures/        # Base color, normal, roughness, opacity & hand-painted textures
│   ├── sprites/         # Alpha-cutout 2D world sprites & decals (with transparent border padding)
│   ├── backdrops/       # Painted 2D sky & distant environment plates
│   └── scenes/          # Modular reusable scene kits
├── generated/
│   ├── procedural/      # Saved procedural meshes & presets
│   └── ai_assisted/     # Validated & normalized AI-generated assets with provenance metadata
├── benchmarks/          # Visual reference benchmark library (see VISUAL_DIRECTION.md)
└── manifests/           # Registry index cache (`registry.json`)
```

## 3. Versioned Asset Metadata Schema (`asset.json`)

Every registered asset carries a Pydantic-validated `asset.json` sidecar:
- `schema_version`: `"1.0"`
- `asset_id`: unique slug (e.g. `foliage_meadow_clump_01`)
- `name`, `description`, `category` (`environment | prop | vehicle | architecture | organic | texture | sprite | backdrop | material | scene_kit`)
- `type` (`static_mesh | procedural_mesh | texture | sprite | backdrop | material | scene_kit`)
- `file_path`: relative path to primary artifact
- `style_tags`: list of style keywords (`stylized`, `painterly`, `toon`, `ghibli`, `low_poly`, etc.)
- `dimensions`: `{width, height, depth}` in HCE meters (for 3D meshes) or `{width, height}` in pixels (for 2D assets)
- `origin`: `"bottom_center" | "center" | "custom"`
- `source`: `"internal" | "procedural" | "user_provided" | "external_library" | "ai_assisted"`
- `license`: `{type, commercial_use, attribution_required, notes}`
- `version`: semver string (e.g. `"1.0.0"`)
- `dependencies`: list of referenced texture/material paths or asset IDs

## 4. Discovery, Validation & Normalization Rules

- **Discovery (`hce asset search`):** Filter by query text, `category`, `type`, `style_tags`, `commercial_use`, and dimension ranges—never filename alone.
- **Validation (`hce asset validate`):** Verifies file integrity, format readability, finite mesh buffers, non-degenerate bounding box, valid pivot/origin, resolved texture dependencies, and explicit license metadata.
- **Normalization (`hce asset import`):**
  - 3D meshes (`.glb`/`.gltf`/`.obj`): convert to right-handed Y-up meters, normalize pivot (default `bottom_center`), compute missing normals/UVs, inspect dimensions.
  - 2D sprites (`hce asset cutout`): border flood-fill background removal preserving interior highlights, 2px edge defringing, transparent border padding (preventing GPU repeat-wrap artifacts), and tight cropping.

## 5. Procedural Modeling Operators (`hce.geometry.modeling`)

Beyond Phase 1 primitives (`cube`, `sphere`, `plane`, `cylinder`, `cone`, `procedural_surface`), Phase 6 adds reusable modeling operators:
- `extrude_polygon(profile_2d, depth, bevel=...)`
- `lathe_profile(profile_2d, segments=24, angle_deg=360.0)` (wheels, lamps, vases, tree canopies, curved props)
- `bevel_box(width, height, depth, bevel=0.05, segments=2)`
- `loft_profiles(profiles_3d, closed=False)`
- `transform_mesh`, `merge_meshes`, `convert_to_flat_shaded` (already verified in Phase 1).

## 6. Success Criteria

AI Agents can discover and reuse registered assets, import normalized `.glb`/`.obj` meshes and alpha-cutout painted sprites, generate non-primitive procedural assets, validate all dependencies, and render production hybrid scenes without manual low-level file wrangling.
