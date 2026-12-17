"""Visual test: stylized 3D tricycle on a lush green meadow under a bright blue sky."""

from __future__ import annotations

import json
import math
from pathlib import Path

from hce.api import SceneBuilder, create_scene
from hce.export import save_png
from hce.renderer import HeadlessRenderer, RenderConfig
from hce.scene import Circle2DElement, Rect2DElement


def _add_wheel(
    builder: SceneBuilder,
    prefix: str,
    *,
    center: tuple[float, float, float],
    radius: float,
    tire_width: float,
    tire_mat: str,
    rim_mat: str,
    hub_mat: str,
) -> None:
    """Build a multi-part stylized bicycle wheel centered at `center` (axle along Z)."""
    builder.add_group(f"{prefix}_root", position=center)
    # Rubber tire
    builder.add_cylinder(
        f"{prefix}_tire",
        radius_top=radius,
        radius_bottom=radius,
        height=tire_width,
        segments=28,
        parent_id=f"{prefix}_root",
        rotation=(90.0, 0.0, 0.0),
        material_id=tire_mat,
    )
    # Bright inner rim disc
    builder.add_cylinder(
        f"{prefix}_rim",
        radius_top=radius * 0.68,
        radius_bottom=radius * 0.68,
        height=tire_width * 1.06,
        segments=24,
        parent_id=f"{prefix}_root",
        rotation=(90.0, 0.0, 0.0),
        material_id=rim_mat,
    )
    # Metallic/accent center hubcap
    builder.add_cylinder(
        f"{prefix}_hub",
        radius_top=radius * 0.22,
        radius_bottom=radius * 0.22,
        height=tire_width * 1.22,
        segments=16,
        parent_id=f"{prefix}_root",
        rotation=(90.0, 0.0, 0.0),
        material_id=hub_mat,
    )
    # Crossed spokes for unmistakable wheel silhouette
    spoke_len = radius * 1.28
    for idx, angle_z in enumerate((0.0, 60.0, 120.0)):
        builder.add_cube(
            f"{prefix}_spoke_{idx}",
            width=spoke_len,
            height=0.025,
            depth=tire_width * 1.12,
            parent_id=f"{prefix}_root",
            rotation=(0.0, 0.0, angle_z),
            material_id=hub_mat,
        )


def _add_grass_tuft(
    builder: SceneBuilder,
    tuft_id: str,
    *,
    x: float,
    z: float,
    scale: float,
    mat_id: str,
) -> None:
    """Add a small cluster of stylized 3D grass blades."""
    builder.add_group(tuft_id, position=(x, 0.0, z))
    blades = [
        (0.0, 0.0, 0.28 * scale, 10.0, 0.0, -14.0),
        (0.05 * scale, 0.03 * scale, 0.34 * scale, -8.0, 35.0, 16.0),
        (-0.05 * scale, -0.02 * scale, 0.25 * scale, 12.0, -40.0, 10.0),
    ]
    for i, (bx, bz, h, rx, ry, rz) in enumerate(blades):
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


