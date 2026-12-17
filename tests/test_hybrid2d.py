"""Phase 4 unit and GPU integration tests for Hybrid 2D/3D composition and stylized line-art."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw
from typer.testing import CliRunner

from hce.api import create_scene
from hce.cli.main import app
from hce.core.math3d import compose_trs
from hce.hybrid2d import (
    billboard_world_matrix,
    composite_hybrid_layers,
    create_image_plane,
    create_stroke_3d_mesh,
    render_2d_layer,
)
from hce.renderer import HeadlessRenderer, RenderConfig
from hce.scene import (
    Circle2DElement,
    Image2DElement,
    Layer2DSpec,
    Line2DElement,
    Rect2DElement,
    Text2DElement,
)

runner = CliRunner()


def _create_star_sprite_png(path: Path) -> Path:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pts = []
    for i in range(10):
        ang = math.radians(i * 36 - 90)
        r = 26.0 if i % 2 == 0 else 11.0
        pts.append((32.0 + r * math.cos(ang), 32.0 + r * math.sin(ang)))
    draw.polygon(pts, fill=(255, 235, 80, 255), outline=(30, 25, 45, 255))
    img.save(path)
    return path


def test_world_2d_geometry_and_billboard_orientation() -> None:
    plane = create_image_plane(2.0, 1.0)
    assert plane.vertex_count == 4
    assert plane.triangle_count == 2

    pts = [(math.cos(a), 0.5 + 0.1 * a, math.sin(a)) for a in np.linspace(0, math.pi * 2, 16)]
    stroke_open = create_stroke_3d_mesh(pts, width=0.08, closed=False, radial_segments=6)
    stroke_closed = create_stroke_3d_mesh(pts, width=0.08, closed=True, radial_segments=6)
    assert stroke_open.triangle_count > 100
    assert stroke_closed.triangle_count > 100

    # Billboard +Z forward column must point directly from sprite position toward camera
    mat = compose_trs(position=(1.0, 1.0, 0.0), scale=(2.0, 2.0, 1.0))
    cam_pos = (4.0, 5.0, 4.0)
    bb = billboard_world_matrix(mat, cam_pos, mode="spherical")
    fwd = bb[:3, 2]
    expected = np.array([3.0, 4.0, 4.0], dtype=np.float64)
    expected = expected / np.linalg.norm(expected)
    np.testing.assert_allclose(fwd, expected, atol=1e-6)


def test_pycairo_2d_layer_and_premultiplied_compositing(tmp_path: Path) -> None:
    badge_png = _create_star_sprite_png(tmp_path / "star.png")
    layer = Layer2DSpec(
        id="hud",
        placement="foreground",
        elements=[
            Rect2DElement(
                x=0.05,
                y=0.05,
                width=0.4,
                height=0.2,
                corner_radius=0.02,
                fill_color=(0.1, 0.12, 0.2, 0.8),
                stroke_color=(0.4, 0.9, 0.9, 1.0),
                stroke_width=0.008,
            ),
            Circle2DElement(cx=0.8, cy=0.2, radius=0.08, fill_color=(1.0, 0.5, 0.2, 0.9)),
            Line2DElement(
                points=[(0.1, 0.8), (0.5, 0.85), (0.9, 0.78)],
                color=(1.0, 1.0, 1.0, 1.0),
                stroke_width=0.01,
            ),
            Text2DElement(text="HCE 2D", x=0.08, y=0.17, font_size=0.06, color=(1, 1, 1, 1)),
            Image2DElement(path=str(badge_png), x=0.75, y=0.6, width=0.15, height=0.25),
        ],
    )
    rendered_2d = render_2d_layer(layer, 320, 180)
    assert rendered_2d.shape == (180, 320, 4)
    assert int(rendered_2d[:, :, 3].max()) == 255

    # Premultiplied compositing check: semi-transparent white over solid white must remain white
    white_3d = np.full((180, 320, 4), 255, dtype=np.uint8)
    half_white_fg = np.full((180, 320, 4), 128, dtype=np.uint8)  # premul (0.5, 0.5, 0.5, 0.5)
    comp = composite_hybrid_layers(white_3d, foreground_layers_premul=[half_white_fg])
    assert int(comp[:, :, :3].min()) >= 253  # zero dark fringe!


@pytest.mark.parametrize("backend", ["d3d12", "vulkan"])
def test_gpu_stylized_line_art_and_full_hybrid_2d_3d_scene(tmp_path: Path, backend: str) -> None:
    star_png = _create_star_sprite_png(tmp_path / "star_sprite.png")
    helix_pts = [
        (1.3 * math.cos(a), 0.3 + 0.16 * a, 1.3 * math.sin(a))
        for a in np.linspace(0.0, math.pi * 2.2, 24)
    ]

    builder = (
        create_scene("hybrid_test", resolution=(320, 180))
        .add_material("coral", style="toon", base_color=(0.95, 0.45, 0.32, 1.0))
        .add_material("ink_gold", style="flat", base_color=(1.0, 0.85, 0.25, 1.0))
        .add_material("star_mat", style="flat", base_color=(1, 1, 1, 1), texture_path=str(star_png))
        .add_camera("cam", position=(0.0, 2.2, 5.8), target=(0.0, 0.9, 0.0))
        .add_cube(
            "hero",
            width=1.4,
            height=1.4,
            depth=1.4,
            position=(0.0, 0.8, 0.0),
            material_id="coral",
        )
        .add_stroke_3d("gp_ribbon", helix_pts, width=0.08, material_id="ink_gold")
        .add_sprite(
            "star_billboard",
            width=0.9,
            height=0.9,
            position=(1.8, 1.4, 0.5),
            material_id="star_mat",
        )
        .add_image_plane(
            "bg_card",
            width=1.2,
            height=1.2,
            position=(-1.8, 1.0, -0.5),
            material_id="star_mat",
        )
    )

    renderer = HeadlessRenderer(backend=backend)  # type: ignore[arg-type]

    # 1. Compare without line-art vs with line-art (screen-space + inverted hull)
    res_no_la = renderer.render(builder.scene, RenderConfig(width=320, height=180, samples=4))
    builder.set_line_art(enabled=True, thickness=1.8, use_inverted_hull=True, hull_width=0.025)
    res_with_la = renderer.render(builder.scene, RenderConfig(width=320, height=180, samples=4))
    assert not np.array_equal(res_no_la.image, res_with_la.image)
    # Dark ink outlines reduce mean brightness slightly compared to unlined render
    assert float(res_with_la.image[:, :, :3].mean()) < float(res_no_la.image[:, :, :3].mean())

    # 2. Add background 2D vector backdrop + foreground 2D overlay & verify hybrid composition
    builder.add_2d_layer(
        "bg_sky",
        placement="background",
        elements=[
            Rect2DElement(x=0.0, y=0.0, width=1.0, height=1.0, fill_color=(0.12, 0.16, 0.28, 1.0)),
            Circle2DElement(cx=0.5, cy=0.45, radius=0.32, fill_color=(0.98, 0.65, 0.35, 1.0)),
        ],
    ).add_2d_layer(
        "fg_hud",
        placement="foreground",
        elements=[
            Rect2DElement(x=0.0, y=0.0, width=1.0, height=0.08, fill_color=(0.04, 0.05, 0.08, 1.0)),
            Text2DElement(text="HYBRID TEST", x=0.5, y=0.06, font_size=0.05, align="center"),
        ],
    )
    res_hybrid = renderer.render(builder.scene, RenderConfig(width=320, height=180, samples=4))
    assert res_hybrid.image.shape == (180, 320, 4)
    assert not np.array_equal(res_with_la.image, res_hybrid.image)
    # Top letterbox bar pixel (0, 0) must reflect the dark foreground 2D layer
    assert int(res_hybrid.image[2, 2, 0]) < 25


def test_cli_phase4_style_layer2d_and_stroke3d(tmp_path: Path) -> None:
    scene_path = tmp_path / "cli_hybrid.yaml"
    out_png = tmp_path / "hybrid.png"

    assert runner.invoke(app, ["scene", "create", str(scene_path)]).exit_code == 0
    assert (
        runner.invoke(
            app,
            ["object", "add", str(scene_path), "--id", "box", "--type", "cube", "--pos", "0,0.6,0"],
        ).exit_code
        == 0
    )
    r_stroke = runner.invoke(
        app,
        [
            "object",
            "add",
            str(scene_path),
            "--id",
            "ribbon",
            "--type",
            "stroke_3d",
            "--points",
            "-1.2,0.5,0;0,1.6,0.5;1.2,0.5,0",
            "--stroke-width",
            "0.08",
            "--json",
        ],
    )
    assert r_stroke.exit_code == 0

    r_la = runner.invoke(
        app,
        [
            "style",
            "line-art",
            str(scene_path),
            "--enable",
            "--thickness",
            "1.6",
            "--json",
        ],
    )
    assert r_la.exit_code == 0
    assert json.loads(r_la.stdout)["data"]["enabled"] is True

    r_l2d = runner.invoke(
        app,
        [
            "layer2d",
            "add",
            str(scene_path),
            "--id",
            "title_hud",
            "--placement",
            "foreground",
            "--text",
            "HCE PHASE 4",
            "--x",
            "0.05",
            "--y",
            "0.12",
            "--json",
        ],
    )
    assert r_l2d.exit_code == 0

    r_list = runner.invoke(app, ["layer2d", "list", str(scene_path), "--json"])
    assert r_list.exit_code == 0
    assert len(json.loads(r_list.stdout)["data"]["layers_2d"]) == 1

    r_render = runner.invoke(
        app,
        [
            "render-frame",
            str(scene_path),
            "--out",
            str(out_png),
            "--width",
            "320",
            "--height",
            "180",
            "--json",
        ],
    )
    assert r_render.exit_code == 0
    assert out_png.exists()
