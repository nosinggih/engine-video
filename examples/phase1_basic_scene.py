"""Phase 1 example: programmatically build, serialize, reload, and evaluate a 3D scene."""

from __future__ import annotations

import json
from pathlib import Path

from hce import create_scene, load_scene


def main() -> None:
    out_path = Path(__file__).with_suffix(".yaml")

    builder = (
        create_scene(
            "stylized_totem",
            description="Phase 1 multi-object hierarchical stylized scene",
            fps=30,
            duration=5.0,
            resolution=(1280, 720),
        )
        .add_material("ground_flat", style="flat", base_color=(0.14, 0.16, 0.22, 1.0))
        .add_material("toon_coral", style="toon", base_color=(0.95, 0.42, 0.32, 1.0), toon_steps=3)
        .add_material("toon_teal", style="toon", base_color=(0.18, 0.76, 0.72, 1.0), toon_steps=3)
        .add_camera("main_cam", position=(0.0, 2.8, 6.5), target=(0.0, 1.1, 0.0), fov_deg=45.0)
        .add_plane("ground", width=12.0, depth=12.0, material_id="ground_flat")
        .add_group("totem_root", position=(0.0, 0.0, 0.0), rotation=(0.0, 15.0, 0.0))
        .add_cylinder(
            "pedestal",
            radius_top=0.85,
            radius_bottom=1.0,
            height=0.6,
            segments=12,
            flat_shaded=True,
            parent_id="totem_root",
            position=(0.0, 0.3, 0.0),
            material_id="toon_teal",
        )
        .add_cube(
            "core_block",
            width=0.95,
            height=0.95,
            depth=0.95,
            parent_id="pedestal",
            position=(0.0, 0.8, 0.0),
            rotation=(0.0, 30.0, 0.0),
            material_id="toon_coral",
        )
        .add_cone(
            "spire",
            radius=0.55,
            height=1.0,
            segments=8,
            flat_shaded=True,
            parent_id="core_block",
            position=(0.0, 0.98, 0.0),
            material_id="toon_teal",
        )
    )

    builder.save(out_path)
    reloaded = load_scene(out_path)
    evaluated = reloaded.evaluate(time=0.0)
    print(json.dumps(evaluated.to_summary_dict(), indent=2))


if __name__ == "__main__":
    main()
