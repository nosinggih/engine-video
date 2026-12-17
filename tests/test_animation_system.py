"""Phase 3 integration and acceptance tests for deterministic animation & sequence export."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from typer.testing import CliRunner

from hce.api import create_scene, load_scene
from hce.cli.main import app
from hce.export import render_image_sequence
from hce.renderer import HeadlessRenderer, RenderConfig, render_contact_sheet
from hce.scene import (
    AnticipationModifierSpec,
    KeyframeSpec,
    OscillationModifierSpec,
    OverlapDelayModifierSpec,
    PosterizeTimeModifierSpec,
    SpringFollowThroughModifierSpec,
    SquashStretchModifierSpec,
)

runner = CliRunner()


def _build_animated_scene() -> object:
    builder = (
        create_scene("phase3_anim_test", fps=15, duration=2.0, resolution=(240, 135))
        .add_material("coral", style="toon", base_color=(0.95, 0.42, 0.30, 1.0))
        .add_material("gold", style="toon", base_color=(0.98, 0.78, 0.25, 1.0))
        .add_camera("main", position=(0.0, 2.5, 6.5), target=(0.0, 0.8, 0.0))
        .add_plane("floor", width=10.0, depth=10.0)
        .add_cube("hero", position=(-2.0, 0.5, 0.0), material_id="coral")
        .add_cone("crown", parent_id="hero", position=(0.0, 1.0, 0.0), material_id="gold")
        .add_sphere("orb", position=(2.0, 1.0, 0.0), material_id="gold")
        .animate_object(
            "hero",
            "position",
            [
                KeyframeSpec(time=0.35, value=(-2.0, 0.5, 0.0)),
                KeyframeSpec(
                    time=1.35,
                    value=(2.0, 0.5, 0.0),
                    interpolation="arc",
                    arc_height=2.0,
                    easing="ease_in_out_cubic",
                ),
            ],
            modifiers=[
                AnticipationModifierSpec(duration=0.25, strength=0.45),
                SpringFollowThroughModifierSpec(stiffness=18.0, damping_ratio=0.45),
                SquashStretchModifierSpec(intensity=0.35, max_stretch=1.45, preserve_volume=True),
            ],
        )
        .animate_object(
            "crown",
            "rotation",
            [
                KeyframeSpec(time=0.35, value=(0.0, 0.0, 0.0)),
                KeyframeSpec(time=1.35, value=(0.0, 180.0, 0.0), interpolation="slerp"),
            ],
            modifiers=[OverlapDelayModifierSpec(delay=0.15)],
        )
        .animate_object(
            "orb",
            "position",
            [KeyframeSpec(time=0.0, value=(2.0, 1.0, 0.0))],
            modifiers=[
                OscillationModifierSpec(axis=(0.0, 1.0, 0.0), amplitude=0.35, frequency=1.5),
                PosterizeTimeModifierSpec(hold_frames=2),
            ],
        )
        .animate_camera(
            "main",
            "position",
            [
                KeyframeSpec(time=0.0, value=(-1.0, 2.5, 6.5)),
                KeyframeSpec(time=2.0, value=(1.0, 2.8, 6.0), easing="ease_in_out_sine"),
            ],
        )
    )
    return builder


def test_deterministic_random_seek_and_modifiers(tmp_path: Path) -> None:
    builder = _build_animated_scene()
    yaml_path = tmp_path / "anim.yaml"
    builder.save(yaml_path)  # type: ignore[attr-defined]
    scene = load_scene(yaml_path)

    # Arbitrary timestamp seeks in shuffled order must match sequential evaluation bit-for-bit
    times = [0.0, 0.225, 0.85, 1.45, 2.0]
    seq_evals = {t: scene.evaluate(t).to_summary_dict() for t in times}
    for t in reversed(times):
        assert scene.evaluate(t).to_summary_dict() == seq_evals[t]

    # Anticipation pulls hero slightly left (< -2.0) around t=0.225s before jump starts at 0.35s
    assert scene.evaluate(0.225).objects["hero"].world_position[0] < -2.05

    # Mid-jump arc lifts hero above y=1.5 and stretches scale while preserving volume
    mid_hero = scene.evaluate(0.85).objects["hero"]
    assert mid_hero.world_position[1] > 1.5
    sx, sy, sz = mid_hero.local_transform.scale
    assert sx * sy * sz == pytest.approx(1.0, abs=1e-6)
    assert max(sx, sy, sz) > 1.05

    # Crown follows hero parent position while lagging rotation due to overlap_delay
    crown_early = scene.evaluate(0.42).objects["crown"]
    assert crown_early.local_transform.rotation == pytest.approx((0.0, 0.0, 0.0), abs=1e-5)

    # Animated camera moves between t=0 and t=2
    cam_start = scene.evaluate(0.0).cameras["main"].position
    cam_end = scene.evaluate(2.0).cameras["main"].position
    assert cam_start[0] < 0.0 and cam_end[0] > 0.0


def test_contact_sheet_and_deterministic_png_sequence(tmp_path: Path) -> None:
    builder = _build_animated_scene()
    scene = builder.scene  # type: ignore[attr-defined]
    renderer = HeadlessRenderer(backend="auto")

    # Multi-keyframe contact sheet
    sheet = render_contact_sheet(
        scene,
        count=6,
        tile_width=160,
        tile_height=90,
        cols=3,
        samples=1,
        renderer=renderer,
    )
    assert sheet.rows == 2 and sheet.cols == 3
    assert len(sheet.timestamps) == 6
    assert sheet.image.shape == (sheet.height, sheet.width, 4)

    # Render a 5-frame PNG sequence twice and confirm bit-identical PNGs
    dir_a = tmp_path / "seq_a"
    dir_b = tmp_path / "seq_b"
    res_a = render_image_sequence(
        scene, dir_a, start_frame=0, end_frame=4, width=160, height=90, samples=1, renderer=renderer
    )
    res_b = render_image_sequence(
        scene, dir_b, start_frame=0, end_frame=4, width=160, height=90, samples=1, renderer=renderer
    )
    assert res_a.frame_count == 5
    for pa, pb in zip(res_a.frame_paths, res_b.frame_paths, strict=True):
        assert pa.exists()
        ha = hashlib.sha256(pa.read_bytes()).hexdigest()
        hb = hashlib.sha256(pb.read_bytes()).hexdigest()
        assert ha == hb

    # Verify animation actually changes rendered pixels across frames
    f0 = np.asarray(Image.open(res_a.frame_paths[0]))
    f4 = np.asarray(Image.open(res_a.frame_paths[4]))
    assert not np.array_equal(f0, f4)

    # Verify animated camera renders distinct frame at t=0 vs t=2
    r0 = renderer.render(scene, RenderConfig(width=160, height=90, samples=1, time=0.0))
    r2 = renderer.render(scene, RenderConfig(width=160, height=90, samples=1, time=2.0))
    assert not np.array_equal(r0.image, r2.image)


def test_cli_phase3_animate_eval_contact_sheet_and_render(tmp_path: Path) -> None:
    scene_path = tmp_path / "cli_anim.yaml"
    sheet_png = tmp_path / "sheet.png"
    seq_dir = tmp_path / "frames"

    r_sc = runner.invoke(app, ["scene", "create", str(scene_path), "--duration", "1.0"])
    assert r_sc.exit_code == 0
    r_obj = runner.invoke(
        app,
        [
            "object",
            "add",
            str(scene_path),
            "--id",
            "mover",
            "--type",
            "cube",
            "--pos",
            "-1,0.5,0",
        ],
    )
    assert r_obj.exit_code == 0
    r_anim = runner.invoke(
        app,
        [
            "animate",
            "add",
            str(scene_path),
            "--target",
            "mover",
            "--property",
            "position",
            "--keyframes",
            "0.2:-1,0.5,0;0.8:2,0.5,0",
            "--interpolation",
            "arc",
            "--arc-height",
            "1.5",
            "--easing",
            "ease_in_out_cubic",
            "--anticipation",
            "0.15:0.3",
            "--spring",
            "18:0.45",
            "--squash-stretch",
            "0.25",
            "--json",
        ],
    )
    assert r_anim.exit_code == 0
    assert json.loads(r_anim.stdout)["data"]["modifier_count"] == 3

    r_eval = runner.invoke(app, ["eval", str(scene_path), "--time", "0.5", "--json"])
    assert r_eval.exit_code == 0
    eval_data = json.loads(r_eval.stdout)["data"]
    assert eval_data["objects"][0]["world_position"][1] > 1.2

    r_sheet = runner.invoke(
        app,
        [
            "preview",
            str(scene_path),
            "--out",
            str(sheet_png),
            "--contact-sheet",
            "4",
            "--cols",
            "2",
            "--width",
            "160",
            "--height",
            "90",
            "--json",
        ],
    )
    assert r_sheet.exit_code == 0
    assert sheet_png.exists()
    assert json.loads(r_sheet.stdout)["data"]["mode"] == "contact_sheet"

    r_seq = runner.invoke(
        app,
        [
            "render",
            str(scene_path),
            "--out-dir",
            str(seq_dir),
            "--start-frame",
            "0",
            "--end-frame",
            "3",
            "--fps",
            "10",
            "--width",
            "160",
            "--height",
            "90",
            "--samples",
            "1",
            "--json",
        ],
    )
    assert r_seq.exit_code == 0
    seq_data = json.loads(r_seq.stdout)["data"]
    assert seq_data["frame_count"] == 4
    assert len(list(seq_dir.glob("*.png"))) == 4
