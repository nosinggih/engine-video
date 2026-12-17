"""Automated tests for Phase 6 Asset Pipeline (hce.assets), CLI, and headless GPU render."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from typer.testing import CliRunner

from hce.api.builder import SceneBuilder
from hce.assets.cutout import CutoutOptions, process_sprite_cutout
from hce.assets.importer import (
    import_mesh_asset,
    load_mesh_file,
    write_glb_mesh,
    write_obj_mesh,
)
from hce.assets.registry import AssetRegistry, init_asset_workspace
from hce.assets.schema import AssetMetadata
from hce.assets.validator import validate_asset
from hce.cli.main import app
from hce.core.errors import AssetNotFoundError, AssetValidationError
from hce.geometry.modeling import bevel_box, lathe_profile
from hce.geometry.primitives import create_cube
from hce.renderer.engine import HeadlessRenderer, RenderConfig


def _create_synthetic_sprite_image(path: Path) -> Path:
    """Create a 96x96 RGB PNG on white background with a green leaf + interior white flower dot."""
    arr = np.full((96, 96, 3), 255, dtype=np.uint8)
    # Green leaf diamond in the center
    yy, xx = np.mgrid[0:96, 0:96]
    leaf = (np.abs(xx - 48) / 26.0 + np.abs(yy - 48) / 34.0) <= 1.0
    arr[leaf] = [48, 145, 58]
    # Interior pure-white highlight petal (must remain opaque after border flood-fill!)
    petal = ((xx - 48) ** 2 + (yy - 42) ** 2) <= 36
    arr[petal] = [255, 255, 255]
    Image.fromarray(arr, mode="RGB").save(path)
    return path


def test_obj_and_glb_and_gltf_import_and_normalization(tmp_path: Path) -> None:
    # 1. OBJ with Z-up, quads, missing normals/UVs -> normalized to Y-up, height=2.0m, bottom_center
    obj_path = tmp_path / "z_up_quad_box.obj"
    obj_path.write_text(
        "\n".join(
            [
                "v -1 0 0",
                "v 1 0 0",
                "v 1 2 0",
                "v -1 2 0",
                "v -1 0 4",
                "v 1 0 4",
                "v 1 2 4",
                "v -1 2 4",
                "f 1 2 3 4",
                "f 5 8 7 6",
                "f 1 5 6 2",
                "f 2 6 7 3",
                "f 3 7 8 4",
                "f 4 8 5 1",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    obj_info = load_mesh_file(
        obj_path,
        up_axis="z",
        target_height_m=2.0,
        pivot="bottom_center",
    )
    assert obj_info.source_format == "obj"
    assert obj_info.had_normals is False
    assert obj_info.had_uvs is False
    assert obj_info.mesh.triangle_count == 12
    b = obj_info.mesh.bounds()
    assert b.min_point[1] == pytest.approx(0.0, abs=1e-5)
    assert b.max_point[1] == pytest.approx(2.0, abs=1e-5)
    assert b.center[0] == pytest.approx(0.0, abs=1e-5)
    assert b.center[2] == pytest.approx(0.0, abs=1e-5)

    # 2. GLB round-trip with baseColorFactor hint
    lantern = lathe_profile([(0.0, 0.0), (0.4, 0.0), (0.5, 0.6), (0.2, 1.0)], segments=16)
    glb_path = write_glb_mesh(
        lantern,
        tmp_path / "lantern.glb",
        name="lantern",
        base_color=(0.95, 0.72, 0.22, 1.0),
    )
    glb_info = load_mesh_file(glb_path, pivot="origin")
    assert glb_info.source_format == "glb"
    assert glb_info.had_normals is True
    assert glb_info.had_uvs is True
    assert glb_info.mesh.triangle_count == lantern.triangle_count
    assert glb_info.base_color_hint == pytest.approx((0.95, 0.72, 0.22, 1.0), abs=1e-5)
    # Verify +Y upright orientation is preserved (not inverted by quaternion order bug)
    assert glb_info.mesh.bounds().min_point[1] == pytest.approx(0.0, abs=1e-5)
    assert glb_info.mesh.bounds().max_point[1] == pytest.approx(1.0, abs=1e-5)

    # 3. JSON .gltf with base64 data URI + node translation & scale hierarchy
    pos = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype="<f4")
    idx = np.array([0, 1, 2], dtype="<u2")
    blob = pos.tobytes() + idx.tobytes()
    uri = "data:application/octet-stream;base64," + base64.b64encode(blob).decode("ascii")
    gltf_doc = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [
            {"translation": [0.0, 2.0, 0.0], "children": [1]},
            {"mesh": 0, "scale": [2.0, 2.0, 2.0]},
        ],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        "buffers": [{"uri": uri, "byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos.tobytes())},
            {"buffer": 0, "byteOffset": len(pos.tobytes()), "byteLength": len(idx.tobytes())},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"},
        ],
    }
    gltf_path = tmp_path / "tri.gltf"
    gltf_path.write_text(json.dumps(gltf_doc), encoding="utf-8")
    gltf_info = load_mesh_file(gltf_path, pivot="origin")
    assert gltf_info.source_format == "gltf"
    assert gltf_info.mesh.bounds().min_point == pytest.approx((0.0, 2.0, 0.0), abs=1e-5)
    assert gltf_info.mesh.bounds().max_point == pytest.approx((2.0, 4.0, 0.0), abs=1e-5)


def test_sprite_cutout_preserves_interior_white_and_defringes(tmp_path: Path) -> None:
    raw_png = _create_synthetic_sprite_image(tmp_path / "raw_leaf.png")
    out_png = tmp_path / "clean_leaf.png"

    res = process_sprite_cutout(
        raw_png,
        out_png,
        CutoutOptions(threshold=40.0, feather=10.0, pad_px=4, crop_tight=True),
    )
    assert res.output_path.exists()
    assert res.width > 10 and res.height > 10

    rgba = np.asarray(Image.open(out_png).convert("RGBA"), dtype=np.uint8)
    # 4-px outer border must be fully transparent AND defringed (not 255,255,255 white!)
    assert int(rgba[0, 0, 3]) == 0
    assert int(rgba[0, 0, 0]) < 220 and int(rgba[0, 0, 2]) < 220

    # Interior white flower dot must stay opaque (alpha == 255) because flood-fill starts at border
    cy, cx = rgba.shape[0] // 2 - 4, rgba.shape[1] // 2
    assert int(rgba[cy, cx, 3]) == 255


def test_asset_registry_search_and_validator(tmp_path: Path) -> None:
    root = init_asset_workspace(tmp_path / "assets")
    assert (root / "manifests" / "catalog.json").exists()

    # Import a mesh into library/props/stone_crate
    raw_obj = write_obj_mesh(bevel_box(1.0, 1.0, 1.0, bevel_radius=0.1), tmp_path / "crate.obj")
    crate_dir = root / "library" / "props" / "stone_crate"
    meta, _info, _glb = import_mesh_asset(
        raw_obj,
        crate_dir,
        asset_id="stone_crate",
        category="props",
        style="stylized_toon",
        tags=["crate", "stone", "prop"],
        target_height_m=1.2,
        pivot="bottom_center",
    )
    reg = AssetRegistry(root)
    reg.register(crate_dir, meta)

    # Register a clean sprite in library/foliage/leaf_sprite
    raw_leaf = _create_synthetic_sprite_image(tmp_path / "leaf.png")
    sprite_dir = root / "library" / "foliage" / "leaf_sprite"
    sprite_dir.mkdir(parents=True, exist_ok=True)
    process_sprite_cutout(raw_leaf, sprite_dir / "leaf.png")
    sprite_meta = AssetMetadata(
        id="leaf_sprite",
        kind="sprite",
        category="foliage",
        style="stylized_painterly",
        source="ai_generated",
        file="leaf.png",
        tags=["leaf", "meadow", "grass"],
        alpha_mode="cutout",
    )
    reg.register(sprite_dir, sprite_meta)

    # Search checks
    assert [e.id for e in reg.search("crate")] == ["stone_crate"]
    assert [e.id for e in reg.search(category="foliage", tags=["meadow"])] == ["leaf_sprite"]
    assert len(reg.search(kind="mesh", max_triangles=10000)) == 1

    # Resolve check
    resolved_meta, resolved_file = reg.resolve("stone_crate")
    assert resolved_meta.id == "stone_crate"
    assert resolved_file.name == "model.glb"

    with pytest.raises(AssetNotFoundError):
        reg.resolve("nonexistent_asset")

    # Duplicate ID rejected on scan
    dup_dir = root / "generated" / "dup_crate"
    dup_dir.mkdir(parents=True, exist_ok=True)
    (dup_dir / "model.glb").write_bytes((crate_dir / "model.glb").read_bytes())
    (dup_dir / "asset.json").write_text((crate_dir / "asset.json").read_text(), encoding="utf-8")
    with pytest.raises(AssetValidationError):
        reg.scan()
    # Remove duplicate so validation checks proceed cleanly
    (dup_dir / "asset.json").unlink()

    # Validator passes clean mesh & defringed sprite
    rep_mesh = validate_asset(crate_dir)
    assert rep_mesh.valid is True
    assert not [i for i in rep_mesh.issues if i.severity == "error"]

    rep_sprite = validate_asset(sprite_dir)
    assert rep_sprite.valid is True
    assert not [i for i in rep_sprite.issues if i.code == "WHITE_ALPHA_FRINGE"]

    # Validator catches white-halo fringe on an un-defringed sprite
    bad_dir = root / "generated" / "bad_fringe"
    bad_dir.mkdir(parents=True, exist_ok=True)
    bad_arr = np.full((64, 64, 4), 255, dtype=np.uint8)
    bad_arr[:, :, 3] = 0
    # Leave bright white RGB (255,255,255) on transparent border pixels
    bad_arr[16:48, 16:48, :] = [40, 120, 40, 255]
    Image.fromarray(bad_arr, mode="RGBA").save(bad_dir / "bad.png")
    reg.register(
        bad_dir,
        AssetMetadata(
            id="bad_fringe",
            kind="sprite",
            category="foliage",
            file="bad.png",
            alpha_mode="cutout",
        ),
    )
    rep_bad = validate_asset(bad_dir)
    assert any(i.code == "WHITE_ALPHA_FRINGE" for i in rep_bad.issues)


def test_cli_asset_workflow_and_headless_render(tmp_path: Path) -> None:
    runner = CliRunner()
    assets_root = tmp_path / "assets"

    # 1. hce asset init
    r_init = runner.invoke(app, ["asset", "init", str(assets_root), "--json"])
    assert r_init.exit_code == 0, r_init.output
    assert json.loads(r_init.output)["ok"] is True

    # 2. hce asset import
    src_obj = write_obj_mesh(create_cube(2.0, 2.0, 2.0), tmp_path / "raw_box.obj")
    r_imp = runner.invoke(
        app,
        [
            "asset",
            "import",
            str(src_obj),
            "--id",
            "hero_crate",
            "--category",
            "props",
            "--tags",
            "crate,hero",
            "--target-height",
            "1.0",
            "--assets-root",
            str(assets_root),
            "--json",
        ],
    )
    assert r_imp.exit_code == 0, r_imp.output
    imp_data = json.loads(r_imp.output)["data"]
    assert imp_data["id"] == "hero_crate"
    assert imp_data["dimensions"][1] == pytest.approx(1.0, abs=1e-3)

    # 3. hce asset cutout --register-id
    raw_leaf = _create_synthetic_sprite_image(tmp_path / "raw_bush.png")
    cutout_out = tmp_path / "bush_cutout.png"
    r_cut = runner.invoke(
        app,
        [
            "asset",
            "cutout",
            str(raw_leaf),
            "--output",
            str(cutout_out),
            "--register-id",
            "meadow_bush",
            "--category",
            "foliage",
            "--tags",
            "bush,meadow",
            "--assets-root",
            str(assets_root),
            "--json",
        ],
    )
    assert r_cut.exit_code == 0, r_cut.output
    assert json.loads(r_cut.output)["data"]["registered_id"] == "meadow_bush"

    # 4. hce asset search
    r_search = runner.invoke(
        app,
        ["asset", "search", "--query", "hero", "--assets-root", str(assets_root), "--json"],
    )
    assert r_search.exit_code == 0, r_search.output
    assert json.loads(r_search.output)["data"]["count"] == 1

    # 5. hce asset validate by ID
    r_val = runner.invoke(
        app,
        ["asset", "validate", "meadow_bush", "--assets-root", str(assets_root), "--json"],
    )
    assert r_val.exit_code == 0, r_val.output
    assert json.loads(r_val.output)["data"]["valid"] is True

    # 6. Headless GPU render combining imported asset_mesh + bevel_box + lathe + registered sprite
    sb = (
        SceneBuilder.create("phase6_render_test", resolution=(320, 180))
        .add_material("ground", style="flat", base_color=(0.35, 0.55, 0.30, 1.0))
        .add_material("crate_mat", style="toon", base_color=(0.88, 0.42, 0.24, 1.0))
        .add_material("vase_mat", style="toon", base_color=(0.25, 0.65, 0.85, 1.0))
        .add_material(
            "bush_mat",
            style="flat",
            base_color=(1.0, 1.0, 1.0, 1.0),
            asset_id="meadow_bush",
            assets_root=str(assets_root),
            texture_wrap="clamp",
        )
        .add_camera("cam", position=(0.0, 1.8, 5.2), target=(0.0, 0.7, 0.0))
        .add_light("sun", light_type="directional", direction=(-0.5, -1.0, -0.4), intensity=1.1)
        .add_light("sky", light_type="ambient", color=(0.75, 0.85, 1.0, 1.0), intensity=0.45)
        .add_plane("floor", width=12.0, depth=12.0, material_id="ground", outline_enabled=False)
        .add_asset_mesh(
            "crate_obj",
            asset_id="hero_crate",
            assets_root=str(assets_root),
            position=(-1.2, 0.0, 0.0),
            material_id="crate_mat",
        )
        .add_bevel_box(
            "plinth",
            width=1.0,
            height=0.4,
            depth=1.0,
            bevel_radius=0.08,
            position=(0.0, 0.2, 0.0),
            material_id="crate_mat",
        )
        .add_lathe(
            "urn",
            profile_ry=[(0.0, 0.0), (0.3, 0.0), (0.42, 0.4), (0.22, 0.85)],
            position=(0.0, 0.4, 0.0),
            material_id="vase_mat",
        )
        .add_sprite(
            "bush_1",
            width=1.2,
            height=1.2,
            billboard="cylindrical",
            position=(1.4, 0.6, 0.0),
            material_id="bush_mat",
        )
    )
    renderer = HeadlessRenderer()
    cfg = RenderConfig(width=320, height=180, samples=4, base_dir=tmp_path)
    result = renderer.render(sb.scene, cfg)
    assert result.image.shape == (180, 320, 4)
    assert result.image[:, :, :3].std() > 10.0
