# Phase 7 — Atmospheric Fog, Surface Material Depth & Spot Lights Guide

**Implemented In:** `hce.scene.schema`, `hce.renderer.shaders`, `hce.renderer.lights`, `hce.renderer.engine`, `hce.api.builder`, `hce.cli.main`

Phase 7 upgrades HCE's stylized WGSL rendering pipeline with three cohesive look-development tools while keeping local Intel UHD / AMD Radeon performance well under the `< 5 min` budget:

1. **Distance Fog & Atmospheric Haze (`FogConfig`):** Linear, exponential (`exp`), and quadratic-exponential (`exp2`) fog with optional vertical valley mist (`height_falloff`, `height_base`) and automatic painted-backdrop protection (`affect_backdrops=False`).
2. **Surface Material Depth (Normal Maps & Roughness):** Screen-space tangent normal mapping (`normal_map_path`, `normal_strength`) requiring zero extra vertex attributes, paired with stylized roughness-modulated toon specular & rim highlights (`roughness`, `roughness_map_path`). Pass 3 ink line art continues reading clean geometric normals from the G-buffer so outlines never speckle over textured normal relief.
3. **Spot Lights (`LightSpec.type == "spot"`):** Focused cone lighting (`position`, `direction`, `radius`, `inner_cone_deg`, `outer_cone_deg`) with smooth cone falloff, quadratic distance attenuation, toon-banded diffuse shading, and gloss-modulated specular accents.

---

## 1. Python API Usage (`SceneBuilder`)

```python
from hce.api.builder import SceneBuilder

sb = (
    SceneBuilder.create("atmospheric_courtyard", resolution=(1280, 720))
    # Matte normal-mapped stone vs glossy ceramic
    .add_material(
        "carved_stone",
        style="toon",
        base_color=(0.76, 0.72, 0.65, 1.0),
        normal_map_path="textures/stone_normal.png",
        normal_strength=1.1,
        roughness=0.86,
        roughness_map_path="textures/stone_roughness.png",
    )
    .add_material(
        "glossy_ceramic",
        style="toon",
        base_color=(0.20, 0.62, 0.72, 1.0),
        roughness=0.12,
    )
    # Focused warm overhead spotlight on the hero centerpiece
    .add_light(
        "center_spot",
        light_type="spot",
        color=(1.0, 0.86, 0.56, 1.0),
        intensity=1.8,
        position=(0.0, 4.4, 1.2),
        direction=(0.0, -0.95, -0.30),
        radius=12.0,
        inner_cone_deg=14.0,
        outer_cone_deg=26.0,
    )
    # Warm morning haze blending 3D meadow seamlessly into a 2D painted sky backdrop
    .set_fog(
        enabled=True,
        mode="linear",
        color=(0.94, 0.91, 0.81, 1.0),
        start=6.5,
        end=22.0,
        height_falloff=0.22,
        height_base=0.0,
        affect_backdrops=False,
    )
)
```

---

## 2. CLI Commands

### Configure Atmospheric Fog
```powershell
hce style fog scene.yaml --enable --mode linear --color 0.94,0.91,0.81,1.0 --start 6.5 --end 22.0 --height-falloff 0.22 --preserve-backdrops --json
```

### Add a Spot Light
```powershell
hce light add scene.yaml --id hero_spot --type spot --pos 0,4.4,1.2 --dir 0,-0.95,-0.3 --color 1.0,0.86,0.56,1.0 --intensity 1.8 --radius 12 --inner-cone 14 --outer-cone 26 --json
```

### Add a Normal-Mapped & Roughness-Tuned Material
```powershell
hce material add scene.yaml --id carved_stone --style toon --color 0.76,0.72,0.65,1.0 --normal-map textures/stone_normal.png --normal-strength 1.1 --roughness 0.86 --roughness-map textures/stone_roughness.png --json
```
