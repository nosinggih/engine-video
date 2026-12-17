"""Phase 6 Showcase — Asset Pipeline (.glb import + sprite cutout) & Procedural Modeling.

Demonstrates:
1. Initializing a local asset registry (`examples/assets/phase6_demo/`).
2. Generating a multi-part stylized lantern via `lathe_profile` + `extrude_polygon`,
   exporting to `.glb`, importing & normalizing into the asset library.
3. Processing painted foliage art through `hce.assets.cutout.process_sprite_cutout`
   and registering it as a validated defringed sprite asset.
4. Authoring a hybrid diorama combining registered `.glb` assets, `bevel_box` plinth,
   `extrude_polygon` stepped stone banner, `loft_profiles` curved handle/arch,
   `lathe_profile` ceramic vase, and registered defringed billboard sprites.
5. Rendering a crisp 1280x720 headless preview PNG (`renders/phase6_asset_showcase.png`).
"""

from __future__ import annotations

import math
from pathlib import Path

from hce.api.builder import SceneBuilder
from hce.assets import (
    AssetMetadata,
    AssetRegistry,
    CutoutOptions,
    import_mesh_asset,
    init_asset_workspace,
    process_sprite_cutout,
    validate_asset,
    write_glb_mesh,
)
from hce.core.math3d import translation_matrix
from hce.export.png import save_png
from hce.geometry import (
    extrude_polygon,
    lathe_profile,
    merge_meshes,
    transform_mesh,
)
from hce.renderer.engine import HeadlessRenderer, RenderConfig
from hce.scene.io import save_scene

WORKSPACE = Path(__file__).resolve().parent.parent
ASSETS_ROOT = WORKSPACE / "examples" / "assets" / "phase6_demo"
RENDERS_DIR = WORKSPACE / "renders"


def _build_and_register_demo_assets() -> AssetRegistry:
    root = init_asset_workspace(ASSETS_ROOT)
    reg = AssetRegistry(root)

    # 1. Craft a stylized lantern mesh (lathed body + hexagonal cap) and import as normalized .glb
    body = lathe_profile(
        [
            (0.0, 0.0),
            (0.32, 0.0),
            (0.36, 0.08),
            (0.24, 0.14),
            (0.42, 0.42),
            (0.42, 0.72),
            (0.26, 0.92),
            (0.44, 0.98),
            (0.08, 1.18),
            (0.0, 1.20),
        ],
        segments=24,
    )
    hex_pts = [
        (0.48 * math.cos(math.radians(60 * k)), 0.48 * math.sin(math.radians(60 * k)))
        for k in range(6)
    ]
    base_ring = transform_mesh(
        extrude_polygon(hex_pts, depth=0.10, bevel_width=0.02, bevel_segments=2),
        translation_matrix((0.0, 0.05, 0.0)),
    )
    combined_lantern = merge_meshes([base_ring, body])

    staging_glb = root / "generated" / "raw_lantern.glb"
    write_glb_mesh(
        combined_lantern,
        staging_glb,
        name="stylized_lantern",
        base_color=(0.96, 0.76, 0.28, 1.0),
    )

    lantern_dir = root / "library" / "props" / "stylized_lantern_v1"
    meta, _info, _glb = import_mesh_asset(
        staging_glb,
        lantern_dir,
        asset_id="stylized_lantern_v1",
        name="Stylized Courtyard Lantern",
        category="props",
        style="stylized_toon",
        tags=["lantern", "prop", "courtyard", "warm"],
        target_height_m=1.15,
        pivot="bottom_center",
    )
    reg.register(lantern_dir, meta)

    # 2. Register defringed foliage sprite processed from our hybrid meadow art
    foliage_src = WORKSPACE / "examples" / "assets" / "hybrid_meadow" / "foliage_clump.png"
    sprite_dir = root / "library" / "foliage" / "meadow_bush_v1"
    sprite_dir.mkdir(parents=True, exist_ok=True)
    sprite_png = sprite_dir / "meadow_bush.png"
    process_sprite_cutout(
        foliage_src,
        sprite_png,
        CutoutOptions(threshold=32.0, feather=10.0, pad_px=6, crop_tight=True),
    )
    reg.register(
        sprite_dir,
        AssetMetadata(
            id="meadow_bush_v1",
            name="Morning Meadow Bush",
            kind="sprite",
            category="foliage",
            style="stylized_painterly",
            source="ai_generated",
            file=sprite_png.name,
            tags=["meadow", "bush", "foliage", "morning"],
            pivot="bottom_center",
            alpha_mode="cutout",
        ),
    )

    # Validate both registered assets
    for aid in ("stylized_lantern_v1", "meadow_bush_v1"):
        entry = reg.resolve_entry(aid)
        report = validate_asset(root / entry.asset_dir)
        assert report.valid, f"Asset {aid} failed validation: {report.issues}"

    return reg


