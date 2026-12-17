# Asset Pipeline & Procedural Modeling Architecture (V2)

**Status:** Design Specification (Targeted for Phase 6 / Stage A)  
**Companion Specification:** [docs/specs/ASSET_PIPELINE.md](../specs/ASSET_PIPELINE.md)  
**Related ADR:** [ADR-0007](../adr/0007-asset-pipeline-and-hybrid-construction.md)

---

## 1. Purpose & Design Drivers

During MVP verification (Phases 0–5), HCE proved that deterministic procedural assembly and hybrid 2D/3D rendering run fast on Windows (`41.90s` for a 5s 720p hybrid scene on Intel UHD 730). However, building complex hero subjects, organic props, and textured environments solely out of primitive cubes/spheres/cylinders hits a visual quality ceiling, while ad-hoc scripts for AI-generated sprite cutouts (e.g., `examples/prepare_hybrid_assets.py`) need to be promoted into first-class, validated engine subsystems.

This document specifies the architecture for:
1. **`hce.assets`** — Asset metadata schema, local registry/discovery, 3D mesh importers (`.glb`/`.gltf`/`.obj`), sprite alpha-cutout & defringe processor, and validation gates.
2. **`hce.geometry.modeling`** — True procedural modeling operators (`extrude`, `bevel`, `lathe`, `loft`) that output standard validated `MeshData`.
3. **Scene & Renderer Integration** — Zero-friction plugging of imported meshes, asset references, and clamped sprite textures into `SceneSpec`, `hce.scene.geometry_builder`, and `HeadlessRenderer`.

---

## 2. Directory Taxonomy

Assets live in a deterministic, version-controllable directory layout under the workspace root (or any project root created by `hce init`):

```text
assets/
├── library/                     # Curated, reusable production assets
│   ├── vehicles/
│   │   └── tricycle_stylized_v1/
│   │       ├── asset.json       # Mandatory versioned metadata
│   │       ├── model.glb        # Normalized geometry (or .obj / .png)
│   │       ├── textures/        # Optional albedo, normal, roughness maps
│   │       └── preview.png      # Optional rendered thumbnail
│   ├── characters/
│   ├── props/
│   ├── foliage/
│   ├── environments/
│   ├── backdrops/
│   ├── textures/
│   └── sprites/
├── generated/                   # AI-assisted / procedural staging area
│   └── <session-or-slug>/       # Must pass validator before promotion to library/
├── benchmarks/                  # Visual Benchmark Library (used by Scene Intelligence)
│   └── <style-id>/
│       ├── benchmark.json
│       └── reference_01.png
└── manifests/
    └── catalog.json             # Auto-built deterministic registry index (regeneratable)
```

---

## 3. Module Architecture

### 3.1 `hce.assets` Package Layout

```text
src/hce/assets/
├── __init__.py       # Public exports
├── schema.py         # Pydantic models: AssetMetadata, AssetBounds, AssetPivot, AssetValidationReport
├── registry.py       # AssetRegistry: scan, index, multi-criteria search, promote
├── importer.py       # Load & normalize .glb/.gltf/.obj into MeshData + material hints
├── cutout.py         # Sprite alpha-cutout, flood-fill background removal, defringe & safe padding
└── validator.py      # Structural, bounds, winding, UV, alpha-edge & texture checks
```

### 3.2 `AssetMetadata` Schema (`hce.assets.schema`)

Every asset directory contains an `asset.json` validated via Pydantic v2:

```json
{
  "schema_version": "1.0",
  "id": "meadow_foliage_clump_v1",
  "name": "Morning Meadow Foliage Clump",
  "kind": "sprite",
  "category": "foliage",
  "style": "stylized_painterly",
  "source": "ai_generated",
  "file": "foliage_clump.png",
  "textures": [],
  "tags": ["grass", "flowers", "meadow", "morning", "billboard"],
  "pivot": "bottom_center",
  "units": "meters",
  "dimensions": [1.4, 1.1, 0.05],
  "scale_factor": 1.0,
  "triangle_count": 2,
  "has_uvs": true,
  "has_normals": true,
  "alpha_mode": "cutout",
  "license": "project-internal",
  "prompt_provenance": "Painted botanical meadow grass clump on clean white background"
}
```

