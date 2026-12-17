"""End-to-end Phase 1 acceptance tests for the Python API and `hce` CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from hce.api import create_scene, init_project, load_scene
from hce.cli.main import app

runner = CliRunner()


def test_python_api_phase1_acceptance(tmp_path: Path) -> None:
    """Acceptance: AI Agent creates a multi-object hierarchical scene via API, saves & reloads."""
    manifest_path, manifest = init_project(tmp_path / "demo_proj", name="demo_proj")
    assert manifest_path.exists()
    assert manifest.name == "demo_proj"

    scene_file = tmp_path / "demo_proj" / "scenes" / "hero.yaml"
    builder = (
        create_scene("hero_scene", fps=30, duration=5.0)
        .add_material("toon_orange", style="toon", base_color=(0.95, 0.45, 0.15, 1.0))
        .add_camera("main", position=(0.0, 3.0, 7.0), target=(0.0, 1.0, 0.0))
        .add_plane("ground", width=12.0, depth=12.0)
        .add_group("robot_root", position=(1.0, 0.0, 0.0), rotation=(0.0, 45.0, 0.0))
        .add_cube(
            "robot_body",
            width=1.0,
            height=1.4,
            depth=0.8,
            parent_id="robot_root",
            position=(0.0, 0.7, 0.0),
            material_id="toon_orange",
        )
        .add_sphere(
            "robot_head",
            radius=0.45,
            flat_shaded=True,
            parent_id="robot_body",
            position=(0.0, 1.15, 0.0),
            material_id="toon_orange",
        )
        .add_cone(
            "antenna",
            radius=0.1,
            height=0.4,
            parent_id="robot_head",
            position=(0.0, 0.65, 0.0),
        )
        .add_procedural_wave("backdrop_wave", position=(0.0, 0.0, -4.0))
    )

    builder.save(scene_file)
    assert scene_file.exists()

    reloaded = load_scene(scene_file)
    evaluated = reloaded.evaluate(time=0.0)
    assert len(evaluated.objects) == 6
    assert evaluated.objects["robot_head"].world_position == pytest.approx((1.0, 1.85, 0.0))
    assert evaluated.total_triangles > 100
    assert evaluated.world_bounds is not None


def test_cli_phase1_acceptance_json_workflow(tmp_path: Path) -> None:
    """Acceptance: AI Agent creates a project and multi-object scene purely via `hce` CLI."""
    proj_dir = tmp_path / "agent_project"
    scene_path = proj_dir / "scenes" / "intro.json"

    r_info = runner.invoke(app, ["info", "--json"])
    assert r_info.exit_code == 0
    assert json.loads(r_info.stdout)["ok"] is True

    r_init = runner.invoke(app, ["init", str(proj_dir), "--name", "agent_project", "--json"])
    assert r_init.exit_code == 0
    assert (proj_dir / "hce.project.json").exists()

    r_create = runner.invoke(
        app,
        ["scene", "create", str(scene_path), "--name", "intro", "--fps", "30", "--json"],
    )
    assert r_create.exit_code == 0
    assert scene_path.exists()

    r_add_root = runner.invoke(
        app,
        [
            "object",
            "add",
            str(scene_path),
            "--id",
            "rig_root",
            "--type",
            "group",
            "--pos",
            "2,0,0",
            "--json",
        ],
    )
    assert r_add_root.exit_code == 0

    r_add_cube = runner.invoke(
        app,
        [
            "object",
            "add",
            str(scene_path),
            "--id",
            "hero_box",
            "--type",
            "cube",
            "--parent",
            "rig_root",
            "--pos",
            "0,1.5,0",
            "--json",
        ],
    )
    assert r_add_cube.exit_code == 0

    r_add_sphere = runner.invoke(
        app,
        [
            "object",
            "add",
            str(scene_path),
            "--id",
            "hero_orb",
            "--type",
            "sphere",
            "--parent",
            "hero_box",
            "--pos",
            "0,1,0",
            "--flat-shaded",
            "--json",
        ],
    )
    assert r_add_sphere.exit_code == 0

    r_inspect = runner.invoke(app, ["scene", "inspect", str(scene_path), "--json"])
    assert r_inspect.exit_code == 0
    inspect_payload = json.loads(r_inspect.stdout)
    assert inspect_payload["ok"] is True
    assert inspect_payload["data"]["object_count"] == 3
    objs_by_id = {o["id"]: o for o in inspect_payload["data"]["objects"]}
    assert objs_by_id["hero_orb"]["world_position"] == [2.0, 2.5, 0.0]

    r_validate = runner.invoke(app, ["scene", "validate", str(scene_path), "--json"])
    assert r_validate.exit_code == 0
    assert json.loads(r_validate.stdout)["data"]["valid"] is True

    # Structured error test: adding duplicate ID returns exit code 1 + clean JSON error
    r_dup = runner.invoke(
        app,
        ["object", "add", str(scene_path), "--id", "hero_box", "--type", "cube", "--json"],
    )
    assert r_dup.exit_code == 1
    dup_payload = json.loads(r_dup.stdout)
    assert dup_payload["ok"] is False
    assert dup_payload["error"]["code"] == "DUPLICATE_OBJECT"

    # Schema export test
    schema_out = proj_dir / "scene.schema.json"
    r_schema = runner.invoke(app, ["schema", "export", "--out", str(schema_out)])
    assert r_schema.exit_code == 0
    assert schema_out.exists()
