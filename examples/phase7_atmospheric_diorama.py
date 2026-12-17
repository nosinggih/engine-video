"""Phase 7 Showcase — Atmospheric Morning Haze, Normal/Roughness Maps, and Spot Lights.

Upgrades the Phase 6 courtyard diorama to visibly demonstrate all Phase 7 capabilities:
1. Distance fog + vertical morning mist seamlessly blending the 3D green meadow horizon
   into the 2D painted morning sky backdrop (`affect_backdrops=False`).
2. Procedural carved-stone normal + roughness maps on the dais, plinth, and arch,
   hammered-brass normal map on the imported `.glb` lantern, and glossy (0.10) vs
   matte (0.94) roughness contrast between the left and right ceramic vases.
3. Focused warm overhead spotlight casting a dramatic highlight pool onto the centerpiece.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

from examples.phase6_asset_showcase import _arch_loft_rings, _build_and_register_demo_assets
from hce.api.builder import SceneBuilder
from hce.export.png import save_png
from hce.renderer.engine import HeadlessRenderer, RenderConfig
from hce.scene.io import save_scene

WORKSPACE = Path(__file__).resolve().parent.parent
MAPS_DIR = WORKSPACE / "examples" / "assets" / "phase7_maps"
ASSETS_ROOT = WORKSPACE / "examples" / "assets" / "phase6_demo"
RENDERS_DIR = WORKSPACE / "renders"


def _height_to_normal_png(height: np.ndarray, out_path: Path, strength: float = 2.5) -> Path:
    """Convert a deterministic 2D height field [0, 1] into a tangent-space normal map PNG."""
    gy, gx = np.gradient(height.astype(np.float32))
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    rgb = np.stack(
        [
            np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255),
            np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255),
            np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255),
        ],
        axis=-1,
    ).astype(np.uint8)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb, mode="RGB").save(out_path)
    return out_path


def _ensure_procedural_maps() -> tuple[Path, Path, Path]:
    MAPS_DIR.mkdir(parents=True, exist_ok=True)
    stone_nrm = MAPS_DIR / "stone_normal.png"
    stone_rgh = MAPS_DIR / "stone_roughness.png"
    brass_nrm = MAPS_DIR / "brass_normal.png"

    n = 256
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n

    # 1. Carved ashlar stone block height + subtle grain
    mortar_x = np.minimum(np.mod(xx * 6.0, 1.0), 1.0 - np.mod(xx * 6.0, 1.0))
    mortar_y = np.minimum(np.mod(yy * 6.0, 1.0), 1.0 - np.mod(yy * 6.0, 1.0))
    bevel_block = np.clip(np.minimum(mortar_x, mortar_y) * 14.0, 0.0, 1.0)
    grain = (
        0.08 * np.sin(xx * 24.0 * math.pi + np.cos(yy * 18.0 * math.pi))
        + 0.06 * np.cos(yy * 32.0 * math.pi)
    )
    stone_h = bevel_block * 0.85 + grain
    _height_to_normal_png(stone_h, stone_nrm, strength=6.0)

    # Stone roughness map: smoother worn centers (0.72), rougher mortar seams (0.98)
    rgh = np.clip((1.0 - bevel_block * 0.28 + grain * 0.4) * 255.0, 140, 252).astype(np.uint8)
    Image.fromarray(rgh, mode="L").save(stone_rgh)

    # 2. Hammered brass fluted ribs for the imported lantern
    flutes = 0.5 + 0.35 * np.sin(xx * 24.0 * math.pi) + 0.15 * np.cos(yy * 16.0 * math.pi)
    _height_to_normal_png(flutes, brass_nrm, strength=4.5)

    return stone_nrm, stone_rgh, brass_nrm


def build_phase7_scene() -> SceneBuilder:
    _build_and_register_demo_assets()
    stone_nrm, stone_rgh, brass_nrm = _ensure_procedural_maps()

    assets_rel = ASSETS_ROOT.relative_to(WORKSPACE).as_posix()
    backdrop_rel = "examples/assets/hybrid_meadow/morning_backdrop.png"
    stone_nrm_rel = stone_nrm.relative_to(WORKSPACE).as_posix()
    stone_rgh_rel = stone_rgh.relative_to(WORKSPACE).as_posix()
    brass_nrm_rel = brass_nrm.relative_to(WORKSPACE).as_posix()

    oct_pts = [
        (2.4 * math.cos(math.radians(45 * k + 22.5)), 2.4 * math.sin(math.radians(45 * k + 22.5)))
        for k in range(8)
    ]

    return (
        SceneBuilder.create(
            "phase7_atmospheric_diorama",
            description="Phase 7 showcase: morning haze fog, normal/roughness maps, and warm spotlight",
            fps=30,
            duration=3.0,
            resolution=(1280, 720),
        )
        .add_material(
            "grass_ground",
            style="toon",
            base_color=(0.32, 0.54, 0.26, 1.0),
            toon_steps=3,
            roughness=0.95,
        )
        .add_material(
            "stone_carved",
            style="toon",
            base_color=(0.76, 0.71, 0.63, 1.0),
            toon_steps=3,
            normal_map_path=stone_nrm_rel,
            normal_strength=1.15,
            roughness=0.88,
            roughness_map_path=stone_rgh_rel,
        )
        .add_material(
            "stone_arch",
            style="toon",
            base_color=(0.64, 0.62, 0.58, 1.0),
            toon_steps=3,
            normal_map_path=stone_nrm_rel,
            normal_strength=0.9,
            roughness=0.90,
        )
        .add_material(
            "lantern_brass",
            style="toon",
            base_color=(0.94, 0.72, 0.26, 1.0),
            secondary_color=(1.0, 0.94, 0.66, 1.0),
            toon_steps=4,
            normal_map_path=brass_nrm_rel,
            normal_strength=0.85,
            roughness=0.18,
        )
        # Left vase: glossy glazed teal ceramic (roughness=0.10)
        .add_material(
            "ceramic_glossy",
            style="toon",
            base_color=(0.20, 0.62, 0.72, 1.0),
            secondary_color=(0.55, 0.92, 0.96, 1.0),
            toon_steps=4,
            roughness=0.10,
        )
        # Right vase: matte unglazed terracotta clay (roughness=0.94)
        .add_material(
            "clay_matte",
            style="toon",
            base_color=(0.76, 0.38, 0.26, 1.0),
            secondary_color=(0.88, 0.58, 0.44, 1.0),
            toon_steps=3,
            roughness=0.94,
        )
        .add_material(
            "backdrop_mat",
            style="flat",
            base_color=(1.0, 1.0, 1.0, 1.0),
            texture_path=backdrop_rel,
            texture_wrap="clamp",
            receive_fog=False,
        )
        .add_material(
            "bush_mat",
            style="flat",
            base_color=(1.0, 1.0, 1.0, 1.0),
            asset_id="meadow_bush_v1",
            assets_root=assets_rel,
            texture_wrap="clamp",
        )
        .add_camera(
            "hero_cam",
            position=(0.2, 2.25, 6.2),
            target=(0.0, 1.05, 0.0),
            fov_deg=42.0,
            active=True,
        )
        .add_light(
            "morning_sun",
            light_type="directional",
            color=(1.0, 0.94, 0.82, 1.0),
            direction=(-0.55, -0.85, -0.45),
            intensity=0.95,
            cast_shadows=True,
        )
        .add_light(
            "sky_fill",
            light_type="ambient",
            color=(0.70, 0.82, 0.98, 1.0),
            intensity=0.38,
        )
        # Warm focused overhead spotlight on the imported lantern & dais
        .add_light(
            "courtyard_spot",
            light_type="spot",
            color=(1.0, 0.84, 0.48, 1.0),
            intensity=1.9,
            position=(0.35, 4.6, 1.5),
            direction=(-0.08, -0.94, -0.32),
            radius=11.0,
            inner_cone_deg=13.0,
            outer_cone_deg=26.0,
        )
        # Warm golden-cream morning atmospheric fog melting ground horizon into sky backdrop
        .set_fog(
            enabled=True,
            mode="linear",
            color=(0.94, 0.91, 0.82, 1.0),
            start=7.0,
            end=20.0,
            height_falloff=0.18,
            height_base=0.0,
            affect_backdrops=False,
        )
        .set_line_art(
            enabled=True,
            color=(0.12, 0.14, 0.18, 1.0),
            thickness=1.2,
            depth_threshold=0.07,
            normal_threshold=0.45,
        )
        .set_post_process(
            enabled=True,
            exposure=1.04,
            contrast=1.06,
            saturation=1.08,
            vignette_strength=0.14,
            bloom_strength=0.18,
            bloom_threshold=0.82,
        )
        .add_image_plane(
            "morning_backdrop",
            width=40.0,
            height=22.0,
            position=(0.0, 5.5, -16.0),
            material_id="backdrop_mat",
            outline_enabled=False,
        )
        .add_plane(
            "meadow_ground",
            width=46.0,
            depth=36.0,
            position=(0.0, 0.0, -7.0),
            material_id="grass_ground",
            outline_enabled=False,
        )
        .add_extrude(
            "courtyard_dais",
            points_2d=oct_pts,
            depth=0.26,
            bevel_width=0.05,
            bevel_segments=2,
            position=(0.0, 0.13, 0.0),
            material_id="stone_carved",
        )
        .add_bevel_box(
            "hero_plinth",
            width=1.25,
            height=0.55,
            depth=1.25,
            bevel_radius=0.08,
            segments=3,
            position=(0.0, 0.535, 0.0),
            material_id="stone_carved",
        )
        .add_asset_mesh(
            "hero_lantern",
            asset_id="stylized_lantern_v1",
            assets_root=assets_rel,
            position=(0.0, 0.81, 0.0),
            material_id="lantern_brass",
        )
        .add_loft(
            "garden_arch",
            profiles_3d=_arch_loft_rings(),
            closed_ring=True,
            cap_ends=True,
            flat_shaded=True,
            position=(0.0, 0.0, -0.75),
            material_id="stone_arch",
        )
        .add_lathe(
            "vase_left_glossy",
            profile_ry=[
                (0.0, 0.0),
                (0.24, 0.0),
                (0.42, 0.36),
                (0.38, 0.62),
                (0.20, 0.82),
                (0.28, 0.96),
            ],
            segments=24,
            position=(-1.28, 0.26, 0.42),
            material_id="ceramic_glossy",
        )
        .add_lathe(
            "vase_right_matte",
            profile_ry=[
                (0.0, 0.0),
                (0.20, 0.0),
                (0.34, 0.30),
                (0.22, 0.62),
                (0.26, 0.74),
            ],
            segments=24,
            position=(1.22, 0.26, 0.52),
            material_id="clay_matte",
        )
        .add_sprite(
            "bush_fl",
            width=1.7,
            height=1.2,
            billboard="cylindrical",
            position=(-2.55, 0.55, 0.55),
            material_id="bush_mat",
        )
        .add_sprite(
            "bush_fr",
            width=1.8,
            height=1.25,
            billboard="cylindrical",
            position=(2.60, 0.58, 0.40),
            material_id="bush_mat",
        )
        .add_sprite(
            "bush_bl",
            width=2.3,
            height=1.55,
            billboard="cylindrical",
            position=(-3.6, 0.72, -3.5),
            material_id="bush_mat",
        )
        .add_sprite(
            "bush_br",
            width=2.3,
            height=1.55,
            billboard="cylindrical",
            position=(3.6, 0.72, -3.5),
            material_id="bush_mat",
        )
        .add_sprite(
            "bush_far_l",
            width=3.0,
            height=1.9,
            billboard="cylindrical",
            position=(-5.8, 0.85, -8.5),
            material_id="bush_mat",
        )
        .add_sprite(
            "bush_far_r",
            width=3.0,
            height=1.9,
            billboard="cylindrical",
            position=(5.8, 0.85, -8.5),
            material_id="bush_mat",
        )
    )


def main() -> None:
    sb = build_phase7_scene()
    scene_yaml = WORKSPACE / "examples" / "phase7_atmospheric_diorama.yaml"
    save_scene(sb.scene, scene_yaml)

    renderer = HeadlessRenderer()
    res = renderer.render(
        sb.scene,
        RenderConfig(width=1280, height=720, samples=4, shadows=True, base_dir=WORKSPACE),
    )
    out_png = RENDERS_DIR / "phase7_atmospheric_diorama.png"
    save_png(res.image, out_png)
    print(f"Rendered {out_png} in {res.render_ms:.1f} ms ({res.width}x{res.height})")


if __name__ == "__main__":
    main()