Key enum values:
- `kind`: `"mesh" | "sprite" | "backdrop" | "texture" | "material_pack"`
- `source`: `"handcrafted" | "procedural" | "ai_generated" | "imported"`
- `pivot`: `"bottom_center" | "center" | "origin"`
- `alpha_mode`: `"opaque" | "cutout" | "blend"`

### 3.3 Asset Registry & Discovery (`hce.assets.registry`)

`AssetRegistry` provides deterministic, zero-database indexing over `assets/library/` and `assets/generated/`:
- **`scan(roots)`** walks asset directories, validates each `asset.json`, and writes a deterministic sorted index to `assets/manifests/catalog.json`.
- **`search(query, category, style, kind, tags, max_triangles)`** performs deterministic relevance scoring across `id`, `name`, `category`, `style`, and `tags`, returning structured records so AI agents can resolve existing assets before authoring new geometry.
- **`resolve(asset_id)`** maps an `asset_id` to its absolute verified paths, raising a typed `AssetNotFoundError` or `AssetValidationError` when missing/corrupt.

### 3.4 3D Mesh Importer & Normalization (`hce.assets.importer`)

#### Dependency Choice
- **OBJ (`.obj`):** Pure Python + NumPy parser (zero extra dependencies, supports vertices, normals, UVs, triangulated faces, and material groups).
- **glTF 2.0 / GLB (`.glb`, `.gltf`):** Evaluate `trimesh` (or lightweight `pygltflib` + NumPy) in Phase 6 ensuring pure-Python/Windows wheel compatibility with Python 3.13 without requiring a C++ compiler.

#### Deterministic Normalization Pipeline
Every imported 3D mesh passes through a pure normalization pipeline before producing `MeshData`:
1. **Coordinate System Validation:** Enforce right-handed Y-up (glTF 2.0 native; optional `--up-axis z` conversion for Z-up `.obj` exports).
2. **Triangulation & Index Normalization:** Convert polygons to `uint32` indexed triangles; drop degenerate zero-area triangles.
3. **Normal & UV Repair:** Preserve authored normals when valid; compute smooth or flat vertex normals via `hce.geometry.mesh` if missing; synthesize planar/box fallback UVs if absent (flagged as a warning in validation).
4. **Scale & Pivot Normalization:**
   - Optional target height scaling (`target_height_m`) so assets conform to real-world meter scale.
   - Pivot alignment: `"bottom_center"` translates the mesh so `min_y == 0.0` and `(min_x + max_x)/2 == 0.0`, `(min_z + max_z)/2 == 0.0`.
5. **Material & Texture Extraction:** Extract embedded glTF base-color/normal/roughness textures to `textures/` alongside `asset.json` and emit compatible `MaterialSpec` suggestions.

### 3.5 Sprite Alpha-Cutout & Defringe Processor (`hce.assets.cutout`)

Formalizes the proven pipeline from our Hybrid Meadow benchmark (`examples/prepare_hybrid_assets.py`) into a reusable, deterministic library & CLI tool (`hce asset cutout`):
1. **Border Flood-Fill Masking:** Starting from image border pixels, BFS flood-fills pixels within a configurable Euclidean RGB distance threshold of the background color (default white `(255, 255, 255)` or sampled corner median), protecting interior bright highlights (e.g., white flower petals) from accidental holes.
2. **Soft Edge Feathering:** Optional 1-pixel alpha feather band along the silhouette boundary for smooth anti-aliasing under linear GPU filtering.
3. **Color Defringing (Alpha Premultiply Bleed):** Replaces the RGB channels of fully/near-transparent pixels (`alpha < 10`) with the nearest opaque neighbor color (or mean foreground edge color) so bilinear GPU filtering never blends white background halo pixels into sprite edges.
4. **Safe Transparent Padding:** Adds configurable transparent border padding (default 4 px on all 4 sides) and pairs with `clamp_to_edge` GPU texture sampling on sprites to completely eliminate UV wrap seams.
5. **Tight Crop & Aspect Report:** Crops to opaque bounding box + padding and outputs exact `(width, height, aspect_ratio)` for `asset.json` and `SpriteGeometry`.

