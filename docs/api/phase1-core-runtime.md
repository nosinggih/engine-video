# Phase 1 — Core Runtime API & CLI Reference

This document summarizes the public Python API and CLI surface implemented in **Phase 1**.

## 1. CLI Commands (`hce`)

All commands support `--json` for structured machine-readable output:
- Success envelope: `{"ok": true, "command": "...", "data": { ... }}`
- Error envelope (exit code `1`): `{"ok": false, "command": "...", "error": {"code": "...", "message": "...", "details": { ... }}}`

### Project & Schema
```powershell
hce info --json
hce init .\my_project --name my_project --json
hce schema export --out .\scene.schema.json
```

### Scene Lifecycle
```powershell
hce scene create .\my_project\scenes\intro.yaml --name intro --fps 30 --duration 5.0 --json
hce scene validate .\my_project\scenes\intro.yaml --json
hce scene inspect .\my_project\scenes\intro.yaml --json
```

### Scene Objects & Hierarchy
```powershell
hce object add .\my_project\scenes\intro.yaml --id root --type group --pos 0,0,0 --json
hce object add .\my_project\scenes\intro.yaml --id body --type cube --parent root --pos 0,1,0 --json
hce object add .\my_project\scenes\intro.yaml --id head --type sphere --parent body --pos 0,1.2,0 --flat-shaded --json
hce object update .\my_project\scenes\intro.yaml --id root --rot 0,45,0 --json
hce object list .\my_project\scenes\intro.yaml --json
hce object remove .\my_project\scenes\intro.yaml --id head --json
```

## 2. Python Programmatic API (`hce.api`)

```python
from hce import create_scene, load_scene

builder = (
    create_scene("stylized_totem", fps=30, duration=5.0)
    .add_material("toon_teal", style="toon", base_color=(0.15, 0.72, 0.68, 1.0))
    .add_camera("main", position=(0.0, 2.5, 6.0), target=(0.0, 1.0, 0.0))
    .add_plane("ground", width=10.0, depth=10.0)
    .add_group("totem_root", position=(0.0, 0.0, 0.0))
    .add_cylinder("base", height=0.8, parent_id="totem_root", position=(0.0, 0.4, 0.0), material_id="toon_teal")
    .add_cube("mid", width=0.9, height=0.9, depth=0.9, parent_id="base", position=(0.0, 0.85, 0.0), rotation=(0.0, 30.0, 0.0), material_id="toon_teal")
    .add_cone("top", radius=0.55, height=0.9, flat_shaded=True, parent_id="mid", position=(0.0, 0.9, 0.0), material_id="toon_teal")
)

builder.save("examples/phase1_basic_scene.yaml")
evaluated = load_scene("examples/phase1_basic_scene.yaml").evaluate(time=0.0)
print(evaluated.to_summary_dict())
```

## 3. Architectural Guarantees Verified in Phase 1
- **Renderer Independence:** `hce.core`, `hce.geometry`, `hce.scene`, `hce.api`, and `hce.cli` have zero GPU or GUI imports.
- **Deterministic Evaluation:** `Scene.evaluate(time=...)` resolves topological parent-before-child world matrices in `float64` and validates all mesh buffers (`float32` positions/normals/UVs, `uint32` triangle indices).
- **Strict Validation:** Duplicate IDs, missing parents/materials, invalid clip planes, and cyclic parent-child graphs are rejected immediately at both schema load and runtime mutation boundaries.
