"""5-second rear-chase animation: tricycle rides over a rough bumpy road, lifts one side, and recovers."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from hce.api import SceneBuilder, create_scene
from hce.export import export_video, save_png
from hce.renderer import HeadlessRenderer, render_contact_sheet
from hce.scene import (
    Circle2DElement,
    KeyframeSpec,
    OscillationModifierSpec,
    OverlapDelayModifierSpec,
    Rect2DElement,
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
    """Build a multi-part bicycle wheel parented to `parent_id` so it spins cleanly around Z."""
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
            height=0.025,
            depth=tire_width * 1.12,
            parent_id=root_id,
            rotation=(0.0, 0.0, angle_z),
            material_id=hub_mat,
        )


def _add_grass_tuft(
    builder: SceneBuilder, tuft_id: str, *, x: float, z: float, scale: float, mat_id: str
) -> None:
    builder.add_group(tuft_id, position=(x, 0.0, z))
    for i, (bx, bz, h, rx, ry, rz) in enumerate(
        [
            (0.0, 0.0, 0.28 * scale, 10.0, 0.0, -14.0),
            (0.05 * scale, 0.03 * scale, 0.34 * scale, -8.0, 35.0, 16.0),
            (-0.05 * scale, -0.02 * scale, 0.25 * scale, 12.0, -40.0, 10.0),
        ]
    ):
        builder.add_cone(
            f"{tuft_id}_b{i}",
            radius=0.045 * scale,
            height=h,
            segments=5,
            flat_shaded=True,
            parent_id=tuft_id,
            position=(bx, h * 0.45, bz),
            rotation=(rx, ry, rz),
            material_id=mat_id,
        )


def build_scene() -> SceneBuilder:
    builder = (
        create_scene(
            "tricycle_bumpy_road",
            description="5s rear-chase shot: tricycle hits rough bumpy road, lifts right side, lands",
            fps=30,
            duration=5.0,
            resolution=(1280, 720),
        )
        # Materials
        .add_material(
            "grass_main",
            style="gradient",
            base_color=(0.24, 0.64, 0.22, 1.0),
            secondary_color=(0.45, 0.82, 0.28, 1.0),
        )
        .add_material("grass_tuft_light", style="toon", base_color=(0.42, 0.80, 0.26, 1.0), toon_steps=2)
        .add_material("grass_tuft_dark", style="toon", base_color=(0.22, 0.58, 0.20, 1.0), toon_steps=2)
        .add_material("dirt_road", style="toon", base_color=(0.72, 0.56, 0.36, 1.0), toon_steps=2)
        .add_material("dirt_rough", style="toon", base_color=(0.56, 0.42, 0.27, 1.0), toon_steps=2)
        .add_material("rock_gray", style="toon", base_color=(0.54, 0.53, 0.50, 1.0), toon_steps=3)
        .add_material("pothole_dark", style="flat", base_color=(0.35, 0.26, 0.17, 1.0))
        .add_material(
            "frame_red",
            style="toon",
            base_color=(0.94, 0.18, 0.20, 1.0),
            secondary_color=(1.0, 0.72, 0.62, 1.0),
            toon_steps=3,
        )
        .add_material("chrome_silver", style="toon", base_color=(0.90, 0.93, 0.97, 1.0), toon_steps=3)
        .add_material("rubber_dark", style="toon", base_color=(0.15, 0.16, 0.20, 1.0), toon_steps=2)
        .add_material("seat_brown", style="toon", base_color=(0.42, 0.24, 0.14, 1.0), toon_steps=3)
        .add_material("accent_yellow", style="toon", base_color=(0.99, 0.82, 0.22, 1.0), toon_steps=3)
        .add_material("basket_wood", style="toon", base_color=(0.86, 0.66, 0.36, 1.0), toon_steps=3)
        .add_material("ball_blue", style="toon", base_color=(0.20, 0.72, 0.98, 1.0), toon_steps=3)
        # Rear chase camera (slightly offset right-rear so both rear wheels & road ahead are clear)
        .add_camera(
            "cam_chase",
            projection="perspective",
            position=(-7.4, 1.65, 0.65),
            target=(-2.6, 0.70, 0.0),
            fov_deg=42.0,
        )
        # Sunny daylight
        .add_light(
            "sun_day",
            light_type="directional",
            color=(1.0, 0.98, 0.90, 1.0),
            intensity=1.25,
            direction=(-0.45, -1.0, -0.50),
            cast_shadows=True,
        )
        .add_light("sky_fill", light_type="ambient", color=(0.68, 0.85, 1.0, 1.0), intensity=0.52)
        # Bright blue sky with smooth 16-strip gradient, sun & fluffy clouds
        .add_2d_layer(
            "bright_blue_sky",
            placement="background",
            elements=[
                *[
                    Rect2DElement(
                        x=0.0,
                        y=i / 24.0,
                        width=1.0,
                        height=(1.0 / 24.0) + 0.005,
                        fill_color=(
                            0.18 + 0.48 * (i / 15.0),
                            0.55 + 0.33 * (i / 15.0),
                            0.96 + 0.04 * (i / 15.0),
                            1.0,
                        ),
                    )
                    for i in range(16)
                ],
                Circle2DElement(cx=0.82, cy=0.17, radius=0.12, fill_color=(1.0, 0.96, 0.68, 0.22)),
                Circle2DElement(cx=0.82, cy=0.17, radius=0.082, fill_color=(1.0, 0.95, 0.58, 0.42)),
                Circle2DElement(cx=0.82, cy=0.17, radius=0.052, fill_color=(1.0, 0.97, 0.72, 1.0)),
                Circle2DElement(cx=0.22, cy=0.19, radius=0.055, fill_color=(1.0, 1.0, 1.0, 0.95)),
                Circle2DElement(cx=0.28, cy=0.155, radius=0.072, fill_color=(1.0, 1.0, 1.0, 0.97)),
                Circle2DElement(cx=0.34, cy=0.185, radius=0.056, fill_color=(1.0, 1.0, 1.0, 0.95)),
                Rect2DElement(
                    x=0.20,
                    y=0.185,
                    width=0.16,
                    height=0.052,
                    corner_radius=0.025,
                    fill_color=(1.0, 1.0, 1.0, 0.96),
                ),
                Circle2DElement(cx=0.58, cy=0.26, radius=0.044, fill_color=(1.0, 1.0, 1.0, 0.90)),
                Circle2DElement(cx=0.63, cy=0.235, radius=0.056, fill_color=(1.0, 1.0, 1.0, 0.93)),
                Circle2DElement(cx=0.68, cy=0.26, radius=0.042, fill_color=(1.0, 1.0, 1.0, 0.90)),
                Rect2DElement(
                    x=0.565,
                    y=0.255,
                    width=0.13,
                    height=0.044,
                    corner_radius=0.02,
                    fill_color=(1.0, 1.0, 1.0, 0.92),
                ),
            ],
        )
        # Meadow ground + distant rolling hills ahead along +X
        .add_plane("grass_ground", width=60.0, depth=60.0, position=(4.0, 0.0, 0.0), material_id="grass_main")
        .add_procedural_wave(
            "ahead_hills",
            width=18.0,
            depth=46.0,
            subdivisions_x=10,
            subdivisions_z=26,
            amplitude=0.75,
            frequency=0.32,
            position=(18.5, 0.55, 0.0),
            material_id="grass_main",
        )
        # Dirt road strip along X axis vanishing cleanly into the distant rolling hill
        .add_plane("dirt_path", width=26.0, depth=2.5, position=(2.0, 0.015, 0.0), material_id="dirt_road")
    )

    # --- ROUGH BUMPY ROAD SECTION ("jalan jelek") around x = -0.2 .. +2.6 ---
    # Dark uneven dirt patches & potholes
    for idx, (px, pz, pw, pd) in enumerate(
        [
            (-0.6, -0.35, 1.1, 0.65),
            (0.4, 0.45, 1.5, 0.95),
            (1.6, 0.55, 1.4, 0.85),
            (2.2, -0.45, 1.2, 0.70),
        ]
    ):
        builder.add_cylinder(
            f"pothole_{idx}",
            radius_top=pw * 0.45,
            radius_bottom=pw * 0.5,
            height=0.03,
            segments=10,
            flat_shaded=True,
            position=(px, 0.022, pz),
            scale=(1.0, 1.0, pd / pw),
            material_id="pothole_dark",
        )

    # Prominent bumpy dirt ridge + chunky rocks right under the RIGHT wheel track (z ≈ +0.58)
    # Tricycle rear axle is at local x = -0.82; when tri_travel.x ≈ 1.45 (t ≈ 2.2s),
    # rear-right wheel rolls directly over x ≈ 0.63..1.45, z = +0.58!
    builder.add_sphere(
        "bump_mound_main",
        radius=0.52,
        segments=10,
        rings=7,
        flat_shaded=True,
        position=(0.85, 0.02, 0.62),
        scale=(1.45, 0.42, 0.95),
        material_id="dirt_rough",
    )
    builder.add_sphere(
        "bump_rock_hero",
        radius=0.28,
        segments=7,
        rings=5,
        flat_shaded=True,
        position=(0.92, 0.14, 0.58),
        rotation=(12.0, 25.0, -8.0),
        scale=(1.35, 0.82, 1.05),
        material_id="rock_gray",
    )
    builder.add_sphere(
        "bump_rock_2",
        radius=0.22,
        segments=7,
        rings=5,
        flat_shaded=True,
        position=(1.42, 0.11, 0.72),
        rotation=(-10.0, 40.0, 15.0),
        scale=(1.2, 0.75, 0.9),
        material_id="rock_gray",
    )
    builder.add_sphere(
        "bump_rock_3",
        radius=0.16,
        segments=6,
        rings=5,
        flat_shaded=True,
        position=(0.35, 0.08, 0.82),
        scale=(1.1, 0.65, 0.9),
        material_id="rock_gray",
    )
    builder.add_sphere(
        "bump_rock_left",
        radius=0.14,
        segments=6,
        rings=5,
        flat_shaded=True,
        position=(1.85, 0.06, -0.85),
        scale=(1.2, 0.55, 0.9),
        material_id="rock_gray",
    )
    # Scattered small pebbles along the rough patch
    for idx, (rx, rz, rr) in enumerate(
        [
            (-0.1, 0.48, 0.08),
            (0.60, 0.25, 0.09),
            (1.18, 0.40, 0.10),
            (1.70, 0.35, 0.08),
            (2.15, 0.65, 0.09),
        ]
    ):
        builder.add_sphere(
            f"pebble_{idx}",
            radius=rr,
            segments=6,
            rings=4,
            flat_shaded=True,
            position=(rx, rr * 0.55, rz),
            material_id="rock_gray",
        )

    # Grass tufts lining both sides of the dirt road
    for idx, (gx, gz, sc, mat) in enumerate(
        [
            (-3.2, -1.6, 1.1, "grass_tuft_light"),
            (-2.6, 1.65, 1.2, "grass_tuft_dark"),
            (-1.0, -1.7, 1.0, "grass_tuft_dark"),
            (-0.4, 1.75, 1.15, "grass_tuft_light"),
            (1.2, -1.65, 1.25, "grass_tuft_light"),
            (2.0, 1.7, 1.1, "grass_tuft_dark"),
            (3.4, -1.6, 1.2, "grass_tuft_dark"),
            (4.2, 1.65, 1.15, "grass_tuft_light"),
            (5.8, -1.7, 1.2, "grass_tuft_light"),
            (6.4, 1.6, 1.05, "grass_tuft_dark"),
            (8.2, -1.65, 1.3, "grass_tuft_dark"),
            (8.8, 1.7, 1.2, "grass_tuft_light"),
        ]
    ):
        _add_grass_tuft(builder, f"tuft_{idx}", x=gx, z=gz, scale=sc, mat_id=mat)

    # --- RIGGED TRICYCLE HIERARCHY ---
    # tri_travel -> tri_left_pivot (at z=-0.58 on ground!) -> tri_body (back to z=0)
    builder.add_group("tri_travel", position=(-3.6, 0.015, 0.0))
    builder.add_group("tri_left_pivot", parent_id="tri_travel", position=(0.0, 0.0, -0.58))
    builder.add_group("tri_body", parent_id="tri_left_pivot", position=(0.0, 0.0, 0.58))

    # 3 Wheels (children of tri_body so they tilt together AND spin cleanly around local Z!)
    _add_wheel(
        builder,
        "wheel_front",
        parent_id="tri_body",
        center=(1.02, 0.50, 0.0),
        radius=0.50,
        tire_width=0.14,
        tire_mat="rubber_dark",
        rim_mat="chrome_silver",
        hub_mat="frame_red",
    )
    _add_wheel(
        builder,
        "wheel_rear_left",
        parent_id="tri_body",
        center=(-0.82, 0.36, -0.58),
        radius=0.36,
        tire_width=0.13,
        tire_mat="rubber_dark",
        rim_mat="chrome_silver",
        hub_mat="accent_yellow",
    )
    _add_wheel(
        builder,
        "wheel_rear_right",
        parent_id="tri_body",
        center=(-0.82, 0.36, 0.58),
        radius=0.36,
        tire_width=0.13,
        tire_mat="rubber_dark",
        rim_mat="chrome_silver",
        hub_mat="accent_yellow",
    )

    # Pedals & cranks attached directly to wheel_front_root so they spin with the front wheel!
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
        material_id="rubber_dark",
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
        material_id="rubber_dark",
    )

    # Rear axle & wooden cargo basket + playful bouncing blue ball inside basket!
    builder.add_cylinder(
        "rear_axle",
        radius_top=0.042,
        radius_bottom=0.042,
        height=1.28,
        segments=12,
        parent_id="tri_body",
        position=(-0.82, 0.36, 0.0),
        rotation=(90.0, 0.0, 0.0),
        material_id="chrome_silver",
    )
    builder.add_cube(
        "rear_deck",
        width=0.44,
        height=0.07,
        depth=0.92,
        parent_id="tri_body",
        position=(-0.82, 0.44, 0.0),
        material_id="basket_wood",
    )
    builder.add_cube(
        "rear_basket_base",
        width=0.42,
        height=0.24,
        depth=0.72,
        parent_id="tri_body",
        position=(-0.84, 0.58, 0.0),
        material_id="basket_wood",
    )
    builder.add_cube(
        "rear_basket_trim",
        width=0.46,
        height=0.05,
        depth=0.76,
        parent_id="tri_body",
        position=(-0.84, 0.71, 0.0),
        material_id="frame_red",
    )
    # Blue toy ball sitting on top of the rear basket (hops with overlapping action on bump!)
    builder.add_sphere(
        "cargo_ball",
        radius=0.17,
        segments=14,
        rings=10,
        parent_id="tri_body",
        position=(-0.84, 0.88, 0.08),
        material_id="ball_blue",
    )

    # Main Red Frame & Stays (children of tri_body)
    builder.add_stroke_3d(
        "frame_backbone",
        [
            (0.75, 1.32, 0.0),
            (0.45, 1.04, 0.0),
            (0.05, 0.84, 0.0),
            (-0.38, 0.64, 0.0),
            (-0.82, 0.42, 0.0),
        ],
        width=0.11,
        radial_segments=10,
        parent_id="tri_body",
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "frame_brace",
        [(0.66, 1.12, 0.0), (0.05, 0.66, 0.0), (-0.78, 0.40, 0.0)],
        width=0.07,
        radial_segments=8,
        parent_id="tri_body",
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "rear_stay_left",
        [(-0.28, 0.70, 0.0), (-0.56, 0.52, -0.30), (-0.82, 0.36, -0.46)],
        width=0.065,
        radial_segments=8,
        parent_id="tri_body",
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "rear_stay_right",
        [(-0.28, 0.70, 0.0), (-0.56, 0.52, 0.30), (-0.82, 0.36, 0.46)],
        width=0.065,
        radial_segments=8,
        parent_id="tri_body",
        material_id="frame_red",
    )

    # Front fork, fender, handlebars, grips, bell, headlight (children of tri_body)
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
        for d in range(55, 145, 12)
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
        width=0.07,
        radial_segments=8,
        parent_id="tri_body",
        material_id="chrome_silver",
    )
    builder.add_stroke_3d(
        "handlebars",
        [
            (0.50, 1.66, -0.56),
            (0.62, 1.65, -0.32),
            (0.65, 1.62, 0.0),
            (0.62, 1.65, 0.32),
            (0.50, 1.66, 0.56),
        ],
        width=0.055,
        radial_segments=8,
        parent_id="tri_body",
        material_id="chrome_silver",
    )
    builder.add_stroke_3d(
        "grip_left",
        [(0.52, 1.66, -0.45), (0.48, 1.66, -0.62)],
        width=0.082,
        radial_segments=8,
        parent_id="tri_body",
        material_id="rubber_dark",
    )
    builder.add_stroke_3d(
        "grip_right",
        [(0.52, 1.66, 0.45), (0.48, 1.66, 0.62)],
        width=0.082,
        radial_segments=8,
        parent_id="tri_body",
        material_id="rubber_dark",
    )
    builder.add_cylinder(
        "headlight_body",
        radius_top=0.095,
        radius_bottom=0.075,
        height=0.14,
        segments=14,
        parent_id="tri_body",
        position=(0.82, 1.42, 0.0),
        rotation=(0.0, 0.0, -90.0),
        material_id="accent_yellow",
    )
    builder.add_sphere(
        "bell",
        radius=0.055,
        segments=12,
        rings=8,
        parent_id="tri_body",
        position=(0.62, 1.70, 0.24),
        material_id="accent_yellow",
    )

    # Seat post & brown saddle
    builder.add_stroke_3d(
        "seat_post",
        [(-0.22, 0.72, 0.0), (-0.30, 1.18, 0.0)],
        width=0.068,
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
        scale=(1.45, 0.42, 1.05),
        material_id="seat_brown",
    )
    builder.add_cylinder(
        "saddle_backrest",
        radius_top=0.16,
        radius_bottom=0.18,
        height=0.12,
        segments=12,
        parent_id="tri_body",
        position=(-0.54, 1.28, 0.0),
        rotation=(0.0, 0.0, 22.0),
        scale=(0.55, 1.0, 1.2),
        material_id="seat_brown",
    )

    # --- ANIMATIONS (5.0 seconds) ---
    # 1. Forward travel along +X from x=-3.6 to x=+5.4 (distance = 9.0 units)
    #    Rear-right wheel is at tri_travel.x - 0.82 -> crosses bump at x=0.85..1.42 around t=2.0..2.9s!
    builder.animate_object(
        "tri_travel",
        "position",
        [
            KeyframeSpec(time=0.0, value=(-3.6, 0.015, 0.0)),
            KeyframeSpec(time=2.0, value=(0.0, 0.015, 0.0), easing="linear"),
            # Slight slowdown & subtle vertical hop as it climbs over the big rock bump
            KeyframeSpec(time=2.65, value=(1.05, 0.08, 0.0), easing="ease_out_sine"),
            KeyframeSpec(time=3.25, value=(2.15, 0.015, 0.0), easing="ease_in_sine"),
            KeyframeSpec(time=5.0, value=(5.4, 0.015, 0.0), easing="linear"),
        ],
    )
    # Subtle rough-road vertical rumble oscillation
    builder.animate_object(
        "tri_body",
        "position",
        [KeyframeSpec(time=0.0, value=(0.0, 0.0, 0.58))],
        modifiers=[
            OscillationModifierSpec(axis=(0.0, 1.0, 0.0), amplitude=0.016, frequency=4.5)
        ],
    )

    # 2. ONE-SIDE LIFT & RECOVERY (pivoting cleanly around left wheel contact line!)
    #    Negative X rotation lifts +Z (RIGHT side) HIGH INTO THE AIR while left wheel stays on ground!
    builder.animate_object(
        "tri_left_pivot",
        "rotation",
        [
            KeyframeSpec(time=0.0, value=(0.0, 0.0, 0.0)),
            KeyframeSpec(time=1.3, value=(1.5, 0.0, 0.0), easing="ease_in_out_sine"),
            KeyframeSpec(time=1.85, value=(-2.5, 0.0, 0.0), easing="ease_in_out_sine"),
            # Small anticipation dip just before hitting the main rock
            KeyframeSpec(time=2.05, value=(3.5, 0.0, 0.0), easing="ease_in_quad"),
            # RIGHT SIDE LIFTS HIGH UP (~28 degrees!) off the rough road bump!
            KeyframeSpec(time=2.55, value=(-28.0, 0.0, 0.0), easing="ease_out_cubic"),
            # Brief hang-time wobbling up on the left side
            KeyframeSpec(time=2.85, value=(-25.0, 0.0, 0.0), easing="ease_in_out_sine"),
            # Drops cleanly back down onto all 3 wheels!
            KeyframeSpec(time=3.30, value=(0.0, 0.0, 0.0), easing="ease_in_quad"),
            KeyframeSpec(time=5.0, value=(0.0, 0.0, 0.0), easing="linear"),
        ],
        modifiers=[
            # Spring-damper follow-through gives natural rubbery landing bounce & settle!
            SpringFollowThroughModifierSpec(stiffness=15.0, damping_ratio=0.45),
        ],
    )

    # 3. Blue ball inside rear basket hops up into the air with overlapping delay when hitting bump!
    builder.animate_object(
        "cargo_ball",
        "position",
        [
            KeyframeSpec(time=0.0, value=(-0.84, 0.88, 0.08)),
            KeyframeSpec(time=2.20, value=(-0.84, 0.88, 0.08)),
            KeyframeSpec(
                time=3.20,
                value=(-0.84, 0.88, 0.08),
                interpolation="arc",
                arc_height=0.58,
                easing="ease_in_out_sine",
            ),
            KeyframeSpec(time=5.0, value=(-0.84, 0.88, 0.08)),
        ],
        modifiers=[
            OverlapDelayModifierSpec(delay=0.10),
            SpringFollowThroughModifierSpec(stiffness=18.0, damping_ratio=0.42),
        ],
    )

    # 4. Accurate wheel & pedal spin around -Z matching 9.0 units of forward travel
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

    # 5. Rear chase camera smoothly tracking behind the tricycle (+ reactive shake on bump)
    builder.animate_camera(
        "cam_chase",
        "position",
        [
            KeyframeSpec(time=0.0, value=(-7.4, 1.62, 0.70)),
            KeyframeSpec(time=2.0, value=(-3.8, 1.60, 0.72), easing="linear"),
            KeyframeSpec(time=2.75, value=(-2.7, 1.72, 0.88), easing="ease_in_out_sine"),
            KeyframeSpec(time=3.45, value=(-1.55, 1.56, 0.72), easing="ease_out_cubic"),
            KeyframeSpec(time=5.0, value=(1.6, 1.62, 0.68), easing="linear"),
        ],
    )
    builder.animate_camera(
        "cam_chase",
        "target",
        [
            KeyframeSpec(time=0.0, value=(-2.4, 0.72, 0.0)),
            KeyframeSpec(time=2.0, value=(1.1, 0.70, 0.05), easing="linear"),
            KeyframeSpec(time=2.75, value=(2.0, 0.84, 0.05), easing="ease_in_out_sine"),
            KeyframeSpec(time=3.45, value=(3.1, 0.70, 0.0), easing="ease_out_cubic"),
            KeyframeSpec(time=5.0, value=(6.4, 0.72, 0.0), easing="linear"),
        ],
    )

    # Stylized ink line-art + cheerful sunny post-processing
    builder.set_line_art(
        enabled=True,
        color=(0.07, 0.10, 0.14, 0.90),
        thickness=1.3,
        depth_threshold=0.05,
        normal_threshold=0.45,
    ).set_post_process(
        enabled=True,
        exposure=1.03,
        contrast=1.05,
        saturation=1.08,
        vignette_strength=0.10,
        bloom_strength=0.14,
        bloom_threshold=0.82,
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
    scene_file = repo_root / "examples" / "tricycle_bumpy_road.yaml"
    sheet_png = repo_root / "renders" / "tricycle_bumpy_contact_sheet.png"
    out_mp4 = repo_root / "renders" / "tricycle_bumpy_road.mp4"

    builder = build_scene()
    builder.save(scene_file)
    renderer = HeadlessRenderer(backend="auto")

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
        "contact_sheet": {"output": str(sheet_png), **sheet.to_metadata_dict()},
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
