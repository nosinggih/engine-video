"""Headless GPU rendering integration tests (Phase 2 acceptance verification)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from typer.testing import CliRunner

from hce.api import create_scene
from hce.cli.main import app
from hce.export import save_png
from hce.renderer import HeadlessRenderer, RenderConfig, render_preview

runner = CliRunner()


def _make_showcase_scene(texture_path: Path | None = None) -> object:
    builder = (
        create_scene("phase2_test_scene", resolution=(320, 180))
        .add_material("ground_flat", style="flat", base_color=(0.75, 0.78, 0.82, 1.0))
        .add_material("hero_toon", style="toon", base_color=(0.95, 0.42, 0.25, 1.0), toon_steps=3)
        .add_material(
            "pillar_grad",
            style="gradient",
            base_color=(0.15, 0.25, 0.65, 1.0),
            secondary_color=(0.30, 0.90, 0.85, 1.0),
        )
        .add_material(
            "glass_translucent",
            style="toon",
            base_color=(0.25, 0.85, 0.95, 1.0),
            opacity=0.45,
        )
        .add_camera("persp", projection="perspective", position=(0.0, 3.0, 6.5), target=(0, 0.8, 0))
        .add_camera(
            "ortho",
            projection="orthographic",
            position=(0.0, 3.0, 6.5),
            target=(0.0, 0.8, 0.0),
            ortho_size=6.0,
            active=False,
        )
        .add_light("sun", light_type="directional", direction=(-0.55, -1.0, -0.35), intensity=1.15)
        .add_light("sky", light_type="ambient", color=(0.65, 0.78, 0.95, 1.0), intensity=0.35)
        .add_plane("ground", width=12.0, depth=12.0, material_id="ground_flat")
        .add_cube(
            "hero_cube",
            width=1.4,
            height=1.4,
            depth=1.4,
            position=(0.0, 0.7, 0.0),
            material_id="hero_toon",
        )
        .add_cylinder(
            "grad_pillar",
            radius_top=0.4,
            radius_bottom=0.5,
            height=2.2,
            position=(-2.1, 1.1, -0.5),
            material_id="pillar_grad",
        )
        .add_sphere(
            "crystal",
            radius=0.65,
            position=(1.7, 0.9, 0.8),
            material_id="glass_translucent",
        )
    )
    if texture_path is not None:
        builder.add_material(
            "checker_tex",
            style="toon",
            base_color=(1.0, 1.0, 1.0, 1.0),
            texture_path=str(texture_path),
        )
        builder.add_cube(
            "tex_box",
            width=0.9,
            height=0.9,
            depth=0.9,
            position=(0.0, 1.85, 0.0),
            material_id="checker_tex",
        )
    return builder.scene


def _write_checker_texture(path: Path) -> Path:
    grid = np.zeros((32, 32, 4), dtype=np.uint8)
    for y in range(32):
        for x in range(32):
            on = ((x // 8) + (y // 8)) % 2 == 0
            grid[y, x] = (240, 220, 90, 255) if on else (40, 50, 140, 255)
    Image.fromarray(grid, mode="RGBA").save(path)
    return path


def test_headless_render_styles_shadows_cameras_and_determinism(tmp_path: Path) -> None:
    tex_path = _write_checker_texture(tmp_path / "checker.png")
    scene = _make_showcase_scene(texture_path=tex_path)

    renderer = HeadlessRenderer(backend="auto")
    res_shadows = renderer.render(scene, RenderConfig(width=320, height=180, shadows=True))  # type: ignore[arg-type]
    res_repeat = renderer.render(scene, RenderConfig(width=320, height=180, shadows=True))  # type: ignore[arg-type]
    res_no_shadows = renderer.render(scene, RenderConfig(width=320, height=180, shadows=False))  # type: ignore[arg-type]
    res_ortho = renderer.render(scene, RenderConfig(width=320, height=180, camera_id="ortho"))  # type: ignore[arg-type]

    assert res_shadows.image.shape == (180, 320, 4)
    assert res_shadows.image.dtype == np.uint8
    assert res_shadows.gpu.backend_type in {"D3D12", "Vulkan", "OpenGL"}
    assert len(res_shadows.framing) == 5
    assert all(f.in_frustum for f in res_shadows.framing)

    # Output image has rich non-uniform stylized content
    assert len(np.unique(res_shadows.image.reshape(-1, 4), axis=0)) > 20

    # Deterministic pixel-identical re-renders
    h1 = hashlib.sha256(res_shadows.image.tobytes()).hexdigest()
    h2 = hashlib.sha256(res_repeat.image.tobytes()).hexdigest()
    assert h1 == h2

    # Shadows genuinely darken parts of the scene compared to shadows=False
    mean_with_shadow = float(res_shadows.image[:, :, :3].mean())
    mean_no_shadow = float(res_no_shadows.image[:, :, :3].mean())
    assert mean_with_shadow < mean_no_shadow

    # Orthographic camera produces a distinct projection from perspective
    assert not np.array_equal(res_shadows.image, res_ortho.image)

    # PNG export roundtrip check
    out_png = save_png(res_shadows.image, tmp_path / "frame_0001.png")
    assert out_png.exists()
    with Image.open(out_png) as loaded:
        assert loaded.size == (320, 180)
        assert loaded.mode == "RGBA"


@pytest.mark.parametrize("backend", ["d3d12", "vulkan"])
def test_cross_backend_windows_headless_smoke(backend: str) -> None:
    scene = create_scene("backend_smoke").add_cube("box", position=(0, 0, 0)).scene
    res = render_preview(scene, width=160, height=90, backend=backend)  # type: ignore[arg-type]
    assert res.image.shape == (90, 160, 4)
    assert res.gpu.backend_type.lower() == backend


def test_cli_phase2_material_camera_light_preview_and_render_frame(tmp_path: Path) -> None:
    scene_path = tmp_path / "cli_render.yaml"
    preview_png = tmp_path / "preview.png"
    final_png = tmp_path / "final.png"

    r_create = runner.invoke(app, ["scene", "create", str(scene_path), "--name", "cli_test"])
    assert r_create.exit_code == 0
    assert (
        runner.invoke(
            app,
            [
                "material",
                "add",
                str(scene_path),
                "--id",
                "coral",
                "--style",
                "toon",
                "--color",
                "0.95,0.4,0.3,1.0",
                "--json",
            ],
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app,
            [
                "camera",
                "add",
                str(scene_path),
                "--id",
                "main",
                "--pos",
                "0,2.5,5.5",
                "--target",
                "0,0.5,0",
                "--json",
            ],
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app,
            ["light", "add", str(scene_path), "--id", "sun", "--type", "directional", "--json"],
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app,
            [
                "object",
                "add",
                str(scene_path),
                "--id",
                "ground",
                "--type",
                "plane",
                "--width",
                "10",
                "--depth",
                "10",
                "--json",
            ],
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app,
            [
                "object",
                "add",
                str(scene_path),
                "--id",
                "hero",
                "--type",
                "sphere",
                "--pos",
                "0,0.8,0",
                "--radius",
                "0.8",
                "--material",
                "coral",
                "--flat-shaded",
                "--json",
            ],
        ).exit_code
        == 0
    )

    r_prev = runner.invoke(
        app,
        [
            "preview",
            str(scene_path),
            "--out",
            str(preview_png),
            "--width",
            "320",
            "--height",
            "180",
            "--json",
        ],
    )
    assert r_prev.exit_code == 0
    prev_data = json.loads(r_prev.stdout)
    assert prev_data["ok"] is True
    assert preview_png.exists()
    assert prev_data["data"]["visible_objects_in_frustum"] == 2

    r_final = runner.invoke(
        app,
        [
            "render-frame",
            str(scene_path),
            "--out",
            str(final_png),
            "--width",
            "400",
            "--height",
            "225",
            "--json",
        ],
    )
    assert r_final.exit_code == 0
    assert final_png.exists()
