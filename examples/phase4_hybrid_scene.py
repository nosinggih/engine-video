"""Phase 4 showcase: Hybrid 2D/3D scene with toon shading, ink outlines, 3D strokes & 2D layers."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from hce.api import create_scene
from hce.export import save_png
from hce.renderer import HeadlessRenderer, RenderConfig
from hce.scene import (
    Circle2DElement,
    Line2DElement,
    Rect2DElement,
    Text2DElement,
)


def _generate_star_badge(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pts = []
    for i in range(10):
        ang = math.radians(i * 36 - 90)
        r = 54.0 if i % 2 == 0 else 24.0
        pts.append((64.0 + r * math.cos(ang), 64.0 + r * math.sin(ang)))
    draw.polygon(pts, fill=(255, 226, 78, 255), outline=(22, 24, 38, 255), width=5)
    img.save(path)
    return path


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    scene_file = repo_root / "examples" / "phase4_hybrid_scene.yaml"
    sprite_file = repo_root / "renders" / "phase4_star_sprite.png"
    out_png = repo_root / "renders" / "phase4_hybrid_preview.png"

    _generate_star_badge(sprite_file)

    # Grease Pencil-inspired 3D swirl ribbon wrapping around the stylized totem
    swirl_pts = [
        (
            1.65 * math.cos(a),
            0.35 + 0.34 * a,
            1.65 * math.sin(a),
        )
        for a in np.linspace(0.0, math.pi * 2.5, 48)
    ]

    builder = (
        create_scene(
            "hybrid_2d_3d_totem",
            description="Phase 4 Hybrid 2D/3D showcase with stylized line-art and Grease Pencil",
            fps=30,
            duration=5.0,
            resolution=(960, 540),
        )
        .add_material(
            "island_grad",
            style="gradient",
            base_color=(0.14, 0.34, 0.48, 1.0),
            secondary_color=(0.35, 0.85, 0.82, 1.0),
        )
        .add_material(
            "coral_toon",
            style="toon",
            base_color=(0.97, 0.44, 0.30, 1.0),
            secondary_color=(1.0, 0.88, 0.72, 1.0),
            toon_steps=3,
        )
        .add_material(
            "gold_toon",
            style="toon",
            base_color=(0.99, 0.80, 0.24, 1.0),
            toon_steps=3,
        )
        .add_material("stroke_cyan", style="flat", base_color=(0.35, 0.96, 1.0, 1.0))
        .add_material(
            "star_sprite_mat",
            style="flat",
            base_color=(1.0, 1.0, 1.0, 1.0),
            texture_path=str(sprite_file),
        )
        .add_camera("main", position=(4.5, 3.2, 6.2), target=(0.0, 1.35, 0.0), fov_deg=42.0)
        .add_light(
            "sun",
            light_type="directional",
            direction=(-0.7, -1.0, 0.4),
            intensity=1.2,
            cast_shadows=True,
        )
        .add_light("sky", light_type="ambient", color=(0.65, 0.78, 0.96, 1.0), intensity=0.4)
        # Background 2D stylized graphic sky & sun rings (composited BEHIND the 3D world)
        .add_2d_layer(
            "bg_graphic_sky",
            placement="background",
            elements=[
                Rect2DElement(
                    x=0.0, y=0.0, width=1.0, height=1.0, fill_color=(0.09, 0.11, 0.18, 1.0)
                ),
                Rect2DElement(
                    x=0.0, y=0.58, width=1.0, height=0.42, fill_color=(0.13, 0.16, 0.25, 1.0)
                ),
                Circle2DElement(
                    cx=0.50,
                    cy=0.42,
                    radius=0.33,
                    fill_color=(0.98, 0.56, 0.34, 0.92),
                    stroke_color=(1.0, 0.88, 0.62, 0.9),
                    stroke_width=0.008,
                ),
                Circle2DElement(
                    cx=0.50,
                    cy=0.42,
                    radius=0.41,
                    stroke_color=(0.35, 0.90, 0.95, 0.35),
                    stroke_width=0.004,
                ),
                Line2DElement(
                    points=[(0.0, 0.58), (1.0, 0.58)],
                    color=(0.35, 0.90, 0.95, 0.55),
                    stroke_width=0.004,
                ),
            ],
        )
        # 3D Stylized Stylized Island + Totem + Grease Pencil 3D Swirl + Billboard Sprite
        .add_cylinder(
            "island_pad",
            radius_top=2.3,
            radius_bottom=1.8,
            height=0.45,
            segments=12,
            flat_shaded=True,
            position=(0.0, 0.225, 0.0),
            material_id="island_grad",
        )
        .add_cube(
            "totem_body",
            width=1.35,
            height=1.35,
            depth=1.35,
            position=(0.0, 1.12, 0.0),
            rotation=(0.0, 22.0, 0.0),
            material_id="coral_toon",
        )
        .add_cone(
            "totem_crown",
            radius=0.76,
            height=1.15,
            segments=8,
            flat_shaded=True,
            parent_id="totem_body",
            position=(0.0, 1.25, 0.0),
            material_id="gold_toon",
        )
        .add_stroke_3d(
            "gp_energy_ribbon",
            swirl_pts,
            width=0.09,
            radial_segments=8,
            material_id="stroke_cyan",
        )
        .add_sprite(
            "spark_star_right",
            width=0.95,
            height=0.95,
            billboard="spherical",
            position=(1.9, 2.35, 0.6),
            material_id="star_sprite_mat",
        )
        .add_sprite(
            "spark_star_left",
            width=0.65,
            height=0.65,
            billboard="spherical",
            position=(-1.85, 1.85, 0.4),
            material_id="star_sprite_mat",
        )
        # Enable Pass 3 Stylized 3D Ink Outlines (Depth + Normal + Object-ID)
        .set_line_art(
            enabled=True,
            color=(0.05, 0.06, 0.10, 1.0),
            thickness=1.8,
            depth_threshold=0.05,
            normal_threshold=0.40,
            use_inverted_hull=False,
        )
        # Foreground 2D Cinematic Letterbox, Frame Reticles & Typography (composited OVER 3D)
        .add_2d_layer(
            "fg_cinematic_hud",
            placement="foreground",
            elements=[
                Rect2DElement(
                    x=0.0, y=0.0, width=1.0, height=0.085, fill_color=(0.04, 0.05, 0.08, 0.92)
                ),
                Rect2DElement(
                    x=0.0, y=0.915, width=1.0, height=0.085, fill_color=(0.04, 0.05, 0.08, 0.92)
                ),
                Line2DElement(
                    points=[(0.03, 0.14), (0.03, 0.11), (0.08, 0.11)],
                    color=(0.35, 0.96, 1.0, 0.85),
                    stroke_width=0.004,
                ),
                Line2DElement(
                    points=[(0.97, 0.86), (0.97, 0.89), (0.92, 0.89)],
                    color=(0.35, 0.96, 1.0, 0.85),
                    stroke_width=0.004,
                ),
                Text2DElement(
                    text="HYBRID CINEMATIC ENGINE // 2D + 3D LINE-ART",
                    x=0.04,
                    y=0.058,
                    font_size=0.032,
                    color=(0.94, 0.97, 1.0, 1.0),
                    align="left",
                ),
                Text2DElement(
                    text="PHASE 04 VERIFIED",
                    x=0.96,
                    y=0.968,
                    font_size=0.028,
                    color=(0.35, 0.96, 1.0, 0.95),
                    align="right",
                ),
            ],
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