def _add_flower(
    builder: SceneBuilder,
    flower_id: str,
    *,
    x: float,
    z: float,
    petal_mat: str,
    stem_mat: str,
    center_mat: str,
) -> None:
    builder.add_group(flower_id, position=(x, 0.0, z))
    builder.add_cylinder(
        f"{flower_id}_stem",
        radius_top=0.015,
        radius_bottom=0.02,
        height=0.22,
        segments=6,
        parent_id=flower_id,
        position=(0.0, 0.11, 0.0),
        material_id=stem_mat,
    )
    builder.add_sphere(
        f"{flower_id}_head",
        radius=0.075,
        segments=10,
        rings=8,
        flat_shaded=True,
        parent_id=flower_id,
        position=(0.0, 0.24, 0.0),
        scale=(1.2, 0.55, 1.2),
        material_id=petal_mat,
    )
    builder.add_sphere(
        f"{flower_id}_core",
        radius=0.038,
        segments=8,
        rings=6,
        parent_id=flower_id,
        position=(0.0, 0.265, 0.0),
        material_id=center_mat,
    )


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    scene_file = repo_root / "examples" / "tricycle_meadow.yaml"
    out_png = repo_root / "renders" / "tricycle_meadow.png"

    builder = (
        create_scene(
            "tricycle_on_grass",
            description="Stylized 3D tricycle on green grass under a bright blue sky",
            fps=30,
            duration=3.0,
            resolution=(1280, 720),
        )
        # Materials
        .add_material(
            "grass_main",
            style="gradient",
            base_color=(0.24, 0.64, 0.22, 1.0),
            secondary_color=(0.46, 0.84, 0.30, 1.0),
        )
        .add_material("grass_tuft_light", style="toon", base_color=(0.42, 0.80, 0.26, 1.0), toon_steps=2)
        .add_material("grass_tuft_dark", style="toon", base_color=(0.22, 0.58, 0.20, 1.0), toon_steps=2)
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
        .add_material("flower_white", style="flat", base_color=(0.98, 0.98, 1.0, 1.0))
        .add_material("flower_pink", style="flat", base_color=(1.0, 0.56, 0.72, 1.0))
        # Sunny 3/4 camera framing the tricycle clearly from front-right
        .add_camera(
            "hero_cam",
            projection="perspective",
            position=(2.95, 1.65, 3.55),
            target=(0.05, 0.72, 0.0),
            fov_deg=38.0,
        )
        # Bright sunny daylight
        .add_light(
            "sun_daylight",
            light_type="directional",
            color=(1.0, 0.98, 0.90, 1.0),
            intensity=1.28,
            direction=(-0.55, -1.0, -0.45),
            cast_shadows=True,
        )
        .add_light(
            "sky_fill",
            light_type="ambient",
            color=(0.68, 0.85, 1.0, 1.0),
            intensity=0.52,
        )
        # Background 2D Bright Blue Sky (smooth 18-band gradient) + Sun + Fluffy Clouds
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
                # Warm bright sun with soft glow rings
                Circle2DElement(cx=0.14, cy=0.18, radius=0.13, fill_color=(1.0, 0.96, 0.68, 0.22)),
                Circle2DElement(cx=0.14, cy=0.18, radius=0.088, fill_color=(1.0, 0.95, 0.58, 0.42)),
                Circle2DElement(cx=0.14, cy=0.18, radius=0.056, fill_color=(1.0, 0.97, 0.72, 1.0)),
                # Cloud 1 (upper right)
                Circle2DElement(cx=0.67, cy=0.195, radius=0.052, fill_color=(1.0, 1.0, 1.0, 0.95)),
                Circle2DElement(cx=0.73, cy=0.16, radius=0.072, fill_color=(1.0, 1.0, 1.0, 0.97)),
                Circle2DElement(cx=0.79, cy=0.19, radius=0.056, fill_color=(1.0, 1.0, 1.0, 0.95)),
                Rect2DElement(
                    x=0.655,
                    y=0.19,
                    width=0.155,
                    height=0.052,
                    corner_radius=0.025,
                    fill_color=(1.0, 1.0, 1.0, 0.96),
                ),
                # Cloud 2 (mid-left)
                Circle2DElement(cx=0.33, cy=0.285, radius=0.044, fill_color=(1.0, 1.0, 1.0, 0.90)),
                Circle2DElement(cx=0.38, cy=0.258, radius=0.058, fill_color=(1.0, 1.0, 1.0, 0.93)),
                Circle2DElement(cx=0.43, cy=0.285, radius=0.044, fill_color=(1.0, 1.0, 1.0, 0.90)),
                Rect2DElement(
                    x=0.315,
                    y=0.28,
                    width=0.13,
                    height=0.044,
                    corner_radius=0.02,
                    fill_color=(1.0, 1.0, 1.0, 0.92),
                ),
                # Cloud 3 (far right low)
                Circle2DElement(cx=0.90, cy=0.32, radius=0.042, fill_color=(1.0, 1.0, 1.0, 0.88)),
                Circle2DElement(cx=0.94, cy=0.295, radius=0.052, fill_color=(1.0, 1.0, 1.0, 0.90)),
            ],
        )
        # Lush grass meadow floor + seamless rolling distant hills
        .add_plane("grass_ground", width=48.0, depth=48.0, position=(0.0, 0.0, 0.0), material_id="grass_main")
        .add_procedural_wave(
            "distant_hills",
            width=46.0,
            depth=12.0,
            subdivisions_x=30,
            subdivisions_z=10,
            amplitude=0.58,
            frequency=0.38,
            position=(-4.0, 0.44, -9.5),
            material_id="grass_main",
        )
    )

    # --- TRICYCLE ("Sepeda Roda 3") ---
    builder.add_group("tricycle", position=(0.0, 0.0, 0.0))

    # 1. Three Wheels (1 large front wheel + 2 rear wheels clearly separated on Z)
    _add_wheel(
        builder,
        "wheel_front",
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
        center=(-0.82, 0.36, 0.58),
        radius=0.36,
        tire_width=0.13,
        tire_mat="rubber_dark",
        rim_mat="chrome_silver",
        hub_mat="accent_yellow",
    )

    # 2. Rear Axle & Step Platform / Cute Wooden Basket between the 2 rear wheels
    builder.add_cylinder(
        "rear_axle",
        radius_top=0.042,
        radius_bottom=0.042,
        height=1.28,
        segments=12,
        position=(-0.82, 0.36, 0.0),
        rotation=(90.0, 0.0, 0.0),
        material_id="chrome_silver",
    )
    builder.add_cube(
        "rear_deck",
        width=0.44,
        height=0.07,
        depth=0.92,
        position=(-0.82, 0.44, 0.0),
        material_id="basket_wood",
    )
    # Cute little cargo box on rear deck
    builder.add_cube(
        "rear_basket_base",
        width=0.42,
        height=0.24,
        depth=0.72,
        position=(-0.84, 0.58, 0.0),
        material_id="basket_wood",
    )
    builder.add_cube(
        "rear_basket_trim",
        width=0.46,
        height=0.05,
        depth=0.76,
        position=(-0.84, 0.71, 0.0),
        material_id="frame_red",
    )

    # 3. Classic Curved Red Main Frame + Rear Fork Stays (Grease Pencil 3D smooth tubes)
    backbone_pts = [
        (0.75, 1.32, 0.0),
        (0.45, 1.04, 0.0),
        (0.05, 0.84, 0.0),
        (-0.38, 0.64, 0.0),
        (-0.82, 0.42, 0.0),
    ]
    builder.add_stroke_3d(
        "frame_backbone",
        backbone_pts,
        width=0.11,
        radial_segments=10,
        material_id="frame_red",
    )
    # Lower brace tube
    builder.add_stroke_3d(
        "frame_brace",
        [(0.66, 1.12, 0.0), (0.05, 0.66, 0.0), (-0.78, 0.40, 0.0)],
        width=0.07,
        radial_segments=8,
        material_id="frame_red",
    )
    # Left & right rear stays connecting frame to rear axle
    builder.add_stroke_3d(
        "rear_stay_left",
        [(-0.28, 0.70, 0.0), (-0.56, 0.52, -0.30), (-0.82, 0.36, -0.46)],
        width=0.065,
        radial_segments=8,
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "rear_stay_right",
        [(-0.28, 0.70, 0.0), (-0.56, 0.52, 0.30), (-0.82, 0.36, 0.46)],
        width=0.065,
        radial_segments=8,
        material_id="frame_red",
    )

    # 4. Front Fork, Curved Fender, Steering Stem, Handlebars, Grips & Headlight
    builder.add_stroke_3d(
        "fork_left",
        [(1.02, 0.50, -0.11), (0.94, 0.88, -0.11), (0.85, 1.06, -0.05), (0.72, 1.44, 0.0)],
        width=0.072,
        radial_segments=8,
        material_id="frame_red",
    )
    builder.add_stroke_3d(
        "fork_right",
        [(1.02, 0.50, 0.11), (0.94, 0.88, 0.11), (0.85, 1.06, 0.05), (0.72, 1.44, 0.0)],
        width=0.072,
        radial_segments=8,
        material_id="frame_red",
    )
    # Front fender arc hugging top of front wheel
    fender_pts = [
        (1.02 + 0.56 * math.cos(a), 0.50 + 0.56 * math.sin(a), 0.0)
        for a in [math.radians(deg) for deg in range(55, 145, 12)]
    ]
    builder.add_stroke_3d(
        "front_fender",
        fender_pts,
        width=0.14,
        radial_segments=8,
        material_id="frame_red",
    )
    # Chrome stem & wide curved handlebars
    builder.add_stroke_3d(
        "steering_stem",
        [(0.72, 1.40, 0.0), (0.65, 1.62, 0.0)],
        width=0.07,
        radial_segments=8,
        material_id="chrome_silver",
    )
    handlebar_pts = [
        (0.50, 1.66, -0.56),
        (0.62, 1.65, -0.32),
        (0.65, 1.62, 0.0),
        (0.62, 1.65, 0.32),
        (0.50, 1.66, 0.56),
    ]
    builder.add_stroke_3d(
        "handlebars",
        handlebar_pts,
        width=0.055,
        radial_segments=8,
        material_id="chrome_silver",
    )
    # Rubber handlebar grips
    builder.add_stroke_3d(
        "grip_left",
        [(0.52, 1.66, -0.45), (0.48, 1.66, -0.62)],
        width=0.082,
        radial_segments=8,
        material_id="rubber_dark",
    )
    builder.add_stroke_3d(
        "grip_right",
        [(0.52, 1.66, 0.45), (0.48, 1.66, 0.62)],
        width=0.082,
        radial_segments=8,
        material_id="rubber_dark",
    )
    # Classic round yellow headlight mounted at front stem
    builder.add_cylinder(
        "headlight_body",
        radius_top=0.095,
        radius_bottom=0.075,
        height=0.14,
        segments=14,
        position=(0.82, 1.42, 0.0),
        rotation=(0.0, 0.0, -90.0),
        material_id="accent_yellow",
    )
    # Chrome bicycle bell
    builder.add_sphere(
        "bell",
        radius=0.055,
        segments=12,
        rings=8,
        position=(0.62, 1.70, 0.24),
        material_id="accent_yellow",
    )

    # 5. Front Wheel Cranks & Pedals
    builder.add_stroke_3d(
        "crank_right",
        [(1.02, 0.50, 0.14), (1.02, 0.50, 0.22), (1.16, 0.34, 0.22)],
        width=0.036,
        radial_segments=6,
        material_id="chrome_silver",
    )
    builder.add_cube(
        "pedal_right",
        width=0.14,
        height=0.045,
        depth=0.16,
        position=(1.16, 0.34, 0.30),
        material_id="rubber_dark",
    )
    builder.add_stroke_3d(
        "crank_left",
        [(1.02, 0.50, -0.14), (1.02, 0.50, -0.22), (0.88, 0.66, -0.22)],
        width=0.036,
        radial_segments=6,
        material_id="chrome_silver",
    )
    builder.add_cube(
        "pedal_left",
        width=0.14,
        height=0.045,
        depth=0.16,
        position=(0.88, 0.66, -0.30),
        material_id="rubber_dark",
    )

    # 6. Seat Post & Saddle
    builder.add_stroke_3d(
        "seat_post",
        [(-0.22, 0.72, 0.0), (-0.30, 1.18, 0.0)],
        width=0.068,
        radial_segments=8,
        material_id="chrome_silver",
    )
    builder.add_sphere(
        "saddle_cushion",
        radius=0.22,
        segments=16,
        rings=12,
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
        position=(-0.54, 1.28, 0.0),
        rotation=(0.0, 0.0, 22.0),
        scale=(0.55, 1.0, 1.2),
        material_id="seat_brown",
    )

    # 7. Stylized Grass Tufts & Meadow Wildflowers scattered around the tricycle
    tuft_coords = [
        (-2.1, 1.2, 1.2, "grass_tuft_light"),
        (-1.6, -1.4, 1.1, "grass_tuft_dark"),
        (0.3, 1.7, 1.0, "grass_tuft_light"),
        (2.1, 1.0, 1.15, "grass_tuft_dark"),
        (2.3, -0.9, 1.25, "grass_tuft_light"),
        (-0.4, -1.9, 1.3, "grass_tuft_dark"),
        (-2.6, -0.2, 1.35, "grass_tuft_light"),
        (1.4, -1.7, 1.05, "grass_tuft_light"),
        (-1.2, 1.9, 0.95, "grass_tuft_dark"),
    ]
    for idx, (gx, gz, sc, mat_id) in enumerate(tuft_coords):
        _add_grass_tuft(builder, f"tuft_{idx}", x=gx, z=gz, scale=sc, mat_id=mat_id)

    flowers = [
        (-1.8, 1.0, "flower_white"),
        (1.9, 0.8, "flower_pink"),
        (0.6, 1.5, "flower_white"),
        (-0.9, -1.6, "flower_pink"),
        (2.0, -0.6, "flower_white"),
    ]
    for idx, (fx, fz, pmat) in enumerate(flowers):
        _add_flower(
            builder,
            f"flower_{idx}",
            x=fx,
            z=fz,
            petal_mat=pmat,
            stem_mat="grass_tuft_dark",
            center_mat="accent_yellow",
        )

    # Crisp stylized ink outlines + warm sunny post-processing
    builder.set_line_art(
        enabled=True,
        color=(0.07, 0.10, 0.14, 0.92),
        thickness=1.35,
        depth_threshold=0.05,
        normal_threshold=0.45,
    ).set_post_process(
        enabled=True,
        exposure=1.03,
        contrast=1.05,
        saturation=1.08,
        vignette_strength=0.10,
        bloom_strength=0.15,
        bloom_threshold=0.82,
    )

    builder.save(scene_file)
    renderer = HeadlessRenderer(backend="auto")
    result = renderer.render(
        builder.scene,
        RenderConfig(width=1280, height=720, samples=4, shadows=True, shadow_map_size=2048),
    )
    save_png(result.image, out_png)
    print(json.dumps({"output": str(out_png), **result.to_metadata_dict()}, indent=2))


if __name__ == "__main__":
    main()
