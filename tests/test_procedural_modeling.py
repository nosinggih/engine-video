"""Automated tests for Phase 6 procedural modeling operators (hce.geometry.modeling)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from hce.api.builder import SceneBuilder
from hce.core.errors import GeometryError
from hce.geometry.modeling import (
    bevel_box,
    extrude_polygon,
    lathe_profile,
    loft_profiles,
)
from hce.scene.io import load_scene, save_scene


def test_extrude_polygon_convex_and_concave_and_bevel() -> None:
    # Concave L-shape polygon in XZ
    l_shape = [
        (0.0, 0.0),
        (2.0, 0.0),
        (2.0, 0.6),
        (0.6, 0.6),
        (0.6, 2.0),
        (0.0, 2.0),
    ]
    mesh = extrude_polygon(l_shape, depth=1.2)
    b = mesh.bounds()
    assert b.min_point == pytest.approx((0.0, -0.6, 0.0), abs=1e-5)
    assert b.max_point == pytest.approx((2.0, 0.6, 2.0), abs=1e-5)
    assert mesh.triangle_count >= 20

    # Reversed winding produces valid identical bounds
    mesh_rev = extrude_polygon(list(reversed(l_shape)), depth=1.2)
    assert mesh_rev.bounds().size == pytest.approx(b.size, abs=1e-5)

    # Beveled extrusion
    beveled = extrude_polygon(
        [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)],
        depth=1.0,
        bevel_width=0.12,
        bevel_segments=2,
    )
    assert beveled.bounds().size == pytest.approx((2.0, 1.0, 2.0), abs=1e-4)
    assert beveled.triangle_count > 12

    # Determinism
    assert beveled.content_hash() == extrude_polygon(
        [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)],
        depth=1.0,
        bevel_width=0.12,
        bevel_segments=2,
    ).content_hash()


def test_bevel_box_exact_bounds_and_unit_normals() -> None:
    mesh = bevel_box(width=2.4, height=1.2, depth=0.8, bevel_radius=0.15, segments=3)
    b = mesh.bounds()
    assert b.size == pytest.approx((2.4, 1.2, 0.8), abs=1e-4)
    assert b.center == pytest.approx((0.0, 0.0, 0.0), abs=1e-5)

    lengths = np.linalg.norm(mesh.normals, axis=1)
    np.testing.assert_allclose(lengths, 1.0, atol=1e-5)

    flat = bevel_box(
        width=1.0, height=1.0, depth=1.0, bevel_radius=0.1, segments=1, flat_shaded=True
    )
    assert flat.vertex_count == flat.triangle_count * 3

    with pytest.raises(GeometryError):
        bevel_box(width=1.0, height=1.0, depth=1.0, bevel_radius=0.6)


def test_lathe_profile_with_poles_and_partial_sweep() -> None:
    vase_profile = [
        (0.0, 0.0),
        (0.35, 0.0),
        (0.55, 0.45),
        (0.28, 0.95),
        (0.38, 1.2),
    ]
    mesh = lathe_profile(vase_profile, segments=20)
    b = mesh.bounds()
    assert b.min_point[1] == pytest.approx(0.0, abs=1e-5)
    assert b.max_point[1] == pytest.approx(1.2, abs=1e-5)
    assert b.max_point[0] == pytest.approx(0.55, abs=1e-3)

    # Reversed profile ordering still succeeds with valid normals
    mesh_top_down = lathe_profile(list(reversed(vase_profile)), segments=16)
    assert mesh_top_down.bounds().size == pytest.approx(b.size, abs=1e-2)

    half_sweep = lathe_profile([(0.4, 0.0), (0.4, 1.0)], segments=12, angle_deg=180.0)
    assert half_sweep.triangle_count == 12 * 2

    with pytest.raises(GeometryError):
        lathe_profile([(0.0, 0.0), (0.0, 1.0)])


def test_loft_profiles_tube_and_closed_loop() -> None:
    def _ring(
        cx: float, cy: float, cz: float, r: float, n: int = 8
    ) -> list[tuple[float, float, float]]:
        return [
            (
                cx + r * math.cos(2.0 * math.pi * i / n),
                cy,
                cz + r * math.sin(2.0 * math.pi * i / n),
            )
            for i in range(n)
        ]

    rings = [
        _ring(0.0, 0.0, 0.0, 0.5),
        _ring(0.3, 0.8, 0.0, 0.35),
        _ring(0.0, 1.6, 0.2, 0.2),
    ]
    tube = loft_profiles(rings, closed_ring=True, closed_loft=False, cap_ends=True)
    b = tube.bounds()
    assert b.min_point[1] == pytest.approx(0.0, abs=1e-5)
    assert b.max_point[1] == pytest.approx(1.6, abs=1e-5)
    assert tube.triangle_count > 32

    # Reversed ring winding still auto-orients outward normals
    tube_rev = loft_profiles(
        [list(reversed(r)) for r in rings], closed_ring=True, closed_loft=False, cap_ends=False
    )
    # Check side vertices point radially outward from tube center
    side_rad = tube_rev.positions[:, [0, 2]]
    side_nrm = tube_rev.normals[:, [0, 2]]
    assert float(np.mean(np.sum(side_rad * side_nrm, axis=1))) > 0.0

    # Open ribbon (non-closed ring)
    ribbon = loft_profiles(
        [
            [(-1.0, 0.0, 0.0), (1.0, 0.0, 0.0)],
            [(-1.0, 0.5, -2.0), (1.0, 0.5, -2.0)],
        ],
        closed_ring=False,
        cap_ends=False,
    )
    assert ribbon.triangle_count == 2

    with pytest.raises(GeometryError):
        loft_profiles([rings[0], rings[1][:-1]])


def test_scene_builder_procedural_modeling_yaml_roundtrip(tmp_path: Path) -> None:
    sb = (
        SceneBuilder.create("modeling_roundtrip")
        .add_material("clay", style="toon", base_color=(0.85, 0.55, 0.40, 1.0))
        .add_bevel_box(
            "plinth", width=1.6, height=0.4, depth=1.6, bevel_radius=0.08, material_id="clay"
        )
        .add_extrude(
            "badge",
            points_2d=[(-0.5, -0.5), (0.5, -0.5), (0.0, 0.6)],
            depth=0.3,
            bevel_width=0.04,
            position=(0.0, 0.5, 0.0),
            material_id="clay",
        )
        .add_lathe(
            "urn",
            profile_ry=[(0.0, 0.0), (0.3, 0.0), (0.4, 0.5), (0.2, 0.9)],
            segments=18,
            position=(1.5, 0.0, 0.0),
            material_id="clay",
        )
        .add_loft(
            "arch",
            profiles_3d=[
                [(-0.2, 0.0, -0.2), (0.2, 0.0, -0.2), (0.2, 0.0, 0.2), (-0.2, 0.0, 0.2)],
                [(-0.15, 1.0, -0.15), (0.15, 1.0, -0.15), (0.15, 1.0, 0.15), (-0.15, 1.0, 0.15)],
            ],
            position=(-1.5, 0.0, 0.0),
            material_id="clay",
        )
    )
    out_yaml = tmp_path / "modeling.yaml"
    save_scene(sb.scene, out_yaml)
    reloaded = load_scene(out_yaml)
    evaluated = reloaded.evaluate(0.0)
    assert evaluated.total_triangles > 100
    for oid in ("plinth", "badge", "urn", "arch"):
        assert evaluated.objects[oid].mesh is not None
        assert evaluated.objects[oid].world_bounds is not None
