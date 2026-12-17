# Phase 4 — Hybrid 2D/3D Composition & Stylized Line-Art Reference

Phase 4 completes HCE's core **Hybrid 2D/3D** architecture: stylized 3D objects, Grease Pencil-inspired 3D vector strokes, depth-tested 2D sprites & image planes, GPU ink line-art outlines, and crisp resolution-independent `pycairo` 2D vector layers composited with premultiplied alpha.

## 1. World-Space 2D Elements (Depth-Tested in 3D Pass)

- **`image_plane` (`ImagePlaneGeometry`):** Vertical XY quad in 3D space with full transforms, alpha cutout (`discard`), and occlusion.
- **`sprite` (`SpriteGeometry`):** Camera-facing billboard (`spherical` or `cylindrical`) automatically oriented toward the active camera each frame.
- **`stroke_3d` (`Stroke3DGeometry`):** Grease Pencil-inspired 3D vector stroke extruded using parallel-transport framing (twist-free!) so strokes wrap around and occlude naturally behind 3D geometry.

## 2. Pass 3 — Stylized 3D Line-Art (`LineArtConfig`)

- **Screen-Space G-buffer Edge Detection (WGSL):** Pass 2 outputs a resolved `rgba16float` G-buffer containing octahedral normals, linear camera distance, and normalized object IDs. Pass 3 detects silhouettes, creases, and inter-object boundaries with anti-aliased `smoothstep` ink blending.
- **Optional Inverted-Hull Pass:** Set `use_inverted_hull=True` for bold comic-book exterior contours.
- **Per-Object Toggle:** Any `SceneObject` can opt out via `outline_enabled=False`.

## 3. Pass 4 — Screen-Space 2D Vector & Overlay Layers (`Layer2DSpec` / `pycairo`)

- Placement: `"background"` (composited **behind** transparent-cleared 3D scene) or `"foreground"` (composited **over** 3D scene + outlines).
- Elements (normalized `[0, 1]` frame coordinates for resolution independence): `line`, `rect` (with rounded corners), `circle`, `text` (with optional shadow & alignment), and `image`.
- Compositing uses exact premultiplied Porter-Duff `source-over` blending to eliminate dark alpha fringes.

## 4. CLI Commands

```powershell
# Add Grease Pencil 3D stroke
hce object add scene.yaml --id ribbon --type stroke_3d --points "-1,0.5,0;0,1.6,0.5;1,0.5,0" --stroke-width 0.08 --json

# Enable stylized 3D ink line-art
hce style line-art scene.yaml --enable --thickness 1.8 --color 0.05,0.06,0.10,1.0 --json

# Add 2D vector overlay layer
hce layer2d add scene.yaml --id hud --placement foreground --text "SCENE 01" --x 0.05 --y 0.08 --json
hce layer2d list scene.yaml --json
```
