"""Phase 3 showcase: physics-informed 12-principles animation + contact sheet + PNG sequence."""

from __future__ import annotations

import json
from pathlib import Path

from hce.api import create_scene
from hce.export import render_image_sequence, save_png
from hce.renderer import HeadlessRenderer, render_contact_sheet
from hce.scene import (
    AnticipationModifierSpec,
    KeyframeSpec,
    OscillationModifierSpec,
    OverlapDelayModifierSpec,
    SpringFollowThroughModifierSpec,
    SquashStretchModifierSpec,
)


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    scene_file = repo_root / "examples" / "phase3_bouncing_totem.yaml"
    sheet_png = repo_root / "renders" / "phase3_contact_sheet.png"
    seq_dir = repo_root / "renders" / "phase3_seq"

    builder = (
        create_scene(
            "bouncing_totem",
            description=(
                "Phase 3 showcase: anticipation, arc jump, squash & stretch, spring, overlap"
            ),
            fps=30,
            duration=3.0,
            resolution=(640, 360),
        )
        .add_material("floor_flat", style="flat", base_color=(0.24, 0.28, 0.38, 1.0))
        .add_material(
            "coral_toon",
            style="toon",
            base_color=(0.96, 0.44, 0.30, 1.0),
            secondary_color=(1.0, 0.88, 0.68, 1.0),
            toon_steps=3,
        )
        .add_material(
            "gold_toon",
            style="toon",
            base_color=(0.98, 0.78, 0.25, 1.0),
            toon_steps=3,
        )
        .add_material(
            "mint_grad",
            style="gradient",
            base_color=(0.12, 0.48, 0.56, 1.0),
            secondary_color=(0.45, 0.95, 0.82, 1.0),
        )
        .add_camera("hero_cam", position=(0.0, 3.2, 8.2), target=(0.0, 1.2, 0.0), fov_deg=42.0)
        .add_light(
            "sun",
            light_type="directional",
            direction=(-0.65, -1.0, 0.35),
            intensity=1.2,
            cast_shadows=True,
        )
        .add_light("sky", light_type="ambient", color=(0.62, 0.75, 0.95, 1.0), intensity=0.38)
        .add_plane("floor", width=18.0, depth=18.0, material_id="floor_flat")
        .add_cylinder(
            "start_pad",
            radius_top=0.95,
            radius_bottom=1.05,
            height=0.25,
            segments=12,
            flat_shaded=True,
            position=(-2.4, 0.125, 0.0),
            material_id="mint_grad",
        )
        .add_cylinder(
            "end_pad",
            radius_top=0.95,
            radius_bottom=1.05,
            height=0.25,
            segments=12,
            flat_shaded=True,
            position=(2.4, 0.125, 0.0),
            material_id="mint_grad",
        )
        .add_cube(
            "hero_box",
            width=1.0,
            height=1.0,
            depth=1.0,
            position=(-2.4, 0.75, 0.0),
            material_id="coral_toon",
        )
        .add_cone(
            "hero_crown",
            radius=0.52,
            height=0.85,
            segments=8,
            flat_shaded=True,
            parent_id="hero_box",
            position=(0.0, 0.92, 0.0),
            material_id="gold_toon",
        )
        .add_sphere(
            "companion_orb",
            radius=0.45,
            flat_shaded=True,
            position=(0.0, 1.8, -1.8),
            material_id="mint_grad",
        )
        # Hero leaps in a high arc with anticipation, spring settle, and squash & stretch
        .animate_object(
            "hero_box",
            "position",
            [
                KeyframeSpec(time=0.45, value=(-2.4, 0.75, 0.0)),
                KeyframeSpec(
                    time=1.85,
                    value=(2.4, 0.75, 0.0),
                    interpolation="arc",
                    arc_height=2.3,
                    easing="ease_in_out_cubic",
                ),
            ],
            modifiers=[
                AnticipationModifierSpec(duration=0.3, strength=0.55),
                SpringFollowThroughModifierSpec(stiffness=16.0, damping_ratio=0.42),
                SquashStretchModifierSpec(intensity=0.35, max_stretch=1.45, preserve_volume=True),
            ],
        )
        # Hero spins smoothly during the leap
        .animate_object(
            "hero_box",
            "rotation",
            [
                KeyframeSpec(time=0.45, value=(0.0, 0.0, 0.0)),
                KeyframeSpec(
                    time=1.85,
                    value=(0.0, 180.0, -18.0),
                    interpolation="slerp",
                    easing="ease_in_out_cubic",
                ),
                KeyframeSpec(
                    time=2.45,
                    value=(0.0, 180.0, 0.0),
                    interpolation="slerp",
                    easing="ease_out_back",
                ),
            ],
        )
        # Crown tilts with overlapping delay trailing the body
        .animate_object(
            "hero_crown",
            "rotation",
            [
                KeyframeSpec(time=0.45, value=(0.0, 0.0, 0.0)),
                KeyframeSpec(time=1.15, value=(0.0, 0.0, 22.0), easing="ease_in_out_sine"),
                KeyframeSpec(time=1.95, value=(0.0, 0.0, 0.0), easing="ease_out_back"),
            ],
            modifiers=[OverlapDelayModifierSpec(delay=0.14)],
        )
        # Secondary floating oscillation on companion orb
        .animate_object(
            "companion_orb",
            "position",
            [KeyframeSpec(time=0.0, value=(0.0, 1.8, -1.8))],
            modifiers=[
                OscillationModifierSpec(axis=(0.0, 1.0, 0.0), amplitude=0.45, frequency=1.0)
            ],
        )
        # Subtle camera dolly tracking the jump
        .animate_camera(
            "hero_cam",
            "position",
            [
                KeyframeSpec(time=0.0, value=(-1.2, 3.1, 8.2)),
                KeyframeSpec(time=3.0, value=(1.4, 3.4, 7.8), easing="ease_in_out_sine"),
            ],
        )
    )

    builder.save(scene_file)
    renderer = HeadlessRenderer(backend="auto")

    # 1. Generate 6-frame labeled Contact Sheet for AI Agent visual inspection
    sheet = render_contact_sheet(
        builder.scene,
        count=6,
        start_time=0.0,
        end_time=2.5,
        tile_width=360,
        tile_height=202,
        cols=3,
        samples=4,
        renderer=renderer,
    )
    save_png(sheet.image, sheet_png)

    # 2. Render 15-frame PNG sequence sample
    seq = render_image_sequence(
        builder.scene,
        seq_dir,
        start_frame=0,
        end_frame=14,
        fps=15,
        width=480,
        height=270,
        samples=4,
        renderer=renderer,
    )
    print(
        json.dumps(
            {
                "scene": str(scene_file),
                "contact_sheet": {"output": str(sheet_png), **sheet.to_metadata_dict()},
                "sequence": seq.to_metadata_dict(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
