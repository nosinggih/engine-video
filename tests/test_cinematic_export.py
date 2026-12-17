"""Phase 5 tests: post-processing, camera choreography, shot sequencing, and FFmpeg MP4 export."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from hce.api import create_scene
from hce.cli.main import app
from hce.core.errors import ExportError
from hce.core.math3d import AABB
from hce.export import export_video, probe_video_metadata
from hce.renderer import (
    HeadlessRenderer,
    RenderConfig,
    apply_post_process,
    compute_framing_camera,
    resolve_active_shot,
)
from hce.scene import KeyframeSpec, PostProcessConfig, ShotSpec

runner = CliRunner()


def test_post_processing_bloom_vignette_and_fade_black() -> None:
    # Dark frame with a bright central patch
    img = np.full((120, 160, 4), 255, dtype=np.uint8)
    img[:, :, :3] = 20
    img[50:70, 70:90, :3] = 250

    cfg_bloom = PostProcessConfig(enabled=True, bloom_strength=0.8, bloom_threshold=0.7)
    bloomed = apply_post_process(img, cfg_bloom)
    # Pixels immediately outside the bright box should pick up warm glow
    assert int(bloomed[47, 80, 0]) > int(img[47, 80, 0])

    cfg_vig = PostProcessConfig(enabled=True, vignette_strength=0.7)
    uniform = np.full((120, 160, 4), 200, dtype=np.uint8)
    uniform[:, :, 3] = 255
    vignetted = apply_post_process(uniform, cfg_vig)
    assert int(vignetted[0, 0, 0]) < int(vignetted[60, 80, 0]) - 40

    faded = apply_post_process(uniform, PostProcessConfig(enabled=False), fade_black=0.5)
    assert int(faded[60, 80, 0]) == pytest.approx(100, abs=2)


def test_camera_choreography_framing_and_shot_sequencing() -> None:
    pos, target = compute_framing_camera(AABB((-2.0, 0.0, -2.0), (2.0, 3.0, 2.0)))
    assert target == pytest.approx((0.0, 1.5, 0.0))
    assert float(np.linalg.norm(np.array(pos) - np.array(target))) > 3.0

    shots = [
        ShotSpec(id="s1", camera_id="wide", start_time=0.0, end_time=1.0),
        ShotSpec(
            id="s2",
            camera_id="close",
            start_time=1.0,
            end_time=2.0,
            transition="fade_black",
            transition_duration=0.2,
        ),
    ]
    sh_a, fade_a = resolve_active_shot(shots, 0.5)
    assert sh_a is not None and sh_a.camera_id == "wide" and fade_a == 0.0

    sh_b, fade_b = resolve_active_shot(shots, 1.05)
    assert sh_b is not None and sh_b.camera_id == "close" and 0.5 < fade_b < 1.0

    sh_mid, fade_mid = resolve_active_shot(shots, 1.5)
    assert sh_mid is not None and sh_mid.camera_id == "close" and fade_mid == 0.0


def test_multi_shot_render_and_ffmpeg_mp4_export(tmp_path: Path) -> None:
    builder = (
        create_scene("phase5_video_test", fps=12, duration=1.0, resolution=(320, 180))
        .add_material("coral", style="toon", base_color=(0.95, 0.45, 0.3, 1.0))
        .add_camera("cam_wide", position=(0.0, 3.0, 7.0), target=(0.0, 0.6, 0.0))
        .add_camera("cam_close", position=(2.5, 1.5, 2.8), target=(0.0, 0.6, 0.0), active=False)
        .add_plane("floor", width=10.0, depth=10.0)
        .add_cube("hero", position=(0.0, 0.6, 0.0), material_id="coral")
        .animate_object(
            "hero",
            "rotation",
            [
                KeyframeSpec(time=0.0, value=(0.0, 0.0, 0.0)),
                KeyframeSpec(time=1.0, value=(0.0, 180.0, 0.0), interpolation="slerp"),
            ],
        )
        .orbit_camera("cam_wide", center=(0.0, 0.6, 0.0), radius=6.5, start_time=0.0, end_time=0.5)
        .dolly_camera(
            "cam_close",
            start_pos=(2.8, 1.6, 3.2),
            end_pos=(1.8, 1.2, 2.2),
            start_target=(0.0, 0.6, 0.0),
            end_target=(0.0, 0.7, 0.0),
            start_time=0.5,
            end_time=1.0,
        )
        .add_shot("shot_1", camera_id="cam_wide", start_time=0.0, end_time=0.5)
        .add_shot(
            "shot_2",
            camera_id="cam_close",
            start_time=0.5,
            end_time=1.0,
            transition="fade_black",
            transition_duration=0.1,
        )
        .set_line_art(enabled=True, thickness=1.5)
        .set_post_process(enabled=True, vignette_strength=0.25, bloom_strength=0.2)
    )

    renderer = HeadlessRenderer(backend="auto")
    # Confirm shot switch selects cam_wide at t=0.2 and cam_close at t=0.75
    r1 = renderer.render(builder.scene, RenderConfig(width=320, height=180, samples=1, time=0.2))
    r2 = renderer.render(builder.scene, RenderConfig(width=320, height=180, samples=1, time=0.75))
    assert r1.camera_id == "cam_wide"
    assert r2.camera_id == "cam_close"
    assert not np.array_equal(r1.image, r2.image)

    # Full streaming FFmpeg MP4 export + keep_frames verification
    mp4_path = tmp_path / "short.mp4"
    frames_dir = tmp_path / "kept_frames"
    res = export_video(
        builder.scene,
        mp4_path,
        fps=12,
        width=320,
        height=180,
        samples=1,
        keep_frames_dir=frames_dir,
        renderer=renderer,
    )
    assert mp4_path.exists()
    assert res.file_size_bytes > 1000
    assert res.frame_count == 12
    assert len(list(frames_dir.glob("*.png"))) == 12

    # Verify via ffprobe that FFmpeg wrote a valid H.264 yuv420p stream
    probe = probe_video_metadata(mp4_path)
    assert probe is not None
    vstream = probe["streams"][0]
    assert vstream["codec_name"] == "h264"
    assert vstream["pix_fmt"] == "yuv420p"
    assert int(vstream["width"]) == 320
    assert int(vstream["height"]) == 180

    # Odd dimensions must raise clean ExportError
    with pytest.raises(ExportError):
        export_video(builder.scene, tmp_path / "odd.mp4", width=321, height=180, renderer=renderer)


def test_cli_phase5_shot_postprocess_and_export(tmp_path: Path) -> None:
    scene_path = tmp_path / "cli_movie.yaml"
    mp4_out = tmp_path / "movie.mp4"

    r_c = runner.invoke(
        app,
        ["scene", "create", str(scene_path), "--duration", "0.5", "--fps", "10", "--json"],
    )
    assert r_c.exit_code == 0
    assert (
        runner.invoke(
            app, ["camera", "add", str(scene_path), "--id", "cam1", "--pos", "0,2,5"]
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app, ["object", "add", str(scene_path), "--id", "cube", "--type", "cube"]
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app,
            [
                "animate",
                "add",
                str(scene_path),
                "--target",
                "cube",
                "--property",
                "rotation",
                "--keyframes",
                "0:0,0,0;0.5:0,90,0",
                "--interpolation",
                "slerp",
            ],
        ).exit_code
        == 0
    )

    r_shot = runner.invoke(
        app,
        [
            "shot",
            "add",
            str(scene_path),
            "--id",
            "opening",
            "--camera",
            "cam1",
            "--start",
            "0.0",
            "--end",
            "0.5",
            "--transition",
            "fade_black",
            "--transition-duration",
            "0.1",
            "--json",
        ],
    )
    assert r_shot.exit_code == 0

    r_pp = runner.invoke(
        app,
        [
            "style",
            "post-process",
            str(scene_path),
            "--enable",
            "--vignette",
            "0.25",
            "--bloom",
            "0.2",
            "--json",
        ],
    )
    assert r_pp.exit_code == 0

    r_exp = runner.invoke(
        app,
        [
            "export",
            str(scene_path),
            "--out",
            str(mp4_out),
            "--width",
            "320",
            "--height",
            "180",
            "--samples",
            "1",
            "--json",
        ],
    )
    assert r_exp.exit_code == 0
    payload = json.loads(r_exp.stdout)
    assert payload["ok"] is True
    assert payload["data"]["frame_count"] == 5
    assert mp4_out.exists()
