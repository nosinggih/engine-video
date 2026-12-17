"""Unit tests for scene graph, hierarchy transforms, validation, and serialization."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from hce.core.errors import CyclicHierarchyError, DuplicateObjectError, ObjectNotFoundError
from hce.scene import (
    CubeGeometry,
    MaterialSpec,
    Scene,
    SceneObject,
    SceneSpec,
    SphereGeometry,
    TransformSpec,
    export_scene_json_schema,
    load_scene,
    save_scene,
)


def test_parent_child_world_transform_propagation() -> None:
    scene = Scene.create("hierarchy_test")
    # Root rotated 90 deg around Y and translated to (10, 0, 0)
    scene.add_object(
        SceneObject(
            id="root",
            transform=TransformSpec(position=(10.0, 0.0, 0.0), rotation=(0.0, 90.0, 0.0)),
        )
    )
    # Child placed at local (2, 1, 0); rotated +90 deg around Y -> world offset (0, 1, -2)
    scene.add_object(
        SceneObject(
            id="child",
            parent_id="root",
            transform=TransformSpec(position=(2.0, 1.0, 0.0)),
            geometry=CubeGeometry(),
        )
    )

    evaluated = scene.evaluate(time=0.0)
    assert evaluated.order == ("root", "child")
    np.testing.assert_allclose(
        evaluated.objects["child"].world_position,
        (10.0, 1.0, -2.0),
        atol=1e-6,
    )
    assert evaluated.total_vertices == 24
    assert evaluated.total_triangles == 12


def test_cycle_detection_and_error_guards() -> None:
    scene = Scene.create("cycle_guard")
    scene.add_object(SceneObject(id="a"))
    scene.add_object(SceneObject(id="b", parent_id="a"))
    scene.add_object(SceneObject(id="c", parent_id="b"))

    with pytest.raises(CyclicHierarchyError):
        scene.reparent_object("a", "c")

    with pytest.raises(DuplicateObjectError):
        scene.add_object(SceneObject(id="a"))

    with pytest.raises(ObjectNotFoundError):
        scene.add_object(SceneObject(id="d", parent_id="missing_parent"))

    # Schema-level cycle validation when loading raw data
    with pytest.raises(ValidationError, match="Cyclic object hierarchy"):
        SceneSpec.model_validate(
            {
                "name": "bad_cycle",
                "objects": [
                    {"id": "x", "parent_id": "y"},
                    {"id": "y", "parent_id": "x"},
                ],
            }
        )


def test_delete_reparent_vs_cascade() -> None:
    scene = Scene.create("delete_test")
    scene.add_object(SceneObject(id="root"))
    scene.add_object(SceneObject(id="mid", parent_id="root"))
    scene.add_object(SceneObject(id="leaf", parent_id="mid"))

    removed = scene.delete_object("mid", cascade=False)
    assert removed == ["mid"]
    assert scene.get_object("leaf").parent_id == "root"

    removed_all = scene.delete_object("root", cascade=True)
    assert set(removed_all) == {"root", "leaf"}
    assert scene.list_objects() == []


@pytest.mark.parametrize("ext", [".json", ".yaml"])
def test_deterministic_roundtrip_serialization(tmp_path: Path, ext: str) -> None:
    scene = Scene.create("roundtrip_scene", fps=60, duration=4.5, resolution=(1920, 1080))
    scene.add_material(MaterialSpec(id="toon_blue", style="toon", base_color=(0.2, 0.5, 0.9, 1.0)))
    scene.add_object(
        SceneObject(
            id="pedestal",
            transform=TransformSpec(position=(0.0, -0.5, 0.0)),
            geometry=CubeGeometry(width=3.0, height=0.5, depth=3.0),
            material_id="toon_blue",
        )
    )
    scene.add_object(
        SceneObject(
            id="orb",
            parent_id="pedestal",
            transform=TransformSpec(position=(0.0, 1.25, 0.0)),
            geometry=SphereGeometry(radius=0.6, flat_shaded=True),
            material_id="toon_blue",
        )
    )

    out_file = tmp_path / f"scene{ext}"
    save_scene(scene, out_file)
    reloaded = load_scene(out_file)

    assert reloaded.to_spec() == scene.to_spec()
    eval_a = scene.evaluate(0.0).to_summary_dict()
    eval_b = reloaded.evaluate(0.0).to_summary_dict()
    assert eval_a == eval_b


def test_json_schema_export_contains_versioned_properties() -> None:
    schema = export_scene_json_schema()
    assert schema["title"] == "SceneSpec"
    assert "schema_version" in schema["properties"]
    assert "objects" in schema["properties"]
