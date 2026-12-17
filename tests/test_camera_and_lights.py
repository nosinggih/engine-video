"""Unit tests for WebGPU camera projections, framing diagnostics, and lighting math."""

from __future__ import annotations

import numpy as np
import pytest

from hce.core.math3d import AABB
from hce.renderer.camera import (
    analyze_bounds_framing,
    camera_matrices,
    orthographic_matrix,
    perspective_matrix,
)
from hce.renderer.lights import compute_directional_shadow_vp, resolve_lighting
from hce.scene.schema import CameraSpec, LightSpec


def test_perspective_maps_near_and_far_to_webgpu_ndc_0_1() -> None:
    proj = perspective_matrix(fov_deg=60.0, aspect=16.0 / 9.0, near=0.5, far=50.0)
    near_pt = proj @ np.array([0.0, 0.0, -0.5, 1.0])
    far_pt = proj @ np.array([0.0, 0.0, -50.0, 1.0])
    assert near_pt[2] / near_pt[3] == pytest.approx(0.0, abs=1e-6)
    assert far_pt[2] / far_pt[3] == pytest.approx(1.0, abs=1e-6)


def test_orthographic_maps_near_and_far_to_webgpu_ndc_0_1() -> None:
    proj = orthographic_matrix(-5.0, 5.0, -5.0, 5.0, near=1.0, far=21.0)
    near_pt = proj @ np.array([0.0, 0.0, -1.0, 1.0])
    far_pt = proj @ np.array([0.0, 0.0, -21.0, 1.0])
    assert near_pt[2] / near_pt[3] == pytest.approx(0.0, abs=1e-6)
    assert far_pt[2] / far_pt[3] == pytest.approx(1.0, abs=1e-6)


def test_framing_diagnostics_detects_in_and_out_of_frustum() -> None:
    cam = CameraSpec(id="cam", position=(0.0, 2.0, 6.0), target=(0.0, 0.0, 0.0))
    _, _, vp = camera_matrices(cam, 640, 360)

    centered_box = AABB((-0.5, -0.5, -0.5), (0.5, 0.5, 0.5))
    diag_in = analyze_bounds_framing("hero", centered_box, vp)
    assert diag_in.in_frustum is True
    assert diag_in.screen_coverage > 0.01

    behind_cam_box = AABB((-0.5, 1.5, 9.0), (0.5, 2.5, 10.0))
    diag_out = analyze_bounds_framing("behind", behind_cam_box, vp)
    assert diag_out.in_frustum is False
    assert diag_out.screen_coverage == 0.0


def test_lighting_defaults_and_shadow_vp() -> None:
    resolved = resolve_lighting([])
    assert resolved.cast_shadows is True
    assert resolved.key_intensity > 0.0
    assert resolved.ambient_intensity > 0.0

    custom = resolve_lighting(
        [
            LightSpec(id="sun", type="directional", direction=(0.0, -1.0, 0.0), intensity=1.4),
            LightSpec(id="pt", type="point", position=(1.0, 2.0, 3.0), intensity=0.8),
        ]
    )
    assert custom.key_dir_to_light == pytest.approx((0.0, 1.0, 0.0), abs=1e-6)
    assert custom.point_intensity == pytest.approx(0.8)

    shadow_vp = compute_directional_shadow_vp(
        custom.key_dir_to_light, AABB((-2.0, 0.0, -2.0), (2.0, 3.0, 2.0))
    )
    assert shadow_vp.shape == (4, 4)
    assert np.all(np.isfinite(shadow_vp))