def _arch_loft_rings() -> list[list[tuple[float, float, float]]]:
    """Generate a smooth semi-circular architectural arch via 3D cross-section rings."""
    rings: list[list[tuple[float, float, float]]] = []
    radius_arch = 2.15
    tube_w, tube_d = 0.16, 0.22
    steps = 16
    for s in range(steps + 1):
        theta = math.pi * (s / steps)  # 0 (right base) -> pi (left base)
        cx = radius_arch * math.cos(theta)
        cy = 0.25 + radius_arch * math.sin(theta)
        # Radial unit vector in XY plane
        rx, ry = math.cos(theta), math.sin(theta)
        ring = [
            (cx - rx * tube_w, cy - ry * tube_w, -tube_d),
            (cx + rx * tube_w, cy + ry * tube_w, -tube_d),
            (cx + rx * tube_w, cy + ry * tube_w, +tube_d),
            (cx - rx * tube_w, cy - ry * tube_w, +tube_d),
        ]
        rings.append(ring)
    return rings


def build_showcase_scene() -> SceneBuilder:
    _build_and_register_demo_assets()

    assets_rel = ASSETS_ROOT.relative_to(WORKSPACE).as_posix()
    backdrop_rel = "examples/assets/hybrid_meadow/morning_backdrop.png"

    # Stepped octagonal courtyard tile via extrude_polygon
    oct_pts = [
        (2.4 * math.cos(math.radians(45 * k + 22.5)), 2.4 * math.sin(math.radians(45 * k + 22.5)))
        for k in range(8)
    ]

    sb = (
        SceneBuilder.create(
            "phase6_asset_showcase",
            description="Phase 6 showcase: imported .glb assets, procedural modeling, and defringed sprites",
            fps=30,
            duration=3.0,
            resolution=(1280, 720),
        )
        .add_material("grass_ground", style="toon", base_color=(0.34, 0.56, 0.28, 1.0), toon_steps=3)
        .add_material("stone_warm", style="toon", base_color=(0.76, 0.72, 0.65, 1.0), toon_steps=3)
        .add_material("stone_arch", style="toon", base_color=(0.66, 0.64, 0.60, 1.0), toon_steps=3)
        .add_material(
            "lantern_gold",
            style="toon",
            base_color=(0.95, 0.74, 0.28, 1.0),
            secondary_color=(1.0, 0.92, 0.58, 1.0),
            toon_steps=4,
        )
        .add_material(
            "ceramic_teal",
            style="toon",
            base_color=(0.22, 0.64, 0.72, 1.0),
            secondary_color=(0.45, 0.86, 0.90, 1.0),
            toon_steps=4,
        )
        .add_material(
            "backdrop_mat",
            style="flat",
            base_color=(1.0, 1.0, 1.0, 1.0),
            texture_path=backdrop_rel,
            texture_wrap="clamp",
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
            color=(1.0, 0.95, 0.84, 1.0),
            direction=(-0.55, -0.85, -0.45),
            intensity=1.2,
            cast_shadows=True,
        )
        .add_light(
            "sky_fill",
            light_type="ambient",
            color=(0.72, 0.84, 1.0, 1.0),
            intensity=0.45,
        )
        .set_line_art(
            enabled=True,
            color=(0.12, 0.14, 0.18, 1.0),
            thickness=1.25,
            depth_threshold=0.07,
            normal_threshold=0.45,
        )
        .set_post_process(
            enabled=True,
            exposure=1.04,
            contrast=1.06,
            saturation=1.08,
            vignette_strength=0.14,
            bloom_strength=0.16,
            bloom_threshold=0.84,
        )
        # Background painted morning meadow backdrop
        .add_image_plane(
            "morning_backdrop",
            width=36.0,
            height=20.0,
            position=(0.0, 5.2, -14.0),
            material_id="backdrop_mat",
            outline_enabled=False,
        )
        # Ground plane
        .add_plane(
            "meadow_ground",
            width=36.0,
            depth=28.0,
            position=(0.0, 0.0, -4.0),
            material_id="grass_ground",
            outline_enabled=False,
        )
        # Extruded beveled octagonal stone dais
        .add_extrude(
            "courtyard_dais",
            points_2d=oct_pts,
            depth=0.26,
            bevel_width=0.05,
            bevel_segments=2,
            position=(0.0, 0.13, 0.0),
            material_id="stone_warm",
        )
        # Beveled central plinth
        .add_bevel_box(
            "hero_plinth",
            width=1.25,
            height=0.55,
            depth=1.25,
            bevel_radius=0.08,
            segments=3,
            position=(0.0, 0.535, 0.0),
            material_id="stone_warm",
        )
        # Imported normalized .glb lantern asset standing cleanly on the plinth (bottom_center pivot!)
        .add_asset_mesh(
            "hero_lantern",
            asset_id="stylized_lantern_v1",
            assets_root=assets_rel,
            position=(0.0, 0.81, 0.0),
            material_id="lantern_gold",
        )
        # Lofted architectural stone arch framing the lantern
        .add_loft(
            "garden_arch",
            profiles_3d=_arch_loft_rings(),
            closed_ring=True,
            cap_ends=True,
            flat_shaded=True,
            position=(0.0, 0.0, -0.75),
            material_id="stone_arch",
        )
        # Lathed ceramic pottery flanking left and right
        .add_lathe(
            "vase_left",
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
            material_id="ceramic_teal",
        )
        .add_lathe(
            "vase_right",
            profile_ry=[
                (0.0, 0.0),
                (0.20, 0.0),
                (0.32, 0.28),
                (0.18, 0.58),
                (0.24, 0.68),
            ],
            segments=24,
            position=(1.22, 0.26, 0.52),
            material_id="ceramic_teal",
        )
        # Registered defringed foliage sprites framing the courtyard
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
            width=2.1,
            height=1.45,
            billboard="cylindrical",
            position=(-3.2, 0.68, -2.2),
            material_id="bush_mat",
        )
        .add_sprite(
            "bush_br",
            width=2.1,
            height=1.45,
            billboard="cylindrical",
            position=(3.2, 0.68, -2.2),
            material_id="bush_mat",
        )
    )
    return sb


def main() -> None:
    sb = build_showcase_scene()
    scene_yaml = WORKSPACE / "examples" / "phase6_asset_showcase.yaml"
    save_scene(sb.scene, scene_yaml)

    renderer = HeadlessRenderer()
    res = renderer.render(
        sb.scene,
        RenderConfig(width=1280, height=720, samples=4, shadows=True, base_dir=WORKSPACE),
    )
    out_png = RENDERS_DIR / "phase6_asset_showcase.png"
    save_png(res.image, out_png)
    print(f"Rendered {out_png} in {res.render_ms:.1f} ms ({res.width}x{res.height})")


if __name__ == "__main__":
    main()
