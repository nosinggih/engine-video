"""Hybrid AI-Painted Assets + HCE 3D/2D Deterministic Animation Showcase.

Combines:
- AI-painted sunny morning sky & distant misty hills (`Image2DElement` background layer)
- AI-painted rustic dirt path texture mapped onto 3D ground receiving real 3D shadows
- 30+ AI-painted alpha-cutout wildflower/fern clumps as depth-tested 3D billboard sprites
- Fully rigged, deterministically animated 3D vintage red tricycle riding over a bumpy road,
  lifting its right side cleanly off the rock mound, and landing with spring-damper follow-through!
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from hce.api import SceneBuilder, create_scene
from hce.export import export_video, save_png
from hce.renderer import HeadlessRenderer, RenderConfig, render_contact_sheet
from hce.scene import (
    Image2DElement,
    KeyframeSpec,
    OscillationModifierSpec,
    OverlapDelayModifierSpec,
    SpringFollowThroughModifierSpec,
)


def _add_wheel(
    builder: SceneBuilder,
    prefix: str,
    *,
    parent_id: str,
    center: tuple[float, float, float],
    radius: float,
    tire_width: float,
    tire_mat: str,
    rim_mat: str,
    hub_mat: str,
) -> None:
    root_id = f"{prefix}_root"
    builder.add_group(root_id, parent_id=parent_id, position=center)
    builder.add_cylinder(
        f"{prefix}_tire",
        radius_top=radius,
        radius_bottom=radius,
        height=tire_width,
        segments=24,
        parent_id=root_id,
        rotation=(90.0, 0.0, 0.0),
        material_id=tire_mat,
    )
    builder.add_cylinder(
        f"{prefix}_rim",
        radius_top=radius * 0.68,
        radius_bottom=radius * 0.68,
        height=tire_width * 1.06,
        segments=20,
        parent_id=root_id,
        rotation=(90.0, 0.0, 0.0),
        material_id=rim_mat,
    )
    builder.add_cylinder(
        f"{prefix}_hub",
        radius_top=radius * 0.22,
        radius_bottom=radius * 0.22,
        height=tire_width * 1.22,
        segments=14,
        parent_id=root_id,
        rotation=(90.0, 0.0, 0.0),
        material_id=hub_mat,
    )
    spoke_len = radius * 1.28
    for idx, angle_z in enumerate((0.0, 60.0, 120.0)):
        builder.add_cube(
            f"{prefix}_spoke_{idx}",
            width=spoke_len,
            height=0.022,
            depth=tire_width * 1.12,
            parent_id=root_id,
            rotation=(0.0, 0.0, angle_z),
            material_id=hub_mat,
        )


def build_hybrid_scene(assets_dir: Path) -> SceneBuilder:
    backdrop_path = str((assets_dir / "morning_backdrop.png").resolve())
    dirt_tex_path = str((assets_dir / "dirt_path_tex.png").resolve())
    foliage_path = str((assets_dir / "foliage_clump.png").resolve())
    foliage_flip_path = str((assets_dir / "foliage_clump_flip.png").resolve())

    builder = (
        create_scene(
            "tricycle_hybrid_morning",
            description="Hybrid AI-painted meadow + HCE deterministic 3D tricycle animation",
            fps=30,
            duration=5.0,
            resolution=(1280, 720),
        )
        # Harmonized sunlit morning materials
        .add_material(
            "meadow_base",
            style="gradient",
            base_color=(0.30, 0.50, 0.20, 1.0),
            secondary_color=(0.50, 0.70, 0.28, 1.0),
        )
        .add_material(
            "dirt_textured",
            style="toon",
            base_color=(1.0, 0.98, 0.94, 1.0),
            toon_steps=4,
            texture_path=dirt_tex_path,
        )
        .add_material("dirt_bump", style="toon", base_color=(0.64, 0.48, 0.31, 1.0), toon_steps=3)
        .add_material("rock_warm", style="toon", base_color=(0.58, 0.54, 0.48, 1.0), toon_steps=3)
        .add_material(
            "foliage_a",
            style="flat",
            base_color=(1.0, 1.0, 0.98, 1.0),
            texture_path=foliage_path,
        )
        .add_material(
            "foliage_b",
            style="flat",
            base_color=(0.98, 1.0, 0.95, 1.0),
            texture_path=foliage_flip_path,
        )
        # Vintage crimson tricycle materials harmonized to golden morning sunlight
        .add_material(
            "frame_red",
            style="toon",
            base_color=(0.86, 0.18, 0.16, 1.0),
            secondary_color=(1.0, 0.88, 0.68, 1.0),
            toon_steps=4,
        )
        .add_material("cream_rim", style="toon", base_color=(0.95, 0.92, 0.84, 1.0), toon_steps=3)
        .add_material("chrome_silver", style="toon", base_color=(0.88, 0.90, 0.93, 1.0), toon_steps=4)
        .add_material("rubber_dark", style="toon", base_color=(0.18, 0.18, 0.20, 1.0), toon_steps=3)
        .add_material("leather_brown", style="toon", base_color=(0.58, 0.34, 0.18, 1.0), toon_steps=4)
        .add_material("basket_wood", style="toon", base_color=(0.82, 0.60, 0.34, 1.0), toon_steps=3)
        .add_material("accent_gold", style="toon", base_color=(0.98, 0.82, 0.30, 1.0), toon_steps=3)
        .add_material("ball_sky", style="toon", base_color=(0.24, 0.72, 0.96, 1.0), toon_steps=3)
        # Rear 3/4 chase camera (slightly lower & warmer hero angle matching painted horizon!)
        .add_camera(
            "cam_chase",
            projection="perspective",
            position=(-7.1, 1.48, 0.88),
            target=(-2.2, 0.72, -0.05),
            fov_deg=40.0,
        )
        # Warm golden morning sunlight from upper-right (matching the painted backdrop sun!)
        .add_light(
            "morning_sun",
            light_type="directional",
            color=(1.0, 0.94, 0.80, 1.0),
            intensity=1.22,
            direction=(-0.55, -0.78, -0.52),
            cast_shadows=True,
        )
        .add_light(
            "morning_sky_fill",
            light_type="ambient",
            color=(0.74, 0.86, 1.0, 1.0),
            intensity=0.56,
        )
        # LAYER 0: AI-Painted Sunny Morning Sky & Distant Misty Green Hills Backdrop
        .add_2d_layer(
            "ai_painted_morning_sky",
            placement="background",
            elements=[
                Image2DElement(
                    path=backdrop_path,
                    x=0.0,
                    y=-0.38,
                    width=1.0,
                    height=1.02,
                    opacity=1.0,
                )
            ],
        )
        # LAYER 1: 3D Meadow Floor (blends naturally into distant painted green hills!)
        .add_plane(
            "meadow_floor",
            width=28.0,
            depth=36.0,
            position=(5.5, 0.0, 0.0),
            material_id="meadow_base",
            outline_enabled=False,
        )
    )

    # Tiled AI-painted rustic dirt path segments (crisp wheel tracks & pebbles, zero stretching!)
    for idx in range(9):
        seg_x = -6.5 + idx * 2.8
        builder.add_plane(
            f"dirt_seg_{idx}",
            width=2.82,
            depth=2.55,
            position=(seg_x, 0.015, 0.0),
            material_id="dirt_textured",
            outline_enabled=False,
        )

    # Textured rough bump & rocks in the right wheel track (x = 0.85..1.45, z = +0.58)
    builder.add_sphere(
        "bump_mound",
        radius=0.50,
        segments=12,
        rings=8,
        flat_shaded=True,
        position=(0.88, 0.01, 0.62),
        scale=(1.40, 0.38, 0.95),
        material_id="dirt_bump",
    )
    builder.add_sphere(
        "bump_rock_hero",
        radius=0.27,
        segments=8,
        rings=6,
        flat_shaded=True,
        position=(0.94, 0.13, 0.58),
        rotation=(12.0, 25.0, -8.0),
        scale=(1.35, 0.80, 1.05),
        material_id="rock_warm",
    )
    builder.add_sphere(
        "bump_rock_2",
        radius=0.20,
        segments=7,
        rings=5,
        flat_shaded=True,
        position=(1.42, 0.10, 0.72),
        rotation=(-10.0, 40.0, 15.0),
        scale=(1.2, 0.72, 0.9),
        material_id="rock_warm",
    )

    # LAYER 2: Multi-Depth AI-Painted Wildflower & Fern 3D Billboard Sprites!
    # Scaled to lush meadow waist/wheel height so distant painted hills & trees shine behind!
    foliage_placements = [
        # Near-edge lush border along LEFT side of dirt road (z < -1.25)
        (-4.5, -1.65, 1.45, 0.92, "foliage_a"),
        (-3.0, -1.48, 1.35, 0.85, "foliage_b"),
        (-1.4, -1.58, 1.55, 0.98, "foliage_a"),
        (0.2, -1.50, 1.40, 0.88, "foliage_b"),
        (1.8, -1.62, 1.60, 1.02, "foliage_a"),
        (3.5, -1.52, 1.45, 0.90, "foliage_b"),
        (5.2, -1.60, 1.55, 0.96, "foliage_a"),
        (7.0, -1.54, 1.50, 0.94, "foliage_b"),
        (9.0, -1.62, 1.65, 1.05, "foliage_a"),
        (11.2, -1.58, 1.60, 1.00, "foliage_b"),
        # Near-edge lush border along RIGHT side of dirt road (z > +1.25)
        (-4.2, 1.64, 1.45, 0.90, "foliage_b"),
        (-2.5, 1.54, 1.38, 0.86, "foliage_a"),
        (-0.8, 1.62, 1.50, 0.94, "foliage_b"),
        (0.9, 1.60, 1.48, 0.92, "foliage_a"),
        (2.6, 1.58, 1.58, 0.98, "foliage_b"),
        (4.3, 1.64, 1.44, 0.90, "foliage_a"),
        (6.1, 1.56, 1.55, 0.95, "foliage_b"),
        (8.0, 1.62, 1.62, 1.02, "foliage_a"),
        (10.0, 1.60, 1.58, 0.98, "foliage_b"),
        (12.2, 1.64, 1.68, 1.04, "foliage_a"),
        # Mid-field lush wildflower banks (z = ±2.9 .. ±4.4)
        (-3.5, -3.0, 2.0, 1.15, "foliage_b"),
        (-0.5, -3.2, 2.2, 1.22, "foliage_a"),
        (2.5, -2.9, 2.1, 1.18, "foliage_b"),
        (5.8, -3.1, 2.2, 1.25, "foliage_a"),
        (9.2, -3.3, 2.3, 1.28, "foliage_b"),
        (12.8, -3.0, 2.4, 1.32, "foliage_a"),
        (-2.8, 2.9, 2.0, 1.15, "foliage_a"),
        (0.4, 3.1, 2.2, 1.22, "foliage_b"),
        (3.6, 3.0, 2.1, 1.18, "foliage_a"),
        (7.0, 3.2, 2.2, 1.25, "foliage_b"),
        (10.5, 3.1, 2.3, 1.28, "foliage_a"),
        (13.8, 3.3, 2.4, 1.32, "foliage_b"),
    ]
    for idx, (fx, fz, fw, fh, fmat) in enumerate(foliage_placements):
        builder.add_sprite(
            f"meadow_clump_{idx}",
            width=fw,
            height=fh,
            billboard="cylindrical",
            position=(fx, fh * 0.45, fz),
            material_id=fmat,
            outline_enabled=False,
        )

    # LAYER 3: Rigged 3D Vintage Red Tricycle (100% deterministic HCE hierarchy!)
    builder.add_group("tri_travel", position=(-3.6, 0.015, 0.0))
    builder.add_group("tri_left_pivot", parent_id="tri_travel", position=(0.0, 0.0, -0.58))
    builder.add_group("tri_body", parent_id="tri_left_pivot", position=(0.0, 0.0, 0.58))

    _add_wheel(
        builder,
        "wheel_front",
        parent_id="tri_body",
        center=(1.02, 0.50, 0.0),
        radius=0.50,
        tire_width=0.14,
        tire_mat="rubber_dark",
        rim_mat="cream_rim",
        hub_mat="chrome_silver",
    )
    _add_wheel(
        builder,
        "wheel_rear_left",
        parent_id="tri_body",
        center=(-0.82, 0.36, -0.58),
        radius=0.36,
        tire_width=0.13,
        tire_mat="rubber_dark",
        rim_mat="cream_rim",
        hub_mat="chrome_silver",
    )
    _add_wheel(
        builder,
        "wheel_rear_right",
        parent_id="tri_body",
        center=(-0.82, 0.36, 0.58),
        radius=0.36,
        tire_width=0.13,
        tire_mat="rubber_dark",
        rim_mat="cream_rim",
        hub_mat="chrome_silver",
    )

    # Pedals attached to front wheel root
    builder.add_stroke_3d(
        "crank_right",
        [(0.0, 0.0, 0.14), (0.0, 0.0, 0.22), (0.14, -0.16, 0.22)],
        width=0.036,
        radial_segments=6,
        parent_id="wheel_front_root",
        material_id="chrome_silver",
    )
    builder.add_cube(
        "pedal_right",
        width=0.14,
        height=0.045,
        depth=0.16,
        parent_id="wheel_front_root",
        position=(0.14, -0.16, 0.30),
        material_id="cream_rim",
    )
    builder.add_stroke_3d(
        "crank_left",
        [(0.0, 0.0, -0.14), (0.0, 0.0, -0.22), (-0.14, 0.16, -0.22)],
        width=0.036,
        radial_segments=6,
        parent_id="wheel_front_root",
        material_id="chrome_silver",
    )
    builder.add_cube(
        "pedal_left",
        width=0.14,
        height=0.045,
        depth=0.16,
        parent_id="wheel_front_root",
        position=(-0.14, 0.16, -0.30),
        material_id="cream_rim",
    )

    # Vintage rear step plate, red fenders over rear wheels, wooden basket & blue ball
    builder.add_cylinder(
        "rear_axle",
        radius_top=0.04,
        radius_bottom=0.04,
        height=1.28,
        segments=12,
        parent_id="tri_body",
        position=(-0.82, 0.36, 0.0),
        rotation=(90.0, 0.0, 0.0),
        material_id="chrome_silver",
    )
    for side_name, sz in (("left", -0.58), ("right", 0.58)):
        rf_pts = [
            (-0.82 + 0.42 * math.cos(math.radians(d)), 0.36 + 0.42 * math.sin(math.radians(d)), sz)
            for d in range(30, 155, 16)
        ]
        builder.add_stroke_3d(
            f"rear_fender_{side_name}",
            rf_pts,
            width=0.14,
            radial_segments=8,
            parent_id="tri_body",
            material_id="frame_red",
        )
    builder.add_cube(
        "rear_deck",
        width=0.44,
        height=0.065,
        depth=0.90,
        parent_id="tri_body",
        position=(-0.82, 0.43, 0.0),
        material_id="frame_red",
    )
    builder.add_cube(
        "rear_basket_base",
        width=0.40,
        height=0.22,
        depth=0.68,
        parent_id="tri_body",
        position=(-0.84, 0.56, 0.0),
        material_id="basket_wood",
    )
    builder.add_sphere(
        "cargo_ball",
        radius=0.16,
        segments=14,
        rings=10,
        parent_id="tri_body",
        position=(-0.84, 0.82, 0.08),
        material_id="ball_sky",
    )

    # Curved vintage red frame
    builder.add_stroke_3d(
        "frame_backbone",
        [
            (0.75, 1.32, 0.0),
            (0.42, 1.10, 0.0),
            (0.02, 0.88, 0.0),
            (-0.42, 0.66, 0.0),
            (-0.82, 0.43, 0.0),
        ],
        width=0.105,
        radial_segments=10,
        parent_id="tri_body",
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "rear_arch",
        [
            (-0.82, 0.38, -0.46),
            (-0.74, 0.64, -0.32),
            (-0.70, 0.68, 0.0),
            (-0.74, 0.64, 0.32),
            (-0.82, 0.38, 0.46),
        ],
        width=0.075,
        radial_segments=8,
        parent_id="tri_body",
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "fork_left",
        [(1.02, 0.50, -0.11), (0.94, 0.88, -0.11), (0.85, 1.06, -0.05), (0.72, 1.44, 0.0)],
        width=0.072,
        radial_segments=8,
        parent_id="tri_body",
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "fork_right",
        [(1.02, 0.50, 0.11), (0.94, 0.88, 0.11), (0.85, 1.06, 0.05), (0.72, 1.44, 0.0)],
        width=0.072,
        radial_segments=8,
        parent_id="tri_body",
        material_id="frame_red",
    )
    fender_pts = [
        (1.02 + 0.56 * math.cos(math.radians(d)), 0.50 + 0.56 * math.sin(math.radians(d)), 0.0)
        for d in range(50, 145, 12)
    ]
    builder.add_stroke_3d(
        "front_fender",
        fender_pts,
        width=0.14,
        radial_segments=8,
        parent_id="tri_body",
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "steering_stem",
        [(0.72, 1.40, 0.0), (0.65, 1.62, 0.0)],
        width=0.068,
        radial_segments=8,
        parent_id="tri_body",
        material_id="chrome_silver",
    )
    builder.add_stroke_3d(
        "handlebars",
        [
            (0.48, 1.68, -0.56),
            (0.60, 1.65, -0.30),
            (0.65, 1.62, 0.0),
            (0.60, 1.65, 0.30),
            (0.48, 1.68, 0.56),
        ],
        width=0.052,
        radial_segments=8,
        parent_id="tri_body",
        material_id="chrome_silver",
    )
    builder.add_stroke_3d(
        "grip_left",
        [(0.50, 1.67, -0.44), (0.46, 1.68, -0.62)],
        width=0.082,
        radial_segments=8,
        parent_id="tri_body",
        material_id="cream_rim",
    )
    builder.add_stroke_3d(
        "grip_right",
        [(0.50, 1.67, 0.44), (0.46, 1.68, 0.62)],
        width=0.082,
        radial_segments=8,
        parent_id="tri_body",
        material_id="cream_rim",
    )
    builder.add_cylinder(
        "headlight_body",
        radius_top=0.09,
        radius_bottom=0.07,
        height=0.14,
        segments=14,
        parent_id="tri_body",
        position=(0.82, 1.42, 0.0),
        rotation=(0.0, 0.0, -90.0),
        material_id="accent_gold",
    )
    builder.add_stroke_3d(
        "seat_post",
        [(-0.22, 0.74, 0.0), (-0.30, 1.18, 0.0)],
        width=0.064,
        radial_segments=8,
        parent_id="tri_body",
        material_id="chrome_silver",
    )
    builder.add_sphere(
        "saddle_cushion",
        radius=0.22,
        segments=16,
        rings=12,
        parent_id="tri_body",
        position=(-0.32, 1.22, 0.0),
        scale=(1.45, 0.42, 1.08),
        material_id="leather_brown",
    )

    # --- DETERMINISTIC ANIMATION (5.0 seconds) ---
    builder.animate_object(
        "tri_travel",
        "position",
        [
            KeyframeSpec(time=0.0, value=(-3.6, 0.015, 0.0)),
            KeyframeSpec(time=2.0, value=(0.0, 0.015, 0.0), easing="linear"),
            KeyframeSpec(time=2.65, value=(1.05, 0.08, 0.0), easing="ease_out_sine"),
            KeyframeSpec(time=3.25, value=(2.15, 0.015, 0.0), easing="ease_in_sine"),
            KeyframeSpec(time=5.0, value=(5.4, 0.015, 0.0), easing="linear"),
        ],
    )
    builder.animate_object(
        "tri_body",
        "position",
        [KeyframeSpec(time=0.0, value=(0.0, 0.0, 0.58))],
        modifiers=[OscillationModifierSpec(axis=(0.0, 1.0, 0.0), amplitude=0.014, frequency=4.5)],
    )
    # Right side lifts cleanly ~27 deg over the rock bump, then lands with spring bounce!
    builder.animate_object(
        "tri_left_pivot",
        "rotation",
        [
            KeyframeSpec(time=0.0, value=(0.0, 0.0, 0.0)),
            KeyframeSpec(time=1.3, value=(1.5, 0.0, 0.0), easing="ease_in_out_sine"),
            KeyframeSpec(time=1.85, value=(-2.5, 0.0, 0.0), easing="ease_in_out_sine"),
            KeyframeSpec(time=2.05, value=(3.5, 0.0, 0.0), easing="ease_in_quad"),
            KeyframeSpec(time=2.55, value=(-27.0, 0.0, 0.0), easing="ease_out_cubic"),
            KeyframeSpec(time=2.85, value=(-24.0, 0.0, 0.0), easing="ease_in_out_sine"),
            KeyframeSpec(time=3.30, value=(0.0, 0.0, 0.0), easing="ease_in_quad"),
            KeyframeSpec(time=5.0, value=(0.0, 0.0, 0.0), easing="linear"),
        ],
        modifiers=[SpringFollowThroughModifierSpec(stiffness=15.0, damping_ratio=0.45)],
    )
    builder.animate_object(
        "cargo_ball",
        "position",
        [
            KeyframeSpec(time=0.0, value=(-0.84, 0.82, 0.08)),
            KeyframeSpec(time=2.20, value=(-0.84, 0.82, 0.08)),
            KeyframeSpec(
                time=3.20,
                value=(-0.84, 0.82, 0.08),
                interpolation="arc",
                arc_height=0.55,
                easing="ease_in_out_sine",
            ),
            KeyframeSpec(time=5.0, value=(-0.84, 0.82, 0.08)),
        ],
        modifiers=[
            OverlapDelayModifierSpec(delay=0.10),
            SpringFollowThroughModifierSpec(stiffness=18.0, damping_ratio=0.42),
        ],
    )
    builder.animate_object(
        "wheel_front_root",
        "rotation",
        [
            KeyframeSpec(time=0.0, value=(0.0, 0.0, 0.0)),
            KeyframeSpec(time=5.0, value=(0.0, 0.0, -1030.0), easing="linear"),
        ],
    )
    for rear_w in ("wheel_rear_left_root", "wheel_rear_right_root"):
        builder.animate_object(
            rear_w,
            "rotation",
            [
                KeyframeSpec(time=0.0, value=(0.0, 0.0, 0.0)),
                KeyframeSpec(time=5.0, value=(0.0, 0.0, -1430.0), easing="linear"),
            ],
        )
    builder.animate_camera(
        "cam_chase",
        "position",
        [
            KeyframeSpec(time=0.0, value=(-7.1, 1.48, 0.88)),
            KeyframeSpec(time=2.0, value=(-3.5, 1.46, 0.90), easing="linear"),
            KeyframeSpec(time=2.75, value=(-2.45, 1.58, 1.02), easing="ease_in_out_sine"),
            KeyframeSpec(time=3.45, value=(-1.35, 1.44, 0.88), easing="ease_out_cubic"),
            KeyframeSpec(time=5.0, value=(1.8, 1.48, 0.85), easing="linear"),
        ],
    )
    builder.animate_camera(
        "cam_chase",
        "target",
        [
            KeyframeSpec(time=0.0, value=(-2.2, 0.72, -0.05)),
            KeyframeSpec(time=2.0, value=(1.2, 0.70, 0.0), easing="linear"),
            KeyframeSpec(time=2.75, value=(2.1, 0.82, 0.02), easing="ease_in_out_sine"),
            KeyframeSpec(time=3.45, value=(3.2, 0.70, -0.02), easing="ease_out_cubic"),
            KeyframeSpec(time=5.0, value=(6.5, 0.72, -0.05), easing="linear"),
        ],
    )

    # Soft painterly sepia ink outlines + warm golden morning post-processing
    builder.set_line_art(
        enabled=True,
        color=(0.14, 0.10, 0.08, 0.68),
        thickness=1.1,
        depth_threshold=0.05,
        normal_threshold=0.48,
    ).set_post_process(
        enabled=True,
        exposure=1.02,
        contrast=1.05,
        saturation=1.06,
        tint=(1.02, 1.00, 0.96),
        vignette_strength=0.14,
        bloom_strength=0.22,
        bloom_threshold=0.76,
    )
    return builder


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview-only", action="store_true")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    assets_dir = repo_root / "examples" / "assets" / "hybrid_meadow"
    scene_file = repo_root / "examples" / "tricycle_hybrid_morning.yaml"
    hero_png = repo_root / "renders" / "tricycle_hybrid_morning_still.png"
    sheet_png = repo_root / "renders" / "tricycle_hybrid_contact_sheet.png"
    out_mp4 = repo_root / "renders" / "tricycle_hybrid_morning.mp4"

    builder = build_hybrid_scene(assets_dir)
    builder.save(scene_file)
    renderer = HeadlessRenderer(backend="auto")

    # 1. Hero 720p still frame (t=0.8s)
    still = renderer.render(
        builder.scene,
        RenderConfig(width=1280, height=720, samples=4, shadows=True, shadow_map_size=2048, time=0.8),
    )
    save_png(still.image, hero_png)

    # 2. 6-frame Contact Sheet
    sheet = render_contact_sheet(
        builder.scene,
        count=6,
        start_time=0.4,
        end_time=4.5,
        tile_width=360,
        tile_height=202,
        cols=3,
        samples=4,
        renderer=renderer,
    )
    save_png(sheet.image, sheet_png)

    output: dict[str, object] = {
        "scene": str(scene_file),
        "still": {"output": str(hero_png), "render_ms": round(still.render_ms, 2)},
        "contact_sheet": {"output": str(sheet_png), "render_ms": round(sheet.render_ms, 2)},
    }

    if not args.preview_only:
        video = export_video(
            builder.scene,
            out_mp4,
            fps=args.fps,
            width=args.width,
            height=args.height,
            crf=18,
            preset="fast",
            samples=4,
            shadow_map_size=1024,
            renderer=renderer,
        )
        output["video"] = video.to_metadata_dict()

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
