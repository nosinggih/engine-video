"""Unit tests for deterministic easing curves and 12-principles motion mathematics."""

from __future__ import annotations

import numpy as np
import pytest

from hce.motion import (
    EASING_FUNCTIONS,
    accel_decel_profile,
    apply_easing,
    compute_squash_stretch_scale,
    cubic_bezier,
    evaluate_anticipation_offset,
    evaluate_arc_position,
    evaluate_catmull_rom,
    evaluate_oscillation,
    evaluate_spring_damper_analytic,
    evaluate_spring_damper_track,
    posterize_time,
    slerp_euler_deg,
)


def test_all_named_easings_hit_endpoints() -> None:
    for name in EASING_FUNCTIONS:
        assert apply_easing(0.0, name) == pytest.approx(0.0, abs=1e-6)
        assert apply_easing(1.0, name) == pytest.approx(1.0, abs=1e-6)

    # Ease-in-back dips negative (anticipation); ease-out-back overshoots > 1
    assert apply_easing(0.3, "ease_in_back") < 0.0
    assert apply_easing(0.7, "ease_out_back") > 1.0


def test_cubic_bezier_and_accel_decel_profile() -> None:
    assert cubic_bezier(0.0, 0.42, 0.0, 0.58, 1.0) == pytest.approx(0.0)
    assert cubic_bezier(0.5, 0.42, 0.0, 0.58, 1.0) == pytest.approx(0.5, abs=1e-4)
    assert cubic_bezier(1.0, 0.42, 0.0, 0.58, 1.0) == pytest.approx(1.0)

    # Accel-decel is strictly monotonic and symmetric at t=0.5
    samples = [accel_decel_profile(i / 10.0, accel_ratio=0.25, decel_ratio=0.25) for i in range(11)]
    assert samples[0] == pytest.approx(0.0)
    assert samples[5] == pytest.approx(0.5, abs=1e-6)
    assert samples[-1] == pytest.approx(1.0)
    assert all(samples[i] < samples[i + 1] for i in range(10))


def test_arc_catmull_rom_and_slerp() -> None:
    mid = evaluate_arc_position((0.0, 0.0, 0.0), (4.0, 0.0, 0.0), 0.5, arc_height=2.0)
    np.testing.assert_allclose(mid, [2.0, 2.0, 0.0], atol=1e-9)

    end = evaluate_arc_position((0.0, 0.0, 0.0), (4.0, 0.0, 0.0), 1.0, arc_height=2.0)
    np.testing.assert_allclose(end, [4.0, 0.0, 0.0], atol=1e-9)

    cr = evaluate_catmull_rom((0, 0, 0), (1, 1, 0), (3, 1, 0), (4, 0, 0), 0.5)
    assert cr[0] == pytest.approx(2.0, abs=1e-6)
    assert cr[1] > 1.0  # arches upward smoothly

    rot_mid = slerp_euler_deg((0.0, 0.0, 0.0), (0.0, 90.0, 0.0), 0.5)
    np.testing.assert_allclose(rot_mid, [0.0, 45.0, 0.0], atol=1e-5)


def test_anticipation_counter_motion_and_boundaries() -> None:
    # Action moves +X starting at t=0.5s with 0.25s anticipation window [0.25, 0.50]
    before = evaluate_anticipation_offset(
        0.20, action_start_time=0.5, duration=0.25, direction=(1, 0, 0), strength=0.4
    )
    peak = evaluate_anticipation_offset(
        0.375, action_start_time=0.5, duration=0.25, direction=(1, 0, 0), strength=0.4
    )
    at_start = evaluate_anticipation_offset(
        0.50, action_start_time=0.5, duration=0.25, direction=(1, 0, 0), strength=0.4
    )
    np.testing.assert_allclose(before, [0.0, 0.0, 0.0], atol=1e-9)
    np.testing.assert_allclose(peak, [-0.4, 0.0, 0.0], atol=1e-9)
    np.testing.assert_allclose(at_start, [0.0, 0.0, 0.0], atol=1e-9)


def test_spring_damper_analytic_and_track_determinism() -> None:
    # Underdamped spring overshoots target 1.0 then settles near 1.0
    xs = [
        float(
            evaluate_spring_damper_analytic(
                t,
                initial_value=(0.0, 0.0, 0.0),
                target_value=(1.0, 0.0, 0.0),
                stiffness=16.0,
                damping_ratio=0.35,
            )[0]
        )
        for t in np.linspace(0.0, 2.0, 80)
    ]
    assert max(xs) > 1.15  # overshoot present
    assert xs[-1] == pytest.approx(1.0, abs=0.02)  # settled

    # Critically damped and overdamped also settle cleanly without NaN
    crit = evaluate_spring_damper_analytic(
        1.5, initial_value=(0, 0, 0), target_value=(2, 0, 0), stiffness=12.0, damping_ratio=1.0
    )
    over = evaluate_spring_damper_analytic(
        2.5, initial_value=(0, 0, 0), target_value=(2, 0, 0), stiffness=12.0, damping_ratio=1.6
    )
    assert crit[0] == pytest.approx(2.0, abs=0.01)
    assert over[0] == pytest.approx(2.0, abs=0.02)

    # Track spring determinism: identical on repeated random-access seeks
    def step_target(tau: float) -> np.ndarray:
        return np.array([3.0 if tau >= 0.2 else 0.0, 0.0, 0.0], dtype=np.float64)

    a = evaluate_spring_damper_track(step_target, t_start=0.0, t_eval=0.85, stiffness=18.0)
    b = evaluate_spring_damper_track(step_target, t_start=0.0, t_eval=0.85, stiffness=18.0)
    np.testing.assert_array_equal(a, b)


def test_volume_preserving_squash_stretch_oscillation_and_posterize() -> None:
    scale = compute_squash_stretch_scale(
        (0.0, 10.0, 0.0), intensity=0.35, max_stretch=1.5, preserve_volume=True
    )
    assert scale[1] > 1.2  # stretches along Y travel axis
    assert scale[0] < 1.0 and scale[2] < 1.0  # squashes perpendicular X and Z
    assert float(scale[0] * scale[1] * scale[2]) == pytest.approx(1.0, abs=1e-9)

    osc_peak = evaluate_oscillation(0.25, axis=(0, 1, 0), amplitude=0.5, frequency=1.0)
    np.testing.assert_allclose(osc_peak, [0.0, 0.5, 0.0], atol=1e-9)

    # Posterize on 2s at 30fps -> steps every 2/30s
    t_a = posterize_time(0.0 / 30.0, hold_frames=2, fps=30)
    t_b = posterize_time(1.0 / 30.0, hold_frames=2, fps=30)
    t_c = posterize_time(2.0 / 30.0, hold_frames=2, fps=30)
    assert t_a == pytest.approx(t_b)
    assert t_c > t_b
