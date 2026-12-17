"""Phase 2 showcase: build and headlessly render a stylized 3D scene to PNG."""

from __future__ import annotations

import json
from pathlib import Path

from hce.api import create_scene
from hce.export import save_png
from hce.renderer import HeadlessRenderer, RenderConfig


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    scene_file = repo_root / "examples" / "phase2_stylized_scene.yaml"
    out_png = repo_root / "renders" / "phase2_preview.png"

    builder = (
        create_scene(
            "stylized_island",
            description="Phase 2 headless stylized toon, gradient, flat, and shadow showcase",
            fps=30,
            duration=5.0,
            resolution=(960, 540),
        )
        .add_material("ground_flat", style="flat", base_color=(0.24, 0.28, 0.38, 1.0))
        .add_material(
            "wave_grad",
            style="gradient",
            base_color=(0.10, 0.24, 0.44, 1.0),
            secondary_color=(0.18, 0.72, 0.76, 1.0),
        )
        .add_material(
            "coral_toon",
            style="toon",
            base_color=(0.96, 0.44, 0.30, 1.0),
            secondary_color=(1.0, 0.85, 0.65, 1.0),
            toon_steps=3,
        )
        .add_material(
            "gold_toon",
            style="toon",
            base_color=(0.98, 0.78, 0.26, 1.0),
            secondary_color=(1.0, 0.96, 0.78, 1.0),
            toon_steps=3,
        )
        .add_material(
            "mint_grad",
            style="gradient",
            base_color=(0.12, 0.48, 0.56, 1.0),
            secondary_color=(0.45, 0.95, 0.82, 1.0),
        )
        .add_material(
            "holo_orb",
            style="toon",
            base_color=(0.32, 0.88, 1.0, 1.0),
            opacity=0.55,
            toon_steps=2,
        )
        .add_camera(
            "hero_cam",
            projection="perspective",
            position=(4.8, 3.6, 6.2),
            target=(0.0, 1.1, 0.0),
            fov_deg=42.0,
        )
        .add_light(
            "sun_key",
            light_type="directional",
            color=(1.0, 0.96, 0.88, 1.0),
            intensity=1.2,
            direction=(-0.75, -1.0, 0.35),
            cast_shadows=True,
        )
        .add_light(
            "sky_ambient",
            light_type="ambient",
            color=(0.55, 0.72, 0.95, 1.0),
            intensity=0.38,
        )
        .add_light(
            "accent_point",
            light_type="point",
            color=(0.35, 0.90, 1.0, 1.0),
            intensity=0.65,
            position=(2.4, 2.2, 1.8),
            radius=9.0,
        )
        .add_plane("floor", width=18.0, depth=18.0, material_id="ground_flat")
        .add_procedural_wave(
            "stylized_terrain",
            width=10.0,
            depth=6.0,
            subdivisions_x=18,
            subdivisions_z=12,
            amplitude=0.28,
            frequency=1.2,
            position=(0.0, 0.36, -3.5),
            material_id="wave_grad",
        )
        .add_group("totem", position=(0.0, 0.0, 0.0))
        .add_cylinder(
            "base_ring",
            radius_top=1.15,
            radius_bottom=1.35,
            height=0.5,
            segments=10,
            flat_shaded=True,
            parent_id="totem",
            position=(0.0, 0.25, 0.0),
            material_id="mint_grad",
        )
        .add_cube(
            "hero_block",
            width=1.35,
            height=1.35,
            depth=1.35,
            parent_id="base_ring",
            position=(0.0, 0.92, 0.0),
            rotation=(0.0, 28.0, 0.0),
            material_id="coral_toon",
        )
        .add_cone(
            "crown",
            radius=0.72,
            height=1.15,
            segments=8,
            flat_shaded=True,
            parent_id="hero_block",
            position=(0.0, 1.25, 0.0),
            material_id="gold_toon",
        )
        .add_cylinder(
            "left_obelisk",
            radius_top=0.32,
            radius_bottom=0.55,
            height=2.4,
            segments=6,
            flat_shaded=True,
            position=(-2.4, 1.2, -0.6),
            rotation=(0.0, 18.0, 0.0),
            material_id="mint_grad",
        )
        .add_sphere(
            "floating_sphere",
            radius=0.68,
            segments=18,
            rings=12,
            flat_shaded=True,
            position=(2.1, 1.25, 0.8),
            material_id="holo_orb",
        )
    )

    builder.save(scene_file)
    renderer = HeadlessRenderer(backend="auto")
    result = renderer.render(
        builder.scene,
        RenderConfig(width=960, height=540, samples=4, shadows=True, shadow_map_size=2048),
    )
    save_png(result.image, out_png)
    print(json.dumps({"output": str(out_png), **result.to_metadata_dict()}, indent=2))


if __name__ == "__main__":
    main()
