"""Phase 5 finale & benchmark: 5-second 1080p multi-shot Hybrid 2D/3D cinematic MP4 export."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from hce.api import create_scene
from hce.export import export_video, save_png
from hce.renderer import HeadlessRenderer, render_contact_sheet
from hce.scene import (
    AnticipationModifierSpec,
    Circle2DElement,
    KeyframeSpec,
    Line2DElement,
    OscillationModifierSpec,
    OverlapDelayModifierSpec,
    Rect2DElement,
    SpringFollowThroughModifierSpec,
    SquashStretchModifierSpec,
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
    draw.polygon(pts, fill=(255, 232, 92, 255), outline=(20, 22, 36, 255), width=5)
    img.save(path)
    return path


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    scene_file = repo_root / "examples" / "phase5_cinematic_short.yaml"
    sprite_file = repo_root / "renders" / "phase5_star_sprite.png"
    sheet_png = repo_root / "renders" / "phase5_contact_sheet.png"
    out_mp4 = repo_root / "renders" / "phase5_cinematic_short.mp4"

    _generate_star_badge(sprite_file)

    swirl_pts = [
        (1.75 * math.cos(a), 0.35 + 0.34 * a, 1.75 * math.sin(a))
        for a in np.linspace(0.0, math.pi * 2.5, 48)
    ]

    builder = (
        create_scene(
            "hce_cinematic_short",
            description="Complete 5-second 1080p multi-shot Hybrid 2D/3D cinematic animation",
            fps=30,
            duration=5.0,
            resolution=(1920, 1080),
        )
        .add_material(
            "island_grad",
            style="gradient",
            base_color=(0.12, 0.34, 0.48, 1.0),
            secondary_color=(0.35, 0.88, 0.84, 1.0),
        )
        .add_material(
            "coral_toon",
            style="toon",
            base_color=(0.97, 0.44, 0.30, 1.0),
            secondary_color=(1.0, 0.90, 0.72, 1.0),
            toon_steps=3,
        )
        .add_material("gold_toon", style="toon", base_color=(0.99, 0.80, 0.24, 1.0), toon_steps=3)
        .add_material("ribbon_cyan", style="flat", base_color=(0.40, 0.97, 1.0, 1.0))
        .add_material(
            "star_mat",
            style="flat",
            base_color=(1.0, 1.0, 1.0, 1.0),
            texture_path=str(sprite_file),
        )
        # Multi-shot camera setup: wide establishing orbit + hero close-up dolly
        .add_camera("cam_wide", position=(0.0, 3.6, 8.6), target=(0.0, 1.2, 0.0), fov_deg=42.0)
        .add_camera(
            "cam_hero",
            position=(4.8, 2.5, 5.2),
            target=(2.0, 1.3, 0.0),
            fov_deg=38.0,
            active=False,
        )
        .add_light(
            "sun",
            light_type="directional",
            direction=(-0.65, -1.0, 0.38),
            intensity=1.2,
            cast_shadows=True,
        )
        .add_light("sky", light_type="ambient", color=(0.62, 0.78, 0.96, 1.0), intensity=0.40)
        # Background 2D stylized vector sky
        .add_2d_layer(
            "bg_sky",
            placement="background",
            elements=[
                Rect2DElement(
                    x=0.0, y=0.0, width=1.0, height=1.0, fill_color=(0.08, 0.10, 0.17, 1.0)
                ),
                Rect2DElement(
                    x=0.0, y=0.60, width=1.0, height=0.40, fill_color=(0.12, 0.15, 0.24, 1.0)
                ),
                Circle2DElement(
                    cx=0.50,
                    cy=0.43,
                    radius=0.32,
                    fill_color=(0.98, 0.56, 0.34, 0.92),
                    stroke_color=(1.0, 0.90, 0.65, 0.90),
                    stroke_width=0.007,
                ),
                Circle2DElement(
                    cx=0.50,
                    cy=0.43,
                    radius=0.41,
                    stroke_color=(0.35, 0.92, 0.98, 0.35),
                    stroke_width=0.004,
                ),
                Line2DElement(
                    points=[(0.0, 0.60), (1.0, 0.60)],
                    color=(0.35, 0.92, 0.98, 0.55),
                    stroke_width=0.003,
                ),
            ],
        )
        # 3D Stylized World: dual island pads, animated totem, rotating 3D Grease Pencil swirl
        .add_cylinder(
            "pad_left",
            radius_top=1.55,
            radius_bottom=1.25,
            height=0.45,
            segments=12,
            flat_shaded=True,
            position=(-2.1, 0.225, 0.0),
            material_id="island_grad",
        )
        .add_cylinder(
            "pad_right",
            radius_top=1.85,
            radius_bottom=1.45,
            height=0.45,
            segments=12,
            flat_shaded=True,
            position=(2.1, 0.225, 0.0),
            material_id="island_grad",
        )
        .add_cube(
            "hero_body",
            width=1.15,
            height=1.15,
            depth=1.15,
            position=(-2.1, 1.025, 0.0),
            material_id="coral_toon",
        )
        .add_cone(
            "hero_crown",
            radius=0.64,
            height=1.0,
            segments=8,
            flat_shaded=True,
            parent_id="hero_body",
            position=(0.0, 1.08, 0.0),
            material_id="gold_toon",
        )
        .add_stroke_3d(
            "energy_swirl",
            swirl_pts,
            width=0.085,
            radial_segments=8,
            position=(2.1, 0.0, 0.0),
            material_id="ribbon_cyan",
        )
        .add_sprite(
            "star_right",
            width=0.85,
            height=0.85,
            position=(3.6, 2.35, 0.5),
            material_id="star_mat",
        )
        .add_sprite(
            "star_left",
            width=0.65,
            height=0.65,
            position=(-3.2, 2.0, -0.4),
            material_id="star_mat",
        )
        # Physics-informed 12-principles animation
        .animate_object(
            "hero_body",
            "position",
            [
                KeyframeSpec(time=0.55, value=(-2.1, 1.025, 0.0)),
                KeyframeSpec(
                    time=2.05,
                    value=(2.1, 1.025, 0.0),
                    interpolation="arc",
                    arc_height=2.5,
                    easing="ease_in_out_cubic",
                ),
            ],
            modifiers=[
                AnticipationModifierSpec(duration=0.35, strength=0.6),
                SpringFollowThroughModifierSpec(stiffness=16.0, damping_ratio=0.42),
                SquashStretchModifierSpec(intensity=0.35, max_stretch=1.45, preserve_volume=True),
            ],
        )
        .animate_object(
            "hero_body",
            "rotation",
            [
                KeyframeSpec(time=0.55, value=(0.0, 0.0, 0.0)),
                KeyframeSpec(
                    time=2.05,
                    value=(0.0, 180.0, -16.0),
                    interpolation="slerp",
                    easing="ease_in_out_cubic",
                ),
                KeyframeSpec(
                    time=2.75,
                    value=(0.0, 210.0, 0.0),
                    interpolation="slerp",
                    easing="ease_out_back",
                ),
                KeyframeSpec(
                    time=4.8,
                    value=(0.0, 390.0, 0.0),
                    interpolation="slerp",
                    easing="ease_in_out_sine",
                ),
            ],
        )
        .animate_object(
            "hero_crown",
            "rotation",
            [
                KeyframeSpec(time=0.55, value=(0.0, 0.0, 0.0)),
                KeyframeSpec(time=1.35, value=(0.0, 0.0, 24.0), easing="ease_in_out_sine"),
                KeyframeSpec(time=2.25, value=(0.0, 0.0, 0.0), easing="ease_out_back"),
            ],
            modifiers=[OverlapDelayModifierSpec(delay=0.14)],
        )
        .animate_object(
            "energy_swirl",
            "rotation",
            [
                KeyframeSpec(time=0.0, value=(0.0, 0.0, 0.0)),
                KeyframeSpec(time=5.0, value=(0.0, 360.0, 0.0), easing="linear"),
            ],
        )
        .animate_object(
            "star_right",
            "position",
            [KeyframeSpec(time=0.0, value=(3.6, 2.35, 0.5))],
            modifiers=[
                OscillationModifierSpec(axis=(0.0, 1.0, 0.0), amplitude=0.35, frequency=0.8)
            ],
        )
        # Camera choreography & 2-shot sequence
        .orbit_camera(
            "cam_wide",
            center=(0.0, 1.2, 0.0),
            radius=8.4,
            start_angle_deg=-18.0,
            end_angle_deg=18.0,
            height_start=3.4,
            height_end=3.8,
            start_time=0.0,
            end_time=2.6,
        )
        .dolly_camera(
            "cam_hero",
            start_pos=(5.2, 2.7, 5.2),
            end_pos=(4.0, 2.2, 3.8),
            start_target=(2.1, 1.35, 0.0),
            end_target=(2.1, 1.45, 0.0),
            start_time=2.5,
            end_time=5.0,
            fov_start=42.0,
            fov_end=36.0,
        )
        .add_shot(
            "shot_establishing",
            camera_id="cam_wide",
            start_time=0.0,
            end_time=2.6,
            transition="fade_black",
            transition_duration=0.25,
        )
        .add_shot(
            "shot_hero_closeup",
            camera_id="cam_hero",
            start_time=2.6,
            end_time=5.0,
            transition="fade_black",
            transition_duration=0.30,
        )
        # Stylized line-art, post-processing, and foreground 2D cinematic HUD
        .set_line_art(
            enabled=True,
            color=(0.05, 0.06, 0.10, 1.0),
            thickness=1.8,
            depth_threshold=0.05,
            normal_threshold=0.40,
        )
        .set_post_process(
            enabled=True,
            exposure=1.03,
            contrast=1.06,
            saturation=1.08,
            vignette_strength=0.22,
            bloom_strength=0.28,
            bloom_threshold=0.76,
        )
        .add_2d_layer(
            "fg_hud",
            placement="foreground",
            elements=[
                Rect2DElement(
                    x=0.0, y=0.0, width=1.0, height=0.08, fill_color=(0.04, 0.05, 0.08, 0.92)
                ),
                Rect2DElement(
                    x=0.0, y=0.92, width=1.0, height=0.08, fill_color=(0.04, 0.05, 0.08, 0.92)
                ),
                Line2DElement(
                    points=[(0.03, 0.13), (0.03, 0.105), (0.075, 0.105)],
                    color=(0.40, 0.97, 1.0, 0.85),
                    stroke_width=0.0035,
                ),
                Line2DElement(
                    points=[(0.97, 0.87), (0.97, 0.895), (0.925, 0.895)],
                    color=(0.40, 0.97, 1.0, 0.85),
                    stroke_width=0.0035,
                ),
                Text2DElement(
                    text="HYBRID CINEMATIC ENGINE // 1080P SHORT",
                    x=0.035,
                    y=0.054,
                    font_size=0.030,
                    color=(0.95, 0.97, 1.0, 1.0),
                    align="left",
                ),
                Text2DElement(
                    text="HEADLESS WGPU + PYCAIRO + FFMPEG",
                    x=0.965,
                    y=0.970,
                    font_size=0.026,
                    color=(0.40, 0.97, 1.0, 0.95),
                    align="right",
                ),
            ],
        )
    )

    builder.save(scene_file)
    renderer = HeadlessRenderer(backend="auto")

    # 1. Generate 6-frame labeled Contact Sheet for AI Agent visual verification
    sheet = render_contact_sheet(
        builder.scene,
        count=6,
        start_time=0.35,
        end_time=4.65,
        tile_width=360,
        tile_height=202,
        cols=3,
        samples=4,
        renderer=renderer,
    )
    save_png(sheet.image, sheet_png)

    # 2. Benchmark & export full 5-second 1920x1080 @ 30fps (150 frames) MP4 video!
    video = export_video(
        builder.scene,
        out_mp4,
        fps=30,
        width=1920,
        height=1080,
        crf=18,
        preset="fast",
        samples=4,
        shadow_map_size=1024,
        renderer=renderer,
    )
    print(
        json.dumps(
            {
                "scene": str(scene_file),
                "contact_sheet": {"output": str(sheet_png), **sheet.to_metadata_dict()},
                "video_benchmark_1080p_5s": video.to_metadata_dict(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