### 3.6 Asset Validator (`hce.assets.validator`)

Before an asset enters `assets/library/` or is consumed in a scene, `validate_asset(path)` checks:
- Valid `asset.json` schema and existing target file(s).
- **For `mesh`:** non-empty finite vertex positions/normals, valid triangle indices, non-zero bounding box, triangle budget check (e.g., warning above 50k tris for stylized local rendering), pivot alignment tolerance.
- **For `sprite` / `backdrop` / `texture`:** readable RGBA/RGB PNG/JPG, power-of-two/reasonable resolution bounds (`<= 4096px`), alpha channel presence for `cutout`/`blend` sprites, and transparent-edge defringe check (detects bright white fringe halo next to opaque edges).

---

## 4. Procedural Modeling Operators (`hce.geometry.modeling`)

All operators are pure deterministic functions returning validated `MeshData` with clean normals and UVs:

| Operator | Signature Concept | Primary Use Cases |
| :--- | :--- | :--- |
| **`extrude_polygon`** | `(points_2d, depth, cap_top=True, cap_bottom=True, bevel_width=0.0, bevel_segments=1)` | Architectural facades, signs, brackets, custom stylized props, logo extrusion |
| **`bevel_box`** | `(size=(w, h, d), bevel_radius=0.05, segments=2)` | Rounded stylized crates, vehicles, UI monoliths, clean specular/toon rim catches |
| **`lathe_profile`** | `(profile_rz, segments=24, angle_deg=360.0, smooth_normals=True)` | Wheels, tires, vases, bottles, lanterns, lamps, stylized trees, cones with curvature |
| **`loft_profiles`** | `(profiles_3d, closed_ring=True, cap_ends=True)` | Curved handlebars, bicycle frames, organic trunks, roads/paths with banking, ribbons |

All operators support `flat_shaded: bool = False` (reusing `convert_to_flat_shaded`) and integrate into `GeometrySpec` as declarative geometry types (`"extrude"`, `"bevel_box"`, `"lathe"`, `"loft"`) as well as `"asset_mesh"` (referencing a registered asset ID or relative `.glb`/`.obj` path).

---

## 5. Scene Schema & Renderer Integration

1. **`SceneSpec` Extension (`schema_version: "1.1"`, backward-compatible with `"1.0"`):**
   - `GeometrySpec.type` adds `"asset_mesh"`, `"extrude"`, `"bevel_box"`, `"lathe"`, `"loft"`.
   - `GeometrySpec` adds optional `asset_id: str | None` and `mesh_path: str | None`.
   - `SpriteGeometry` / `ImagePlaneGeometry` can resolve `image_path` via `asset_id` as well as direct file path.
2. **Renderer Sampler Fix for Sprites & Backdrops:**
   - `HeadlessRenderer` uses `address_mode_u/v = clamp-to-edge` for `sprite` and `image_plane` textures (while retaining `repeat` for tiling terrain/road textures via a `MaterialSpec.texture_wrap: Literal["repeat", "clamp"]` flag).
3. **CLI Extensions (`hce asset ...`):**
   - `hce asset init <dir>` — scaffold `assets/` folder taxonomy.
   - `hce asset register <path> --id ... --category ... --style ...` — create/update `asset.json` & rebuild catalog.
   - `hce asset import <file.glb|.obj> --id ... [--target-height 1.2] [--pivot bottom_center]` — normalize & register 3D asset.
   - `hce asset cutout <raw.png> --output <out.png> [--threshold 38] [--pad 4] [--register-id ...]` — process AI-generated sprite sheet/image into clean alpha-cutout sprite.
   - `hce asset search [--query ...] [--category ...] [--style ...] [--kind ...] [--json]` — structured AI discovery.
   - `hce asset validate <path-or-id> [--json]` — run Gate-level asset verification.
