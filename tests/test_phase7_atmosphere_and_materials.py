"""Automated GPU & CLI tests for Phase 7: distance fog, normal/roughness maps, and spot lights."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from typer.testing import CliRunner

from hce.api.builder import SceneBuilder
from hce.cli.main import app
from hce.renderer.engine import HeadlessRenderer, RenderConfig
from hce.renderer.lights import resolve_lighting
from hce.scene.schema import FogConfig, LightSpec


def _write_wave_normal_map(path: Path, size: int = 128) -> Path:
    """Create a deterministic tangent-space normal map with strong sinusoidal ridges."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size * 8.0 * np.pi
    v = yy / size * 8.0 * np.pi
    nx = np.cos(u) * 0.75
    ny = np.sin(v) * 0.75
    nz = np.sqrt(np.maximum(0.05, 1.0 - np.clip(nx * nx + ny * ny, 0.0, 0.95)))
    rgb = np.stack(
        [
            np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255),
            np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255),
            np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255),
        ],
        axis=-1,
    ).astype(np.uint8)
    Image.fromarray(rgb, mode="RGB").save(path)
    return path


def _write_checker_roughness_map(path: Path, size: int = 128) -> Path:
    """Create a high-contrast roughness map (glossy 25 vs matte 245)."""
    yy, xx = np.mgrid[0:size, 0:size]
    checker = ((xx // 16 + yy // 16) % 2) == 0
    val = np.where(checker, 25, 245).astype(np.uint8)
    Image.fromarray(val, mode="L").save(path)
    return path


def test_fog_and_spot_light_schema_validation() -> None:
    with pytest.raises(ValueError):
        FogConfig(enabled=True, start=20.0, end=10.0)
    with pytest.raises(ValueError):
        LightSpec(id="bad_spot", type="spot", inner_cone_deg=40.0, outer_cone_deg=20.0)

    resolved = resolve_lighting(
        [
            LightSpec(
                id="hero_spot",
                type="spot",
                color=(1.0, 0.85, 0.5, 1.0),
                intensity=2.2,
                position=(0.0, 5.0, 0.0),
                direction=(0.0, -1.0, 0.0),
                radius=15.0,
                inner_cone_deg=15.0,
                outer_cone_deg=30.0,
            )
        ]
    )
    assert resolved.spot_intensity == pytest.approx(2.2)
    assert resolved.spot_cos_inner > resolved.spot_cos_outer
    assert resolved.spot_direction == pytest.approx((0.0, -1.0, 0.0), abs=1e-6)


def test_distance_fog_blends_far_geometry_while_preserving_backdrop() -> None:
    renderer = HeadlessRenderer()

    def _build(fog_enabled: bool) -> SceneBuilder:
        sb = (
            SceneBuilder.create("fog_test", resolution=(256, 144))
            .add_material("dark_ground", style="flat", base_color=(0.08, 0.25, 0.08, 1.0))
            .add_material(
                "sky_card", style="flat", base_color=(0.10, 0.35, 0.90, 1.0), receive_fog=True
            )
            .add_camera("cam", position=(0.0, 1.5, 4.0), target=(0.0, 1.0, -10.0))
            .add_plane(
                "ground",
                width=30.0,
                depth=40.0,
                position=(0.0, 0.0, -14.0),
                material_id="dark_ground",
            )
            .add_image_plane(
                "backdrop",
                width=40.0,
                height=16.0,
                position=(0.0, 8.0, -24.0),
                material_id="sky_card",
            )
        )
        if fog_enabled:
            sb.set_fog(
                enabled=True,
                mode="linear",
                color=(0.95, 0.92, 0.82, 1.0),
                start=4.0,
                end=16.0,
                affect_backdrops=False,
            )
        return sb

    cfg = RenderConfig(width=256, height=144, samples=1)
    img_no_fog = renderer.render(_build(False).scene, cfg).image
    img_fog = renderer.render(_build(True).scene, cfg).image

    # Far horizon ground pixels (just below horizon ~row 80) brighten strongly with fog
    ground_no_fog = img_no_fog[82:96, 80:176, :3].astype(np.float32).mean()
    ground_fog = img_fog[82:96, 80:176, :3].astype(np.float32).mean()
    assert ground_fog > ground_no_fog + 70.0

    # Backdrop sky pixels (upper rows 10..30) must remain un-fogged because affect_backdrops=False
    sky_diff = np.abs(
        img_fog[10:30, 80:176, :3].astype(np.float32)
        - img_no_fog[10:30, 80:176, :3].astype(np.float32)
    ).mean()
    assert sky_diff < 2.0


def test_normal_map_roughness_and_spot_light_gpu_render(tmp_path: Path) -> None:
    normal_path = _write_wave_normal_map(tmp_path / "wave_nrm.png")
    rough_path = _write_checker_roughness_map(tmp_path / "checker_rough.png")

    renderer = HeadlessRenderer()

    def _render_sphere(
        *,
        use_normal: bool,
        roughness: float,
        use_rough_map: bool,
        use_spot: bool,
    ) -> np.ndarray:
        sb = (
            SceneBuilder.create("mat_test", resolution=(256, 256))
            .add_material(
                "sphere_mat",
                style="toon",
                base_color=(0.25, 0.45, 0.72, 1.0),
                toon_steps=4,
                normal_map_path=str(normal_path) if use_normal else None,
                normal_strength=1.4,
                roughness=roughness,
                roughness_map_path=str(rough_path) if use_rough_map else None,
            )
            .add_camera("cam", position=(0.0, 0.2, 3.2), target=(0.0, 0.0, 0.0))
            .add_light("sun", light_type="directional", direction=(-0.4, -0.7, -0.6), intensity=0.9)
            .add_light("amb", light_type="ambient", color=(0.5, 0.55, 0.65, 1.0), intensity=0.25)
            .add_sphere("hero", radius=1.0, segments=32, rings=24, material_id="sphere_mat")
        )
        if use_spot:
            sb.add_light(
                "accent_spot",
                light_type="spot",
                color=(1.0, 0.75, 0.25, 1.0),
                intensity=2.4,
                position=(0.8, 1.4, 2.2),
                direction=(-0.35, -0.6, -0.95),
                radius=12.0,
                inner_cone_deg=14.0,
                outer_cone_deg=26.0,
            )
        cfg = RenderConfig(width=256, height=256, samples=4, base_dir=tmp_path)
        res = renderer.render(sb.scene, cfg)
        return res.image

    img_plain = _render_sphere(use_normal=False, roughness=0.5, use_rough_map=False, use_spot=False)
    img_normal = _render_sphere(use_normal=True, roughness=0.5, use_rough_map=False, use_spot=False)
    img_glossy = _render_sphere(
        use_normal=False, roughness=0.10, use_rough_map=False, use_spot=False
    )
    img_matte = _render_sphere(
        use_normal=False, roughness=0.95, use_rough_map=False, use_spot=False
    )
    img_roughmap = _render_sphere(
        use_normal=False, roughness=0.95, use_rough_map=True, use_spot=False
    )
    img_spot = _render_sphere(use_normal=False, roughness=0.35, use_rough_map=False, use_spot=True)

    # Normal map produces clear visible shading relief
    diff_normal = np.abs(img_normal.astype(np.float32) - img_plain.astype(np.float32)).mean()
    assert diff_normal > 2.5

    # Glossy sphere has higher peak specular intensity than matte sphere
    assert float(img_glossy[:, :, :3].max()) > float(img_matte[:, :, :3].max()) + 10.0

    # Roughness map alters specular response relative to uniform matte roughness
    diff_rough = np.abs(img_roughmap.astype(np.float32) - img_matte.astype(np.float32)).mean()
    assert diff_rough > 0.3

    # Warm spot light visibly brightens the hero sphere
    spot_r = float(img_spot[:, :, 0].astype(np.float32).mean())
    plain_r = float(img_plain[:, :, 0].astype(np.float32).mean())
    assert spot_r > plain_r + 8.0


def test_cli_fog_spot_and_material_maps(tmp_path: Path) -> None:
    runner = CliRunner()
    scene_file = tmp_path / "phase7_cli.yaml"

    assert runner.invoke(app, ["scene", "create", str(scene_file)]).exit_code == 0

    r_mat = runner.invoke(
        app,
        [
            "material",
            "add",
            str(scene_file),
            "--id",
            "stone",
            "--roughness",
            "0.82",
            "--normal-strength",
            "1.2",
            "--texture-wrap",
            "clamp",
            "--json",
        ],
    )
    assert r_mat.exit_code == 0, r_mat.output
    assert json.loads(r_mat.output)["ok"] is True

    r_spot = runner.invoke(
        app,
        [
            "light",
            "add",
            str(scene_file),
            "--id",
            "stage_spot",
            "--type",
            "spot",
            "--pos",
            "0,5,2",
            "--dir",
            "0,-1,-0.3",
            "--inner-cone",
            "14",
            "--outer-cone",
            "28",
            "--intensity",
            "1.8",
            "--json",
        ],
    )
    assert r_spot.exit_code == 0, r_spot.output
    assert json.loads(r_spot.output)["data"]["type"] == "spot"

    r_fog = runner.invoke(
        app,
        [
            "style",
            "fog",
            str(scene_file),
            "--enable",
            "--mode",
            "exp2",
            "--color",
            "0.92,0.90,0.82,1.0",
            "--start",
            "8",
            "--end",
            "40",
            "--density",
            "0.04",
            "--height-falloff",
            "0.2",
            "--json",
        ],
    )
    assert r_fog.exit_code == 0, r_fog.output
    fog_data = json.loads(r_fog.output)["data"]
    assert fog_data["enabled"] is True
    assert fog_data["mode"] == "exp2"
