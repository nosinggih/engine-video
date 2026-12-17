# Phase 6 — Asset Pipeline & Procedural Modeling Guide

**Implemented Packages:** `hce.assets`, `hce.geometry.modeling`  
**Schema Version:** `1.1` (100% backward-compatible with `1.0`)

Phase 6 moves HCE beyond primitive-only geometry assembly by introducing:
1. **Procedural Modeling Operators (`hce.geometry.modeling`)** — `extrude_polygon`, `bevel_box`, `lathe_profile`, and `loft_profiles`.
2. **Local Asset Pipeline (`hce.assets`)** — Versioned `asset.json` metadata, deterministic local catalog (`assets/manifests/catalog.json`), multi-criteria AI discovery, zero-dependency `.obj`/`.glb`/`.gltf` import & normalization, sprite alpha-cutout + RGB defringing, and automated asset validation.
3. **Renderer Sprite Clamping** — `MaterialSpec.texture_wrap` (`"repeat"` | `"clamp"`) with automatic `clamp-to-edge` sampling on `image_plane` and `sprite` geometry to eliminate UV wrap seams permanently.

---

## 1. Procedural Modeling Operators

All operators live in `hce.geometry.modeling`, are re-exported from `hce.geometry`, and are exposed both in `SceneSpec` and `SceneBuilder`:

```python
from hce.api.builder import SceneBuilder

sb = (
    SceneBuilder.create("modeling_demo")
    .add_material("terracotta", style="toon", base_color=(0.86, 0.42, 0.28, 1.0))
    # Rounded stylized crate / plinth
    .add_bevel_box("plinth", width=1.8, height=0.4, depth=1.8, bevel_radius=0.08, segments=3, material_id="terracotta")
    # Extruded concave 2D polygon with beveled rims
    .add_extrude("arch_sign", points_2d=[(-0.6, -0.3), (0.6, -0.3), (0.6, 0.3), (-0.6, 0.3)], depth=0.25, bevel_width=0.04, material_id="terracotta")
    # Rotational vessel / wheel / lantern
    .add_lathe("ceramic_urn", profile_ry=[(0.0, 0.0), (0.32, 0.0), (0.48, 0.45), (0.24, 0.95), (0.32, 1.15)], segments=24, material_id="terracotta")
    # Multi-ring lofted tube / curved frame / banked ribbon
    .add_loft("frame_tube", profiles_3d=[...], closed_ring=True, cap_ends=True, material_id="terracotta")
)
```

---

## 2. Asset Workspace & CLI (`hce asset ...`)

### Initialize Asset Taxonomy
```powershell
hce asset init assets --json
```
Creates `assets/library/{vehicles,characters,props,foliage,environments,backdrops,textures,sprites}`, `assets/generated/`, `assets/benchmarks/`, and `assets/manifests/catalog.json`.

### Import & Normalize External 3D Mesh (`.glb`, `.gltf`, `.obj`)
```powershell
hce asset import .\raw\lantern.obj --id stylized_lantern_v1 --category props --style stylized_toon --tags "lantern,warm,prop" --target-height 0.9 --pivot bottom_center --json
```
Automatically:
- Enforces right-handed Y-up (`--up-axis z` converts Z-up exports).
- Triangulates quads/n-gons, drops degenerate zero-area triangles, repairs missing normals/UVs.
- Scales to real-world meters (`--target-height` or `--scale`) and aligns pivot (`bottom_center`, `center`, `origin`).
- Writes a self-contained normalized `model.glb` + `asset.json` under `assets/library/<category>/<id>/` and refreshes `catalog.json`.

### Cutout & Defringe 2D Sprites (AI-Generated or Painted Art)
```powershell
hce asset cutout .\raw\foliage.jpg --output .\clean\foliage.png --threshold 42 --feather 14 --pad 4 --register-id meadow_bush_v1 --category foliage --tags "meadow,bush,foliage" --json
```
Runs border-connected scanline flood-fill (preserving interior bright highlights), boundary feathering, tight crop, safe transparent border padding, and multi-pass neighbor RGB defringing so billboard sprites render with zero white halo artifacts.

### Discover & Validate Assets (AI-Agent Native)
```powershell
hce asset search --query "lantern" --kind mesh --max-triangles 15000 --json
hce asset validate stylized_lantern_v1 --json
hce asset validate meadow_bush_v1 --json
```

---

## 3. Referencing Registered Assets in Scenes

```python
sb = (
    SceneBuilder.create("hybrid_diorama")
    .add_material("lantern_mat", style="toon", base_color=(0.94, 0.72, 0.28, 1.0))
    .add_material(
        "bush_mat",
        style="flat",
        base_color=(1.0, 1.0, 1.0, 1.0),
        asset_id="meadow_bush_v1",
        assets_root="assets",
        texture_wrap="clamp",
    )
    .add_asset_mesh(
        "hero_lantern",
        asset_id="stylized_lantern_v1",
        assets_root="assets",
        position=(0.0, 0.4, 0.0),
        material_id="lantern_mat",
    )
    .add_sprite(
        "bush_left",
        width=1.4,
        height=1.1,
        billboard="cylindrical",
        position=(-1.6, 0.55, -0.4),
        material_id="bush_mat",
    )
)
```
External mesh loads are cached by `(path, mtime_ns, normalization_params)` so multi-frame animation renders parse each `.glb`/`.obj` file only once.
